from contextlib import asynccontextmanager
from typing import List, Literal
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from app.rag.vectorstore import ObsidianVectorStore
from app.llm.client import stream_chat_response
from app.config import settings

vector_store = ObsidianVectorStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida de la aplicación: inicialización y sincronización segura."""
    try:
        vector_store.sync_vault()
    except Exception as err:
        print(f"[Advertencia] Error al sincronizar la bóveda al inicio: {err}")
    yield


app = FastAPI(
    title="RAG Local - Bóveda de Obsidian (lfm3:1.7b)",
    description="Backend RAG local ultraligero para notas de programación en Obsidian.",
    version="1.0.0",
    lifespan=lifespan
)

# Habilitar CORS para el frontend React en Vite
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatTurn(BaseModel):
    """Turno previo de la conversación enviado por el frontend."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=50_000)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Pregunta técnica del usuario")
    top_k: int = Field(default=settings.top_k_results, ge=1, le=10, description="Número de fragmentos a recuperar")
    history: List[ChatTurn] = Field(
        default_factory=list,
        max_length=40,
        description="Turnos previos (usuario/asistente) para mantener el hilo de la conversación",
    )


@app.get("/health")
def health_check():
    """Comprobación de estado del servicio."""
    return {
        "status": "online",
        "vault_path": str(settings.obsidian_vault_path),
        "llm_model": settings.llm_model,
        "embed_model": settings.embed_model
    }


@app.post("/chat")
async def chat_endpoint(request: QueryRequest):
    """Endpoint de consulta: Recupera contexto de Obsidian y genera respuesta en streaming."""
    relevant_docs = vector_store.search(request.query, k=request.top_k)
    history = [turn.model_dump() for turn in request.history]
    return StreamingResponse(
        stream_chat_response(request.query, relevant_docs, history),
        media_type="text/plain"
    )


@app.post("/vault/sync")
def sync_vault_endpoint(background_tasks: BackgroundTasks):
    """Dispara la sincronización incremental de la bóveda en segundo plano."""
    background_tasks.add_task(vector_store.sync_vault)
    return {"status": "syncing", "message": "Sincronización de la Bóveda de Obsidian iniciada"}
