"""Training-data bridge tests for the eight NPC LoRA datasets."""

import json
from pathlib import Path

import pytest

from scripts.migrate_training_data_to_model_story_output import (
    DATASET_FILENAMES,
    DATA_DIR,
    _convert_target,
    load_quarantine,
    main as migrate_main,
    migrate_file,
    verify_quarantine,
)
from scripts.validate_training_data import validate_data_dir


def _message(role: str, content: str) -> dict[str, str]:
    return {"role": role, "content": content}


def test_convert_target_accepts_every_author_output_shape() -> None:
    plain = _convert_target("先確認親眼所見的痕跡。")
    legacy = _convert_target(
        json.dumps(
            {"relation_delta": 1, "line": "我會先聽完雙方證詞。"},
            ensure_ascii=False,
        )
    )
    structured = _convert_target(
        json.dumps(
            {
                "intent_summary": "回應玩家。",
                "npc_dialogue": [
                    {"text": "先查證。", "emotion": "calm"}
                ],
                "event_proposals": [
                    {
                        "event_type": "untrusted",
                    }
                ],
            },
            ensure_ascii=False,
        )
    )

    assert plain["npc_dialogue"][0]["text"] == "先確認親眼所見的痕跡。"
    assert legacy["npc_dialogue"][0]["text"] == "我會先聽完雙方證詞。"
    assert structured["npc_dialogue"][0]["text"] == "先查證。"
    assert plain["event_proposals"] == []
    assert legacy["event_proposals"] == []
    assert structured["event_proposals"] == []


def test_migration_preserves_context_and_converts_every_assistant(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source.jsonl"
    destination = tmp_path / "normalized.jsonl"
    row = {
        "messages": [
            _message(
                "system",
                "你是遊戲 NPC，只輸出台詞。\n"
                "角色：安德烈\n場景：鳴霖邊界\n信任度：中",
            ),
            _message("user", "你先看見了什麼？"),
            _message("assistant", "我先看見地上的裂痕。"),
            _message("user", "接著呢？"),
            _message(
                "assistant",
                '{"relation_delta":0,"line":"再比對兩份證詞。"}',
            ),
        ]
    }
    original = json.dumps(row, ensure_ascii=False) + "\n"
    source.write_text(original, encoding="utf-8")

    assert migrate_file(
        source,
        "andre",
        check=False,
        destination=destination,
    )
    assert source.read_text(encoding="utf-8") == original

    normalized = json.loads(destination.read_text(encoding="utf-8"))
    system_prompt = normalized["messages"][0]["content"]
    assert "ModelStoryOutput" in system_prompt
    assert "場景：鳴霖邊界" in system_prompt
    assert "信任度：中" in system_prompt
    assistants = [
        json.loads(message["content"])
        for message in normalized["messages"]
        if message["role"] == "assistant"
    ]
    assert [row["npc_dialogue"][0]["text"] for row in assistants] == [
        "我先看見地上的裂痕。",
        "再比對兩份證詞。",
    ]
    assert not migrate_file(destination, "andre", check=True)


def test_migration_rejects_in_place_output(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "source.jsonl"
    original = json.dumps({"messages": [
        _message("system", "原始設定"),
        _message("user", "你好"),
        _message("assistant", "你好。"),
    ]}, ensure_ascii=False) + "\n"
    source.write_text(original, encoding="utf-8")

    with pytest.raises(ValueError, match="independent destination"):
        migrate_file(source, "andre", check=False)
    with pytest.raises(ValueError, match="must differ"):
        migrate_file(source, "andre", check=False, destination=source)
    assert source.read_text(encoding="utf-8") == original

    monkeypatch.setattr("sys.argv", ["migrate_training_data"])
    with pytest.raises(SystemExit) as exc:
        migrate_main()
    assert exc.value.code == 2
    monkeypatch.setattr("scripts.migrate_training_data_to_model_story_output.DATA_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["migrate_training_data", "--output-dir", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        migrate_main()
    assert exc.value.code == 2
    assert source.read_text(encoding="utf-8") == original


def test_validator_reports_dataset_line_for_schema_error(tmp_path: Path, monkeypatch) -> None:
    filename = "invalid.jsonl"
    monkeypatch.setattr("scripts.validate_training_data.DATASET_FILENAMES", {"andre": filename})
    (tmp_path / filename).write_text(json.dumps({"messages": [
        _message("system", "ModelStoryOutput"),
        _message("user", "你好"),
        _message("assistant", json.dumps({
            "intent_summary": "回應",
            "npc_dialogue": [],
            "event_proposals": [],
        }, ensure_ascii=False)),
    ]}, ensure_ascii=False) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="invalid.jsonl:1: invalid assistant target 1"):
        validate_data_dir(tmp_path)


def test_all_author_datasets_export_and_validate_without_rewriting_sources(
    tmp_path: Path,
) -> None:
    expected_rows = 0
    expected_targets = 0
    quarantine = load_quarantine()
    assert sum(map(len, quarantine.values())) == 7
    for npc_id, filename in DATASET_FILENAMES.items():
        source = DATA_DIR / filename
        source_text = source.read_text(encoding="utf-8")
        for line_number, line in enumerate(source_text.splitlines(), 1):
            if not line.strip():
                continue
            if line_number in quarantine.get(filename, {}):
                continue
            row = json.loads(line)
            expected_rows += 1
            expected_targets += sum(
                message.get("role") == "assistant"
                for message in row["messages"]
            )
        migrate_file(
            source,
            npc_id,
            check=False,
            destination=tmp_path / filename,
            quarantine=quarantine.get(filename),
        )
        assert source.read_text(encoding="utf-8") == source_text

    assert validate_data_dir(tmp_path) == (
        expected_rows,
        expected_targets,
    )
    assert set(path.name for path in tmp_path.glob("*.jsonl")) == set(
        DATASET_FILENAMES.values()
    )
    assert (expected_rows, expected_targets) == (3430, 3467)


def test_quarantine_refuses_changed_source_before_export(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "source.jsonl"
    destination = tmp_path / "normalized.jsonl"
    source.write_text('{"messages":"changed"}\n', encoding="utf-8")

    monkeypatch.setattr("scripts.migrate_training_data_to_model_story_output.DATA_DIR", tmp_path)
    with pytest.raises(ValueError, match="quarantine source changed"):
        verify_quarantine({source.name: {1: "0" * 64}})
    with pytest.raises(ValueError, match="quarantine source changed"):
        migrate_file(
            source,
            "veta",
            check=False,
            destination=destination,
            quarantine={1: "0" * 64},
        )
    assert not destination.exists()
