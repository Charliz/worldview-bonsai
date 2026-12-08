from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from app.worldview.config_loader import load_retrieval_config
from app.worldview.paths import resolve_pack_dir
from app.worldview.retrieval.keyword_store import save_chunks
from app.worldview.text_utils import windows

CHAPTER_HEADING_RE = re.compile(r"(?im)^\s*CHAPTER\s+[IVXLCDM0-9]+\.?\s*$")

MVP_ALLOWED_SOURCES = {
    "cambridge_1820_1914": {
        "bristed_1852_five_years",
        "everett_1865_on_the_cam",
    },
    "heidelberg_1840_1914": {"howitt_1841_student_life_germany"},
}


@dataclass(frozen=True)
class SourceMeta:
    source_id: str
    title: str
    author: str
    year: int | None


def parse_sources_yaml(path: Path) -> list[SourceMeta]:
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not parsed:
        return []
    if not isinstance(parsed, list):
        raise ValueError(f"Invalid sources.yaml format at {path}: expected a list")
    return [_to_meta(item) for item in parsed if isinstance(item, dict)]


def _to_meta(raw: dict) -> SourceMeta:
    year = raw.get("year")
    year_value: int | None = (
        int(year) if year is not None and str(year).isdigit() else None
    )
    return SourceMeta(
        source_id=str(raw.get("id", "")),
        title=str(raw.get("title", "")),
        author=str(raw.get("author", "")),
        year=year_value,
    )


def _resolve_source_text_path(sources_dir: Path, source_id: str) -> Path:
    txt_files = sorted(sources_dir.glob("*.txt"))
    if not txt_files:
        raise FileNotFoundError(f"No source text files found in {sources_dir}")

    for path in txt_files:
        stem = path.stem
        if stem == source_id or stem.startswith(source_id) or source_id in stem:
            return path

    if len(txt_files) == 1:
        return txt_files[0]

    raise FileNotFoundError(
        f"Cannot map source_id '{source_id}' to a .txt file in {sources_dir}"
    )


def _window_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    words = text.split()
    slices = windows(words, size=chunk_size, overlap=overlap)
    return [" ".join(chunk_words) for chunk_words in slices if chunk_words]


def _chapter_sections(text: str) -> list[tuple[str, str]]:
    # Returns list of (chapter_title, chapter_text)
    lines = text.splitlines()
    heading_indexes = [
        idx for idx, line in enumerate(lines) if CHAPTER_HEADING_RE.match(line)
    ]
    if not heading_indexes:
        return [("", text)]

    sections: list[tuple[str, str]] = []
    for i, start_idx in enumerate(heading_indexes):
        end_idx = heading_indexes[i + 1] if i + 1 < len(heading_indexes) else len(lines)
        chapter_title = lines[start_idx].strip()
        chapter_text = "\n".join(lines[start_idx + 1 : end_idx]).strip()
        if chapter_text:
            sections.append((chapter_title, chapter_text))
    return sections if sections else [("", text)]


def build_pack_index(pack_id: str) -> list[dict]:
    pack_dir = resolve_pack_dir(pack_id)
    pack_key = pack_dir.name
    config = load_retrieval_config()

    sources_yaml = pack_dir / "sources" / "sources.yaml"
    if not sources_yaml.exists():
        raise FileNotFoundError(f"sources.yaml not found for pack '{pack_id}'")

    allowed_sources = MVP_ALLOWED_SOURCES.get(pack_key)
    metas = parse_sources_yaml(sources_yaml)
    if allowed_sources is not None:
        metas = [meta for meta in metas if meta.source_id in allowed_sources]

    chunks: list[dict] = []

    for meta in metas:
        source_text_path = _resolve_source_text_path(
            pack_dir / "sources", meta.source_id
        )
        text = source_text_path.read_text(encoding="utf-8", errors="ignore")

        if (
            pack_key == "heidelberg_1840_1914"
            and meta.source_id == "howitt_1841_student_life_germany"
        ):
            sections = _chapter_sections(text)
        else:
            sections = [("", text)]

        source_chunk_counter = 0
        for chapter_idx, (chapter_title, section_text) in enumerate(sections, start=1):
            for chunk_text in _window_chunks(
                section_text,
                chunk_size=config.chunk_size_tokens,
                overlap=config.chunk_overlap_tokens,
            ):
                source_chunk_counter += 1
                chapter_suffix = f"ch{chapter_idx}" if chapter_title else "ch0"
                chunk_id = (
                    f"{meta.source_id}::{chapter_suffix}::c{source_chunk_counter:04d}"
                )
                chunks.append(
                    {
                        "chunk_id": chunk_id,
                        "pack_id": pack_key,
                        "source_id": meta.source_id,
                        "title": meta.title,
                        "author": meta.author,
                        "year": meta.year,
                        "chapter": chapter_title or None,
                        "text": chunk_text,
                    }
                )

    out_path = pack_dir / "index" / "chunks.json"
    save_chunks(out_path, chunks)
    return chunks


def build_all_indexes() -> dict[str, int]:
    results: dict[str, int] = {}
    for pack in ["cambridge_1820_1914", "heidelberg_1840_1914"]:
        chunks = build_pack_index(pack)
        results[pack] = len(chunks)
    return results
