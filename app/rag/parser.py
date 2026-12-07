import os
import re
import yaml
from typing import List, Tuple, Dict, Any
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter, Language
from app.config import settings

# Constantes y separadores precompilados (DRY)
_HEADERS_TO_SPLIT = [
    ("#", "header_1"),
    ("##", "header_2"),
    ("###", "header_3"),
]

_MARKDOWN_HEADER_SPLITTER = MarkdownHeaderTextSplitter(
    headers_to_split_on=_HEADERS_TO_SPLIT,
    strip_headers=False
)

_MARKDOWN_SYNTAX_SPLITTER = RecursiveCharacterTextSplitter.from_language(
    language=Language.MARKDOWN,
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap
)

_YAML_PATTERN = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_INLINE_TAG_PATTERN = re.compile(r"(?<!\S)#([a-zA-Z0-9_\-]+)")
_WIKILINK_ALIAS_PATTERN = re.compile(r"\[\[[^\]|]+\|([^\]]+)\]\]")
_WIKILINK_PLAIN_PATTERN = re.compile(r"\[\[([^\]]+)\]\]")
_EMBED_PATTERN = re.compile(r"!\[\[.*?\]\]")
_HEADER_CHECK_PATTERN = re.compile(r"(?m)^#{1,3}\s+")


def extract_obsidian_metadata(raw_text: str) -> Tuple[Dict[str, Any], str]:
    """Extrae metadatos del Frontmatter YAML e inline tags, devolviendo el texto limpio."""
    metadata: Dict[str, Any] = {"tags": [], "aliases": []}
    content = raw_text

    match = _YAML_PATTERN.match(raw_text)
    if match:
        try:
            parsed = yaml.safe_load(match.group(1))
            if isinstance(parsed, dict):
                tags = parsed.get("tags", [])
                if isinstance(tags, str):
                    tags = [t.strip() for t in tags.split(",")]
                metadata["tags"] = tags if isinstance(tags, list) else []
                metadata["aliases"] = parsed.get("aliases", [])
        except Exception:
            pass
        content = raw_text[match.end():]

    inline_tags = _INLINE_TAG_PATTERN.findall(content)
    if inline_tags:
        metadata["tags"] = sorted(list(set(metadata["tags"] + inline_tags)))

    return metadata, content.strip()


def normalize_wikilinks(text: str) -> str:
    """Convierte enlaces de Obsidian a texto plano legible."""
    text = _WIKILINK_ALIAS_PATTERN.sub(r"\1", text)
    text = _WIKILINK_PLAIN_PATTERN.sub(r"\1", text)
    return _EMBED_PATTERN.sub("", text)


def extract_topic_title(clean_text: str, fallback_title: str) -> str:
    """Obtiene un título semántico de la primera línea representativa."""
    lines = [line.strip() for line in clean_text.splitlines() if line.strip()]
    if lines:
        cleaned_first_line = re.sub(r"^[#*\-\s]+", "", lines[0]).strip()
        if cleaned_first_line:
            return cleaned_first_line[:60]
    return fallback_title


def parse_obsidian_note(relative_path: str, raw_content: str) -> List[Document]:
    """Función orquestadora de parsing para una nota de Obsidian."""
    metadata, clean_text = extract_obsidian_metadata(raw_content)
    clean_text = normalize_wikilinks(clean_text)

    if not clean_text:
        return []

    fallback_title = os.path.basename(relative_path)
    topic = extract_topic_title(clean_text, fallback_title)

    if _HEADER_CHECK_PATTERN.search(clean_text):
        header_splits = _MARKDOWN_HEADER_SPLITTER.split_text(clean_text)
        raw_chunks = _MARKDOWN_SYNTAX_SPLITTER.split_documents(header_splits)
    else:
        raw_chunks = _MARKDOWN_SYNTAX_SPLITTER.create_documents([clean_text])

    posix_path = relative_path.replace("\\", "/")
    tags_string = ", ".join(metadata["tags"])

    valid_documents: List[Document] = []
    for idx, chunk in enumerate(raw_chunks):
        content = chunk.page_content.strip()
        if content:
            chunk.metadata.update({
                "source": posix_path,
                "topic": topic,
                "tags": tags_string,
                "chunk_index": idx
            })
            valid_documents.append(chunk)

    return valid_documents
