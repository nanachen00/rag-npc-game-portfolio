"""Load the reviewed, retrieval-ready NPC knowledge corpus."""

from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Literal
import unicodedata

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.content import KnowledgeItem


CORPUS_PATH = Path(__file__).resolve().parents[2] / "rag" / "corpus" / "npc_knowledge.jsonl"
MAX_DIALOGUE_CHUNKS = 2


class RAGCorpusEntry(BaseModel):
    """One source-traceable chunk that may be embedded without changing metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: str = Field(..., min_length=1, max_length=120)
    text: str = Field(..., min_length=1)
    npc_ids: tuple[str, ...] = Field(..., min_length=1)
    session_id: str | None = None
    visibility: Literal["public", "conditional", "private", "secret"]
    knowledge_type: str = Field(..., min_length=1, max_length=50)
    unlock_condition: str = Field(..., min_length=1, max_length=100)
    available_from_turn: int = Field(..., ge=0)
    canon_version: int = Field(..., ge=1)
    source_id: str = Field(..., min_length=1, max_length=100)
    source_locator: str = Field(..., min_length=1, max_length=500)
    epistemic_status: Literal["confirmed", "provisional", "hearsay"]
    keywords: tuple[str, ...] = ()
    spoken_reply: str | None = Field(default=None, min_length=1, max_length=250)
    withheld_query_terms: tuple[str, ...] = ()
    withheld_reply: str | None = Field(default=None, min_length=1, max_length=250)

    def as_knowledge_item(self) -> KnowledgeItem:
        return KnowledgeItem(
            knowledge_id=self.chunk_id,
            subject_key=self.chunk_id.rsplit(".v", 1)[0],
            content=self.text,
            epistemic_status=self.epistemic_status,
            source_kind="reviewed_rag_corpus",
            source_id=self.source_id,
            acquired_turn=0,
            provenance={
                "source_locator": self.source_locator,
                "visibility": self.visibility,
                "knowledge_type": self.knowledge_type,
                "unlock_condition": self.unlock_condition,
                "canon_version": self.canon_version,
                "keywords": list(self.keywords),
                **({"spoken_reply": self.spoken_reply} if self.spoken_reply else {}),
            },
        )


@lru_cache(maxsize=1)
def load_rag_corpus() -> tuple[RAGCorpusEntry, ...]:
    """Validate every JSONL row at startup or first authorized retrieval."""

    entries: list[RAGCorpusEntry] = []
    seen_ids: set[str] = set()
    with CORPUS_PATH.open(encoding="utf-8") as corpus_file:
        for line_number, raw_line in enumerate(corpus_file, 1):
            line = raw_line.strip()
            if not line:
                continue
            entry = RAGCorpusEntry.model_validate(json.loads(line))
            if entry.chunk_id in seen_ids:
                raise ValueError(
                    f"Duplicate RAG chunk_id '{entry.chunk_id}' on line {line_number}"
                )
            seen_ids.add(entry.chunk_id)
            entries.append(entry)
    return tuple(entries)


def _normalize_search_text(text: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def _is_revealed(entry: RAGCorpusEntry, scene_id: str | None) -> bool:
    if entry.visibility == "public":
        return entry.unlock_condition == "always"
    if entry.visibility == "conditional" and entry.unlock_condition == "at_veta_source":
        return scene_id == "veta_source"
    return False


def _is_authorized(
    entry: RAGCorpusEntry, npc_id: str, current_turn: int, setting_version: int,
    scene_id: str | None,
) -> bool:
    return (
        entry.session_id is None
        and npc_id in entry.npc_ids
        and entry.available_from_turn <= current_turn
        and entry.canon_version == setting_version
        and _is_revealed(entry, scene_id)
    )


def withheld_dialogue_reply(
    dialogue_query: str, *, npc_id: str, current_turn: int, setting_version: int,
    scene_id: str,
) -> str | None:
    """Use only the approved uncertainty line for an unrevealed, matched topic."""

    question = _normalize_search_text(dialogue_query)
    for entry in load_rag_corpus():
        if entry.session_id is not None or not entry.withheld_reply:
            continue
        if _is_authorized(entry, npc_id, current_turn, setting_version, scene_id):
            continue
        for term in entry.withheld_query_terms:
            alias = _normalize_search_text(term)
            if len(alias) >= 2 and alias in question:
                return entry.withheld_reply
    return None


def reviewed_knowledge_for_npc(
    npc_id: str,
    *,
    current_turn: int,
    setting_version: int,
    scene_id: str | None = None,
    dialogue_query: str | None = None,
) -> list[KnowledgeItem]:
    """Filter by story permissions, then rank by reviewed topic aliases for dialogue."""

    authorized = [
        entry
        for entry in load_rag_corpus()
        if _is_authorized(entry, npc_id, current_turn, setting_version, scene_id)
    ]
    if dialogue_query is None:
        return [entry.as_knowledge_item() for entry in authorized]

    query = _normalize_search_text(dialogue_query)
    ranked: list[tuple[tuple[int, int], RAGCorpusEntry]] = []
    for entry in authorized:
        aliases = {_normalize_search_text(keyword) for keyword in entry.keywords}
        matches = {alias for alias in aliases if len(alias) >= 2 and alias in query}
        if matches:
            ranked.append(((max(map(len, matches)), len(matches)), entry))
    ranked.sort(key=lambda candidate: candidate[0], reverse=True)
    return [entry.as_knowledge_item() for _, entry in ranked[:MAX_DIALOGUE_CHUNKS]]
