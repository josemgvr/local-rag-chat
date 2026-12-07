from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Rutas del Sistema
    obsidian_vault_path: Path = Path("./vault")
    chroma_dir: Path = Path("./data/chromadb")
    hashes_file: Path = Path("./data/file_hashes.json")

    # Servicios de Inferencia (Ollama)
    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "lfm3:1.7b"
    embed_model: str = "nomic-embed-text"

    # Ventana de contexto y límite de generación (tokens)
    llm_num_ctx: int = 16384
    llm_num_predict: int = -1  # -1 = sin límite explícito

    # Memoria conversacional (historial)
    llm_history_turns: int = 8  # 0 = desactivada
    llm_history_token_budget: int = 0  # 0 = automático según num_ctx
    llm_reserved_output_tokens: int = 2048  # reserva si num_predict = -1

    # Parámetros RAG
    chunk_size: int = 750
    chunk_overlap: int = 100
    top_k_results: int = 3

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
