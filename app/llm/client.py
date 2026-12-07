import json
import math
import httpx
from typing import AsyncGenerator, List, Sequence
from langchain_core.documents import Document
from app.config import settings

_SYSTEM_INSTRUCTION = """Eres un asistente de programación técnico y preciso.
Ten en cuenta el historial de la conversación para resolver referencias y mantener el hilo.
Responde utilizando prioritariamente la información proporcionada en el contexto recuperado y en el historial. Al final de la respuesta, indica una de las siguientes etiquetas:
- [Fuente: Bóveda] si toda la información proviene del contexto recuperado.
- [Fuente: Conversación] si la información proviene del historial de la conversación.
- [Fuente: Conocimiento general] si la respuesta no utiliza el contexto recuperado ni el historial.
- [Fuente: Mixta con Bóveda] si combina contexto recuperado, historial y/o conocimiento general.
- [Fuente: Mixta sin Bóveda] si combina historial y conocimiento general pero sin contexto recuperado.
Si la información no aparece en las notas, dilo honestamente sin inventar.
Preserva el formato exacto de los bloques de código y las explicaciones técnicas."""

# Estimación conservadora: español/código rondan 3,5 caracteres por token.
_CHARS_PER_TOKEN = 3.5
_HISTORY_MESSAGE_OVERHEAD = 4
_SAFETY_TOKENS = 128


def estimate_tokens(text: str) -> int:
    """Estimación aproximada del número de tokens de un texto."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / _CHARS_PER_TOKEN))


def _history_budget(rag_prompt: str) -> int:
    """Tokens disponibles para el historial dentro de num_ctx."""
    reserve = (
        settings.llm_num_predict
        if settings.llm_num_predict > 0
        else settings.llm_reserved_output_tokens
    )
    fixed_cost = (
        estimate_tokens(_SYSTEM_INSTRUCTION)
        + estimate_tokens(rag_prompt)
        + reserve
        + _SAFETY_TOKENS
    )
    available = settings.llm_num_ctx - fixed_cost
    if settings.llm_history_token_budget > 0:
        available = min(available, settings.llm_history_token_budget)
    return max(0, available)


def select_history(
    history: Sequence[dict[str, str]] | None,
    budget: int,
    max_turns: int,
) -> tuple[List[dict[str, str]], int]:
    """Selecciona los turnos más recientes que quepan en el presupuesto."""
    if not history or budget <= 0 or max_turns <= 0:
        return [], 0

    candidates = list(history)[-(max_turns * 2):]
    selected: List[dict[str, str]] = []
    used = 0

    for message in reversed(candidates):
        role = message.get("role")
        content = (message.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            continue

        cost = estimate_tokens(content) + _HISTORY_MESSAGE_OVERHEAD
        if used + cost > budget:
            break

        selected.append({"role": role, "content": content})
        used += cost

    selected.reverse()

    # No empezar el historial con una respuesta sin su pregunta: sería contexto huérfano.
    while selected and selected[0]["role"] == "assistant":
        selected.pop(0)

    used = sum(
        estimate_tokens(message["content"]) + _HISTORY_MESSAGE_OVERHEAD
        for message in selected
    )
    return selected, used


def build_chat_messages(
    query: str,
    docs: List[Document],
    history: Sequence[dict[str, str]] | None = None,
) -> tuple[List[dict[str, str]], int]:
    """Construye los mensajes para Ollama: sistema + historial recortado + consulta RAG."""
    rag_prompt = build_augmented_prompt(query, docs)
    budget = _history_budget(rag_prompt)
    selected, used_tokens = select_history(history, budget, settings.llm_history_turns)

    messages: List[dict[str, str]] = [{"role": "system", "content": _SYSTEM_INSTRUCTION}]
    messages.extend(selected)
    messages.append({"role": "user", "content": rag_prompt})
    return messages, used_tokens


def build_augmented_prompt(query: str, docs: List[Document]) -> str:
    """Construye un prompt enriquecido con metadatos y fragmentos técnicos."""
    if not docs:
        return (
            "No se recuperaron fragmentos de la Bóveda de Obsidian para esta consulta.\n\n"
            f"Pregunta: {query}\n\nRespuesta técnica:"
        )

    context_sections = []
    for doc in docs:
        source = doc.metadata.get("source", "nota")
        topic = doc.metadata.get("topic", "")
        tags = doc.metadata.get("tags", "")
        tag_str = f" [Tags: {tags}]" if tags else ""
        context_sections.append(f"### Origen: {source} ({topic}){tag_str}\n{doc.page_content}")

    context_body = "\n\n".join(context_sections)
    return f"Contexto de la Bóveda de Obsidian:\n{context_body}\n\nPregunta: {query}\n\nRespuesta técnica:"


async def stream_chat_response(
    query: str,
    docs: List[Document],
    history: Sequence[dict[str, str]] | None = None,
) -> AsyncGenerator[str, None]:
    """Generador asíncrono para streaming de tokens desde Ollama con manejo de caídas."""
    if not docs and not history:
        yield "No se encontraron notas en tu Bóveda de Obsidian relacionadas con esta pregunta."
        return

    messages, history_tokens = build_chat_messages(query, docs, history)
    if history:
        print(
            f"[LLM] historial: {len(messages) - 2} mensajes (~{history_tokens} tokens) "
            f"de {len(history)} recibidos; num_ctx={settings.llm_num_ctx}",
            flush=True,
        )

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": 0.15,
            "num_ctx": settings.llm_num_ctx,
            "num_predict": settings.llm_num_predict
        }
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", f"{settings.ollama_url}/api/chat", json=payload) as response:
                if response.status_code != 200:
                    yield f"Error al comunicar con Ollama (HTTP {response.status_code}). Verifica que el modelo '{settings.llm_model}' esté descargado."
                    return

                async for line in response.aiter_lines():
                    if line:
                        chunk_data = json.loads(line)
                        token = chunk_data.get("message", {}).get("content", "")
                        if token:
                            yield token

                        # Capturar métricas nativas oficiales de hardware de Ollama al finalizar
                        if chunk_data.get("done") is True:
                            eval_count = chunk_data.get("eval_count", 0)
                            eval_duration = chunk_data.get("eval_duration", 0)
                            if eval_count and eval_duration:
                                tps = round((eval_count / eval_duration) * 1e9, 1)
                                duration_s = round(eval_duration / 1e9, 2)
                                metrics_payload = json.dumps({
                                    "tps": tps,
                                    "tokens": eval_count,
                                    "duration": duration_s
                                })
                                yield f"\n\n__METRICS__:{metrics_payload}"
    except httpx.ConnectError:
        yield f"Error de conexión: No se pudo conectar a Ollama en {settings.ollama_url}. ¿Está Ollama en ejecución?"
    except Exception as e:
        yield f"Error inesperado durante la generación: {str(e)}"
