from n8n_config import fill_config


def test_fill_config_takes_upper_case_env_keys_and_reports_empty_ones() -> None:
    config = {
        "name": "Config",
        "parameters": {
            "assignments": {
                "assignments": [
                    {"name": "telegram_chat_id", "value": "SET_ME"},
                    {"name": "airtable_base_id", "value": "SET_ME"},
                ]
            }
        },
    }
    workflow = {"nodes": [config, {"name": "Other", "parameters": {}}]}

    missing = fill_config(workflow, {"TELEGRAM_CHAT_ID": "42", "AIRTABLE_BASE_ID": ""})

    values = [a["value"] for a in config["parameters"]["assignments"]["assignments"]]  # type: ignore[index]
    assert values == ["42", ""]
    assert missing == ["airtable_base_id"]
