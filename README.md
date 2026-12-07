# RAG Local · Chat con tus notas de Obsidian

**Busca respuestas en tus propias notas sin tener que recordar en qué archivo las escribiste.** Escribe una pregunta y el asistente busca los fragmentos relevantes de tu bóveda Markdown para responder en tiempo real. La configuración por defecto mantiene el índice y el modelo en tu equipo.

[Ver la demo en 18 segundos](#así-se-ve) · [Probarlo en local](#pruébalo-en-local) · [Ver cómo funciona](#cómo-funciona)

## Así se ve

En la demo, el asistente consulta el protocolo del proyecto ficticio **Lumbre** y recupera un dato que está escrito en la bóveda: tras diez minutos sin métricas, la incidencia se registra con el código **`LUM-42`**.

![Demostración animada: una consulta a Lumbre, la respuesta en streaming y las métricas de Ollama](screenshots/demo-rag.gif)

[Descargar la demo en MP4](screenshots/demo-rag.mp4)

<details>
<summary>Ver las capturas del chat y del código Python resaltado</summary>

![Consulta a la bóveda de demostración: el chat devuelve las condiciones de apertura y el código LUM-42](screenshots/consulta-boveda-demo.png)

![Respuesta sobre asyncio.gather con un ejemplo de código Python y métricas de Ollama](screenshots/respuesta-con-codigo.png)

</details>

## Qué hace

- **Encuentra información por su significado.** Puedes formular la pregunta con tus propias palabras aunque la nota use otras.
- **Mantiene el hilo.** Puedes hacer una pregunta de seguimiento sin volver a explicar el contexto. Al recargar la página se pierde la conversación.
- **Actualiza solo lo necesario.** Las notas nuevas o modificadas se vuelven a indexar; las eliminadas salen del índice.
- **Muestra la respuesta conforme se genera.** El chat renderiza Markdown y código resaltado y, al terminar, muestra el tiempo de generación y los tokens por segundo que reporta Ollama.

**Stack:** Python · FastAPI · ChromaDB · Ollama · React · TypeScript · Vite · Tailwind CSS.

## Pruébalo en local

Necesitas **Python 3.10+**, **Node.js 24 LTS** con npm y **Ollama**. El repositorio incluye tres notas de ejemplo en [`vault-demo/`](vault-demo/), así que puedes probarlo sin instalar Obsidian ni usar tus propias notas.

### 1. Instala las dependencias y descarga los modelos

```powershell
# Desde la raíz del repositorio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

ollama pull lfm3:1.7b
ollama pull nomic-embed-text
```

En macOS/Linux, el venv se activa con `source .venv/bin/activate`.

### 2. Selecciona la bóveda de ejemplo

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

### 3. Arranca el chat

Con Ollama activo, ejecuta `python run.py` desde la raíz. El lanzador instala las dependencias del frontend si faltan y arranca los dos servicios. El backend indexa las notas al iniciar. Abre <http://127.0.0.1:5173> y prueba:

| Pregunta | Respuesta esperada |
| :--- | :--- |
| ¿Cuándo abro una incidencia en Lumbre y con qué código? | Tras diez minutos sin métricas, con el código `LUM-42`. |
| ¿En qué orden devuelve los resultados `asyncio.gather()`? | En el orden de los argumentos. |
| ¿Qué comando muestra cuánto espacio ocupa Docker? | `docker system df`. |

## Usa tu propia bóveda

Indica la ruta de la carpeta que contiene tus `.md` en el archivo `.env` de la raíz. Puede estar fuera del repositorio; usa comillas si la ruta contiene espacios. Si no defines `OBSIDIAN_VAULT_PATH`, el backend usa `./vault` y crea la carpeta vacía si no existe. Por ejemplo, en Windows:

```dotenv
OBSIDIAN_VAULT_PATH="D:/Mis notas/Obsidian"
CHROMA_DIR=./data/privado/chromadb
HASHES_FILE=./data/privado/file_hashes.json
```

Cada bóveda debe tener su propio directorio de ChromaDB y su propio archivo de hashes. Si alternas entre la demo y tu bóveda, cambia las tres rutas juntas y reinicia el backend: compartir el índice puede hacer que la sincronización borre entradas de la otra bóveda. Si ya tenías una bóveda configurada, conserva su pareja original de índice y hashes cuando vuelvas a ella. Para comprobar qué bóveda está activa, consulta `vault_path` en <http://127.0.0.1:8000/health>. Para indexar cambios en las notas de la bóveda activa sin reiniciar, pulsa **Sincronizar**.

Git ignora `vault/`, `data/` y `.env`; `vault-demo/` y `.env.example` están pensados para compartirse. Si guardas notas privadas en otra carpeta dentro del repositorio, añade esa carpeta a `.gitignore` antes de incluir archivos en Git.

## Cómo funciona

El patrón **RAG** (*generación aumentada por recuperación*) consiste aquí en buscar primero en las notas y pasar los fragmentos más relevantes al modelo antes de que responda.

```mermaid
flowchart LR
    Notes["Notas Markdown"] --> Index["Indexación incremental"]
    Index --> Chroma["ChromaDB"]
    Query["Pregunta"] --> Search["Búsqueda semántica"]
    Chroma --> Search
    Search --> Ollama["Ollama · lfm3:1.7b"]
    Ollama -->|"Respuesta y métricas"| UI["Chat React"]
```

| Componente | Dónde mirar |
| :--- | :--- |
| **Notas e índice** | El [parser](app/rag/parser.py) extrae metadatos y divide el Markdown por encabezados. El [índice](app/rag/vectorstore.py) usa SHA-256 para detectar cambios y `nomic-embed-text` para representar notas y consultas. |
| **API y modelo** | [FastAPI](app/main.py) gestiona la búsqueda y la sincronización. El [cliente de Ollama](app/llm/client.py) prepara el contexto, recorta el historial y transmite la respuesta y sus métricas. |
| **Interfaz** | [El frontend](frontend/README.md) presenta el chat, permite cancelar la generación y conserva el historial en memoria durante la sesión. |

<details>
<summary>Detalles de indexación</summary>

- Se calculan embeddings de las notas al arrancar o al llamar a `POST /vault/sync`, únicamente si son nuevas o cambiaron. Si Ollama no está disponible al arrancar, el backend avisa y puedes volver a sincronizar cuando esté activo.
- Por defecto, los fragmentos son de hasta 750 caracteres con 100 de solape. El índice se guarda en `data/chromadb` y los hashes en `data/file_hashes.json`, salvo que se configuren otras rutas.
- En cada `POST /chat`, se calcula el embedding de la pregunta para recuperar los fragmentos más cercanos. No se calcula un embedding de la respuesta ni de cada token generado.

</details>

## Referencia técnica

<details>
<summary>Arranque, opciones del lanzador y modo manual</summary>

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

</details>

<details>
<summary>API y memoria conversacional</summary>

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

</details>

<details>
<summary>Variables de configuración (.env)</summary>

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

</details>

<details>
<summary>Pruebas y solución de problemas</summary>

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

### Solución de problemas

- **El puerto 8000 ya está en uso:** localiza el proceso con `Get-NetTCPConnection -LocalPort 8000` y libera el puerto antes de arrancar la demo. El cliente espera el backend en `127.0.0.1:8000`.
- **Indicador `offline` en el frontend:** el backend no responde en `127.0.0.1:8000`; revisa la terminal del backend. El frontend reintenta cada 15 s.
- **Error de conexión con Ollama:** comprueba `ollama list` y que el servicio esté arriba (`http://127.0.0.1:11434`).
- **El modelo no existe:** descárgalo con `ollama pull lfm3:1.7b` y `ollama pull nomic-embed-text`, o cambia `LLM_MODEL` / `EMBED_MODEL` en `.env`.
- **No recupera contexto:** las notas deben ser `.md` dentro de `OBSIDIAN_VAULT_PATH`. Añade notas y pulsa **Sincronizar** en la UI o llama a `POST /vault/sync`.
- **El asistente no recuerda el turno anterior:** comprueba que `LLM_HISTORY_TURNS` sea mayor que `0`, que hayas reiniciado el backend tras cambiar `.env` y que no hayas recargado la página. Si `LLM_HISTORY_TOKEN_BUDGET` es muy bajo, el historial puede recortarse por completo.
- **Reindexar desde cero:** detén los servicios y elimina el directorio `CHROMA_DIR` y el archivo `HASHES_FILE` de la bóveda activa. Al arrancar, se vuelven a generar los embeddings de esa bóveda.

</details>
