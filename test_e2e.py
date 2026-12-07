import asyncio
from app.rag.vectorstore import ObsidianVectorStore
from app.llm.client import stream_chat_response


def main():
    print("1. Inicializando VectorStore...", flush=True)
    store = ObsidianVectorStore()

    print("2. Sincronizando notas de la boveda...", flush=True)
    store.sync_vault()

    query = "Como limpiar espacio en Docker?"
    print(f"\n3. Busqueda semantica para: '{query}'...", flush=True)
    docs = store.search(query, k=2)
    print(f"   Fragmentos recuperados: {len(docs)}", flush=True)
    for i, d in enumerate(docs):
        print(f"   [{i+1}] Source: {d.metadata.get('source')} | Tags: {d.metadata.get('tags')}", flush=True)
        print(f"       Topic: {d.metadata.get('topic')}", flush=True)

    print("\n4. Inferencia con lfm3:1.7b (Streaming):\n---", flush=True)

    async def run_query():
        async for token in stream_chat_response(query, docs):
            print(token, end="", flush=True)
        print("\n--- Fin de respuesta ---", flush=True)

    asyncio.run(run_query())


if __name__ == "__main__":
    main()
