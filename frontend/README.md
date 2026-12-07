# Obsidian RAG — Interfaz React

Cliente local para consultar una bóveda de Obsidian a través del backend FastAPI (`lfm3:1.7b` + ChromaDB). Renderiza Markdown y bloques de código, permite cancelar la generación, mantiene el hilo de la conversación enviando los turnos previos y muestra telemetría real de tokens por segundo enviada por Ollama al final del stream.

## Stack

- React 19 + TypeScript + Vite
- Tailwind CSS v4 (tokens de diseño declarados con `@theme` en `src/index.css`)
- `react-markdown` para el contenido y `highlight.js` (lenguajes comunes) para el código
- `lucide-react` para iconografía

## Puesta en marcha

La forma más rápida es arrancar backend y frontend juntos desde la raíz del proyecto:

```powershell
python run.py
```

El lanzador espera a que ambos servicios respondan y los detiene con `Ctrl+C`. Si prefieres hacerlo manualmente:

1. Backend en `http://127.0.0.1:8000`, desde la raíz del repositorio:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload --port 8000
   ```

2. Frontend, desde la raíz del repositorio en otra terminal:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

3. Abre `http://localhost:5173`.

## Scripts

| Script | Descripción |
| :--- | :--- |
| `npm run dev` | Servidor de desarrollo con HMR |
| `npm run build` | Type-check (`tsc -b`) y build de producción |
| `npm run preview` | Sirve el build de producción |
| `npm run lint` | Oxlint |

## Contrato con el backend

- `GET /health` → estado, ruta de la bóveda y modelos activos.
- `POST /vault/sync` → sincronización incremental en segundo plano.
- `POST /chat` (`{ query, top_k, history }`) → `text/plain` en streaming. `history` contiene los turnos previos (máximo 40 mensajes desde la UI); el backend los recorta según `LLM_HISTORY_TURNS` y el presupuesto de `num_ctx`. Al final del stream emite `\n\n__METRICS__:{"tps":…,"tokens":…,"duration":…}`, que el hook `useChatStream` separa del texto visible y usa para la telemetría.
