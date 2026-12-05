"""Validation and authorization tests for the reviewed starter RAG corpus."""

import pytest

from backend.content import rag_corpus
from backend.content.rag_corpus import load_rag_corpus, reviewed_knowledge_for_npc


def test_rag_corpus_has_unique_traceable_chunks() -> None:
    entries = load_rag_corpus()

    assert len(entries) == 7
    assert len({entry.chunk_id for entry in entries}) == len(entries)
    assert {npc_id for entry in entries for npc_id in entry.npc_ids} == {
        "vidalia",
        "menmesvento",
        "veta",
    }
    assert all(entry.source_id and entry.source_locator for entry in entries)
    assert {entry.visibility for entry in entries} == {"public", "conditional"}
    assert {entry.canon_version for entry in entries} == {1, 2}


def test_reviewed_knowledge_never_crosses_npc_or_version_boundary() -> None:
    vidalia = reviewed_knowledge_for_npc(
        "vidalia", current_turn=0, setting_version=2
    )
    menmesvento = reviewed_knowledge_for_npc(
        "menmesvento", current_turn=0, setting_version=2
    )
    veta = reviewed_knowledge_for_npc(
        "veta", current_turn=0, setting_version=1, scene_id="veta_source"
    )

    assert {item.subject_key for item in vidalia} == {
        "vidalia.profile",
        "vidalia.life_spring",
        "vidalia.investigation",
    }
    assert {item.subject_key for item in menmesvento} == {
        "menmesvento.profile",
        "menmesvento.names",
        "menmesvento.scroll",
    }
    assert {item.subject_key for item in veta} == {"veta.awakening"}
    assert "世界及居民仍然存在" in veta[0].content
    assert reviewed_knowledge_for_npc(
        "vidalia", current_turn=0, setting_version=1
    ) == []
    assert reviewed_knowledge_for_npc(
        "veta", current_turn=0, setting_version=2, scene_id="veta_source"
    ) == []
    assert all(item.source_kind == "reviewed_rag_corpus" for item in vidalia)


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("命脈之泉怎麼了？", ["vidalia.life_spring"]),
        ("那口　泉眼為什麼停了？", ["vidalia.life_spring"]),
        ("維達利亞，午餐吃什麼？", []),
        ("你是誰？命脈之泉的泉水異象和灰燼要怎麼查？",
         ["vidalia.life_spring", "vidalia.profile"]),
    ],
)
def test_dialogue_ranks_matching_topic_aliases_and_limits_context(question, expected) -> None:
    items = reviewed_knowledge_for_npc(
        "vidalia", current_turn=0, setting_version=2, dialogue_query=question
    )
    assert [item.subject_key for item in items] == expected


def test_matching_chunks_still_require_all_permissions(monkeypatch) -> None:
    template = load_rag_corpus()[0]
    restrictions = {
        "other_npc": {"npc_ids": ("menmesvento",)},
        "other_version": {"canon_version": 1},
        "future_turn": {"available_from_turn": 5},
        "session_bound": {"session_id": "other-save"},
        "author_only": {"visibility": "private"},
        "secret": {"visibility": "secret"},
        "unknown_condition": {"visibility": "conditional", "unlock_condition": "unknown"},
    }
    entries = tuple(
        template.model_copy(update={"chunk_id": key, **values})
        for key, values in restrictions.items()
    )
    monkeypatch.setattr(rag_corpus, "load_rag_corpus", lambda: entries)

    assert reviewed_knowledge_for_npc(
        "vidalia", current_turn=4, setting_version=2, scene_id="veta_source",
        dialogue_query="你是誰？可以自我介紹嗎？",
    ) == []
