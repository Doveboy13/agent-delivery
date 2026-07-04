from __future__ import annotations

import json

from utils import data_loader


def test_load_mock_data_adds_json_suffix():
    data = data_loader.load_mock_data("mock_analysis_result")

    assert isinstance(data, dict)
    assert data["summary"]
    assert "detailed_analysis" in data


def test_load_mock_data_returns_workspace_tasks_and_skills():
    data = data_loader.load_mock_data("mock_workspace.json")

    assert "tasks" in data
    assert "skills" in data
    assert isinstance(data["tasks"], list)
    assert isinstance(data["skills"], list)


def test_load_mock_data_wraps_list_json(temp_json_dir):
    (temp_json_dir / "items.json").write_text(
        json.dumps([{"id": 1}, {"id": 2}], ensure_ascii=False),
        encoding="utf-8",
    )

    data = data_loader.load_mock_data("items", base_dir=temp_json_dir)

    assert data == {"_items": [{"id": 1}, {"id": 2}]}


def test_load_mock_data_missing_file_returns_empty(temp_json_dir):
    assert data_loader.load_mock_data("missing", base_dir=temp_json_dir) == {}


def test_load_mock_data_bad_json_returns_empty(temp_json_dir):
    (temp_json_dir / "bad.json").write_text("{bad json", encoding="utf-8")

    assert data_loader.load_mock_data("bad", base_dir=temp_json_dir) == {}


def test_load_mock_by_contract_loads_mock_data_path():
    data = data_loader.load_mock_by_contract(
        {"mock_data_path": "data/mock/mock_analysis_result.json"}
    )

    assert data["summary"]
    assert "detailed_analysis" in data


def test_load_mock_by_contract_empty_path_returns_empty():
    assert data_loader.load_mock_by_contract({}) == {}
