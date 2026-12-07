# RAG Local — Bóveda de Obsidian

Asistente local para preguntar a tus notas de Obsidian. El backend indexa los `.md` en ChromaDB, recupera los fragmentos relevantes y genera la respuesta con `lfm3:1.7b` vía Ollama en streaming, con memoria conversacional; el frontend React muestra Markdown, código resaltado y telemetría real de tokens por segundo.

## Arquitectura

```mermaid
flowchart LR
    Vault[(Bóveda .md)] --> Parser[Parser + chunking]
    Parser --> Chroma[(ChromaDB)]
    Query[Pregunta] --> Retrieval[Top-k semántico]
    Chroma --> Retrieval
    Retrieval --> Prompt[Prompt aumentado]
    Prompt --> Ollama[Ollama · lfm3:1.7b]
    Ollama -->|"stream + métricas"| UI[React + Vite]
```

- **Indexación incremental:** cada nota se hashea; solo se reprocesan las nuevas o modificadas. Las notas borradas se eliminan del índice.
- **Parsing:** frontmatter YAML, tags inline, wikilinks normalizados y splitting por encabezados Markdown y tamaño de chunk.
- **Recuperación:** búsqueda semántica con `nomic-embed-text`, `top_k` configurable.
- **Generación:** el prompt incluye origen, tema y tags de cada fragmento; la respuesta se transmite por chunks y termina con un bloque de métricas de Ollama.
- **Memoria:** el frontend reenvía los turnos previos y el backend los recorta según el presupuesto de contexto.

### ¿Cuándo se hace el embedding?

El embedding se ejecuta en **tres momentos concretos**; no se hace durante la generación de la respuesta:

| Momento | Qué se embebe | Cuándo |
| :--- | :--- | :--- |
| **Arranque del backend** | Notas nuevas o modificadas de la bóveda | `lifespan` llama a `sync_vault()` antes de aceptar peticiones ([app/main.py](app/main.py#L13-L20)) |
| **`POST /vault/sync`** | Notas nuevas o modificadas | Tarea en segundo plano; el endpoint responde `{"status":"syncing"}` de inmediato ([app/main.py](app/main.py#L80-L84)) |
| **Cada `POST /chat`** | Solo la **pregunta** del usuario | `similarity_search` embebe la query para recuperar los fragmentos más cercanos ([app/rag/vectorstore.py](app/rag/vectorstore.py#L101-L104)) |

Detalles del proceso:

- En `sync_vault()` se compara el SHA-256 de cada `.md` con `data/file_hashes.json`; si la nota no cambió, **no se vuelve a embeber** ([app/rag/vectorstore.py](app/rag/vectorstore.py#L52-L99)).
- La primera indexación embebe todos los chunks; después solo las notas nuevas o modificadas. Las notas borradas se eliminan de Chroma.
- Antes de embeber, cada nota se trocea por encabezados Markdown y en chunks de 750 caracteres con 100 de solape ([app/rag/parser.py](app/rag/parser.py#L78-L110)).
- El modelo de embeddings es `nomic-embed-text` y los vectores se persisten en `data/chromadb`.
- La respuesta del LLM no se embebe ni se generan embeddings por token.
- Ollama debe estar activo al arrancar para indexar. Si no lo está, el backend arranca con una advertencia y la bóveda queda sin indexar hasta el siguiente `/vault/sync`.

## Estructura

```plaintext
RAG/
├── app/
│   ├── main.py                  # FastAPI: /health, /chat, /vault/sync
│   ├── config.py                # Settings desde .env
│   ├── llm/client.py            # Streaming de Ollama + telemetría
│   └── rag/
│       ├── parser.py            # Frontmatter, tags, wikilinks, chunking
│       └── vectorstore.py       # Chroma + sincronización incremental
├── frontend/                    # React 19 + Vite + Tailwind 4
├── vault-demo/                  # Notas Markdown de ejemplo incluidas en Git
├── vault/                       # Bóveda privada por defecto (ignorada por Git)
├── data/                        # ChromaDB y hashes (ignorado por git)
├── .env.example                 # Configuración de la demo
├── run.py                       # Arranca backend + frontend juntos
├── test_e2e.py                  # Prueba directa del pipeline RAG
└── requirements.txt
```

## Requisitos

- **Python 3.10+**
- **Node.js 20+** y npm
- **Ollama** en ejecución con los modelos:

```powershell
ollama pull lfm3:1.7b
ollama pull nomic-embed-text
```

- Una carpeta con archivos `.md`. Puedes usar `vault-demo/` o tu propia bóveda. No necesitas instalar Obsidian para probar el RAG.

## Instalación

```powershell
# Desde la raíz del repositorio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

cd frontend
npm install
cd ..
```

En macOS/Linux, el venv se activa con `source .venv/bin/activate`.

## Elegir qué notas indexar

El entorno virtual (`.venv`) contiene las dependencias de Python. La carpeta de notas se elige con `OBSIDIAN_VAULT_PATH` en un archivo `.env` en la raíz del repositorio. Ese archivo es local y Git lo ignora. Si no defines la variable, el backend usa `./vault` y crea la carpeta vacía si no existe.

### Probar con la bóveda de ejemplo

Si todavía no tienes un `.env`, copia la plantilla desde la raíz:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

En macOS/Linux: `test -e .env || cp .env.example .env`.

Si ya tienes un `.env`, edita solo estas tres variables y conserva el resto de tu configuración:

```dotenv
OBSIDIAN_VAULT_PATH=./vault-demo
CHROMA_DIR=./data/demo/chromadb
HASHES_FILE=./data/demo/file_hashes.json
```

Con Ollama activo y los modelos descargados, ejecuta `python run.py` desde la raíz. El backend indexa las notas al arrancar. Abre <http://127.0.0.1:5173> y prueba:

| Pregunta | Respuesta esperada |
| :--- | :--- |
| ¿Cuándo abro una incidencia en Lumbre y con qué código? | Tras diez minutos sin métricas, con el código `LUM-42`. |
| ¿En qué orden devuelve los resultados `asyncio.gather()`? | En el orden de los argumentos. |
| ¿Qué comando muestra cuánto espacio ocupa Docker? | `docker system df`. |

### Usar tu propia bóveda

Indica la ruta de la carpeta que contiene tus `.md`. Puede estar fuera del repositorio; usa comillas si la ruta contiene espacios. Por ejemplo, en Windows:

```dotenv
OBSIDIAN_VAULT_PATH="D:/Mis notas/Obsidian"
CHROMA_DIR=./data/privado/chromadb
HASHES_FILE=./data/privado/file_hashes.json
```

Cada bóveda debe tener su propio directorio de ChromaDB y su propio archivo de hashes. Si alternas entre la demo y tu bóveda, cambia las tres rutas juntas y reinicia el backend: compartir el índice puede hacer que la sincronización borre entradas de la otra bóveda. Si ya tenías una bóveda configurada, conserva su pareja original de índice y hashes cuando vuelvas a ella. Para comprobar qué bóveda está activa, consulta `vault_path` en <http://127.0.0.1:8000/health>. Para indexar cambios en las notas de la bóveda activa sin reiniciar, pulsa **Sincronizar**.

Git ignora `vault/`, `data/` y `.env`; `vault-demo/` y `.env.example` están pensados para compartirse. Si guardas notas privadas en otra carpeta dentro del repositorio, añade esa carpeta a `.gitignore` antes de incluir archivos en Git.

## Arranque

Un solo comando levanta backend y frontend, espera a que ambos respondan y los detiene juntos con `Ctrl+C`:

```powershell
python run.py
```

También puedes usar el intérprete del venv directamente:

```powershell
.\.venv\Scripts\python.exe run.py
```

- Backend: <http://127.0.0.1:8000>
- Frontend: <http://127.0.0.1:5173>
- Documentación de la API: <http://127.0.0.1:8000/docs>

### Opciones del lanzador

| Opción | Descripción |
| :--- | :--- |
| `--check` | Arranca ambos, verifica `/health` y el frontend, y se detiene solo. Útil en CI. |
| `--no-reload` | Desactiva la autorecarga de uvicorn. |
| `--backend-port N` | Puerto del backend (por defecto `8000`). |
| `--frontend-port N` | Puerto del frontend (por defecto `5173`). |
| `--timeout S` | Segundos máximos de espera a que arranquen (por defecto `120`). |

`run.py` comprueba que los puertos estén libres, que el venv tenga las dependencias del backend y que `frontend/node_modules` exista (si falta, ejecuta `npm install`). Los logs de uvicorn y Vite aparecen en la misma consola.

### Arranque manual (dos terminales)

```powershell
# Terminal 1 — backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

## API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/health` | Estado, ruta de la bóveda y modelos activos. |
| `POST` | `/vault/sync` | Sincronización incremental en segundo plano. |
| `POST` | `/chat` | `{ "query": "...", "top_k": 3, "history": [...] }` → `text/plain` en streaming. |

Al final del stream, `/chat` emite:

```text
\n\n__METRICS__:{"tps":221.1,"tokens":1445,"duration":6.53}
```

El frontend separa ese bloque del texto visible y lo usa para el badge de telemetría. Si Ollama falla, el backend devuelve el error como texto y cierra el stream.

### Memoria conversacional

El frontend envía los turnos anteriores en `history` (hasta 40 mensajes) y el backend los recorta según el presupuesto de contexto antes de llamar a Ollama. La conversación sigue siendo *stateless*: no se guarda en el servidor y se pierde al recargar la página.

```json
{
  "query": "¿Y para qué sirve?",
  "top_k": 3,
  "history": [
    { "role": "user", "content": "¿Qué es Docker?" },
    { "role": "assistant", "content": "Docker es una plataforma de contenedores..." }
  ]
}
```

El recorte combina tres límites:

- `LLM_HISTORY_TURNS`: máximo de intercambios (usuario + asistente). `0` desactiva la memoria.
- `LLM_HISTORY_TOKEN_BUDGET`: tope duro de tokens para el historial. `0` = automático.
- `LLM_RESERVED_OUTPUT_TOKENS`: espacio reservado para la respuesta cuando `LLM_NUM_PREDICT=-1`.

El backend estima ~3,5 caracteres por token y conserva los turnos más recientes que quepan sin empezar por una respuesta huérfana. Con los valores por defecto (16 384 de contexto) caben ~8 intercambios de respuestas largas; con 8 192, unos 3. Las respuestas basadas en el hilo pueden etiquetarse como `[Fuente: Conversación]`. Cada petición registra en el log `[LLM] historial: N mensajes (~M tokens)`.

Si `LLM_HISTORY_TURNS=0`, el frontend sigue enviando la conversación pero el backend descarta todo el historial. La memoria se pierde al recargar la página porque vive en el estado de React, no en el servidor.

## Configuración (`.env`)

| Variable | Por defecto | Descripción |
| :--- | :--- | :--- |
| `OBSIDIAN_VAULT_PATH` | `./vault` | Ruta a la bóveda de Obsidian. |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | URL de Ollama. |
| `LLM_MODEL` | `lfm3:1.7b` | Modelo de generación. |
| `EMBED_MODEL` | `nomic-embed-text` | Modelo de embeddings. |
| `CHROMA_DIR` | `./data/chromadb` | Persistencia de ChromaDB. |
| `HASHES_FILE` | `./data/file_hashes.json` | Hashes para sincronización incremental. |
| `CHUNK_SIZE` | `750` | Tamaño de chunk. |
| `CHUNK_OVERLAP` | `100` | Solape entre chunks. |
| `TOP_K_RESULTS` | `3` | Fragmentos recuperados por consulta. |
| `LLM_NUM_CTX` | `16384` | Ventana de contexto solicitada a Ollama. |
| `LLM_NUM_PREDICT` | `-1` | Máximo de tokens de salida; `-1` = sin límite explícito. |
| `LLM_HISTORY_TURNS` | `8` | Intercambios previos máximos; `0` desactiva la memoria. |
| `LLM_HISTORY_TOKEN_BUDGET` | `0` | Tope de tokens para el historial; `0` = automático. |
| `LLM_RESERVED_OUTPUT_TOKENS` | `2048` | Tokens reservados para la respuesta si `LLM_NUM_PREDICT=-1`. |

`lfm3:1.7b` soporta hasta 262 144 tokens de contexto, pero aumentar el contexto consume más VRAM/RAM. Para RAG con historial, empieza con los 16 384 tokens por defecto y ajusta `LLM_NUM_CTX` según tu hardware.

## Pruebas y verificación

```powershell
# Integración: arranca ambos servicios, comprueba que responden y los detiene
python run.py --check

# Pipeline RAG directo (sin HTTP; requiere Ollama y una bóveda configurada)
python test_e2e.py

# Frontend
cd frontend
npm run lint
npm run build
```

## Solución de problemas

- **`el puerto 8000 ya está en uso`:** localiza el proceso con `Get-NetTCPConnection -LocalPort 8000` (o `netstat -ano | findstr :8000`) y ciérralo, o arranca con `--backend-port 8001 --frontend-port 5174`.
- **Indicador `offline` en el frontend:** el backend no responde en `127.0.0.1:8000`; revisa la terminal del backend. El frontend reintenta cada 15 s.
- **Error de conexión con Ollama:** comprueba `ollama list` y que el servicio esté arriba (`http://127.0.0.1:11434`).
- **El modelo no existe:** descárgalo con `ollama pull lfm3:1.7b` y `ollama pull nomic-embed-text`, o cambia `LLM_MODEL` / `EMBED_MODEL` en `.env`.
- **No recupera contexto:** las notas deben ser `.md` dentro de `OBSIDIAN_VAULT_PATH`. Añade notas y pulsa **Sincronizar** en la UI o llama a `POST /vault/sync`.
- **El asistente no recuerda el turno anterior:** comprueba que `LLM_HISTORY_TURNS` sea mayor que `0`, que hayas reiniciado el backend tras cambiar `.env` y que no hayas recargado la página. Si `LLM_HISTORY_TOKEN_BUDGET` es muy bajo, el historial puede recortarse por completo.
- **Reindexar desde cero:** detén los servicios y elimina el directorio `CHROMA_DIR` y el archivo `HASHES_FILE` de la bóveda activa. Al arrancar, se vuelven a generar los embeddings de esa bóveda.

Consulta el [README del frontend](frontend/README.md) para ver sus scripts y el contrato con la API.
