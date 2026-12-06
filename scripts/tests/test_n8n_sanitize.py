import json
import shutil
from pathlib import Path

import pytest

import n8n_sanitize

FIXTURE = Path(__file__).parent / "fixtures" / "n8n_raw_export.json"


def _sanitized() -> dict[str, object]:
    return n8n_sanitize.sanitize_workflow(json.loads(FIXTURE.read_text()))


def test_removes_pin_data_and_volatile_fields() -> None:
    clean = _sanitized()

    for key in ("pinData", "versionId", "createdAt", "updatedAt", "triggerCount"):
        assert key not in clean
    assert clean["id"] == "wf123"  # kept: re-import updates the same workflow


def test_removes_instance_id_keeps_other_meta() -> None:
    assert _sanitized()["meta"] == {"templateCredsSetupCompleted": True}


def test_strips_credential_ids_keeps_names() -> None:
    nodes = _sanitized()["nodes"]
    assert isinstance(nodes, list)

    assert nodes[0]["credentials"] == {"httpHeaderAuth": {"name": "Lead Radar API"}}


def test_replaces_public_webhook_domain_but_not_localhost() -> None:
    nodes = _sanitized()["nodes"]
    assert isinstance(nodes, list)
    params = nodes[1]["parameters"]

    assert params["callback"] == "https://example.invalid/webhook/abc-123"
    assert params["local"] == "http://localhost:5678/webhook/abc-123"


def test_sanitize_is_idempotent() -> None:
    once = _sanitized()
    assert n8n_sanitize.sanitize_workflow(once) == once


def test_rejects_non_workflow_json() -> None:
    with pytest.raises(n8n_sanitize.SanitizeError):
        n8n_sanitize.sanitize_workflow({"name": "no nodes"})


def test_check_mode_fails_on_raw_and_passes_after_rewrite(tmp_path: Path) -> None:
    target = tmp_path / "wf.json"
    shutil.copy(FIXTURE, target)

    assert n8n_sanitize.main(["--check", str(target)]) == 1
    assert n8n_sanitize.main([str(target)]) == 0
    assert n8n_sanitize.main(["--check", str(target)]) == 0


def test_out_dir_names_file_by_workflow_name(tmp_path: Path) -> None:
    assert n8n_sanitize.main(["--out-dir", str(tmp_path), str(FIXTURE)]) == 0
    assert (tmp_path / "daily-pipeline.json").exists()


def test_invalid_json_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    broken = tmp_path / "broken.json"
    broken.write_text("{not json")

    assert n8n_sanitize.main(["--check", str(broken)]) == 1
    assert "invalid JSON" in capsys.readouterr().err


def test_resets_config_node_values() -> None:
    config = {
        "name": "Config",
        "parameters": {"assignments": {"assignments": [{"name": "telegram_chat_id", "value": "123"}]}},
    }

    clean = n8n_sanitize.sanitize_workflow({"nodes": [config]})

    assert clean["nodes"][0]["parameters"]["assignments"]["assignments"] == [
        {"name": "telegram_chat_id", "value": "SET_ME"}
    ]
