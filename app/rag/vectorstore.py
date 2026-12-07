import json
import hashlib
import threading
from pathlib import Path
from typing import List, Dict, Set, Optional
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document
from app.rag.parser import parse_obsidian_note
from app.config import settings

IGNORED_DIRECTORIES: Set[str] = {".obsidian", ".trash", ".git"}


class ObsidianVectorStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._embeddings = OllamaEmbeddings(
            model=settings.embed_model,
            base_url=settings.ollama_url
        )
        self._vector_store = Chroma(
            collection_name="obsidian_notes",
            embedding_function=self._embeddings,
            persist_directory=str(settings.chroma_dir)
        )
        self._hashes_file = settings.hashes_file
        self._file_hashes: Dict[str, str] = self._load_hashes()

    def _load_hashes(self) -> Dict[str, str]:
        if self._hashes_file.exists():
            try:
                with open(self._hashes_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_hashes(self) -> None:
        self._hashes_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self._hashes_file, "w", encoding="utf-8") as f:
            json.dump(self._file_hashes, f, indent=2)

    @staticmethod
    def _compute_hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def _is_path_ignored(relative_path: Path) -> bool:
        return any(part in IGNORED_DIRECTORIES or part.startswith(".") for part in relative_path.parts)

    def sync_vault(self) -> None:
        """Sincroniza notas de la bóveda de forma incremental y thread-safe."""
        vault = settings.obsidian_vault_path
        if not vault.exists():
            vault.mkdir(parents=True, exist_ok=True)
            print(f"[VectorStore] Carpeta de bóveda inicializada en: {vault}")
            return

        with self._lock:
            all_files = [f for f in vault.rglob("*.md") if not self._is_path_ignored(f.relative_to(vault))]
            current_sources = {f.relative_to(vault).as_posix() for f in all_files}
            has_changes = False

            # 1. Limpieza de notas eliminadas en Obsidian
            deleted_sources = set(self._file_hashes.keys()) - current_sources
            for del_src in deleted_sources:
                print(f"[VectorStore] Eliminando nota borrada: {del_src}")
                self._vector_store._collection.delete(where={"source": del_src})
                del self._file_hashes[del_src]
                has_changes = True

            # 2. Indexación de notas nuevas o modificadas
            for file_path in all_files:
                rel_path = file_path.relative_to(vault).as_posix()
                try:
                    content = file_path.read_text(encoding="utf-8")
                except Exception as err:
                    print(f"[VectorStore] Error leyendo {rel_path}: {err}")
                    continue

                new_hash = self._compute_hash(content)
                if self._file_hashes.get(rel_path) == new_hash:
                    continue

                print(f"[VectorStore] Indexando nota: {rel_path}")
                # Borrar chunks previos de este archivo antes de insertar
                self._vector_store._collection.delete(where={"source": rel_path})

                docs = parse_obsidian_note(rel_path, content)
                if docs:
                    self._vector_store.add_documents(docs)

                self._file_hashes[rel_path] = new_hash
                has_changes = True

            if has_changes:
                self._save_hashes()
                print("[VectorStore] Sincronización completada exitosamente.")

    def search(self, query: str, k: Optional[int] = None) -> List[Document]:
        limit = k or settings.top_k_results
        with self._lock:
            return self._vector_store.similarity_search(query, k=limit)
