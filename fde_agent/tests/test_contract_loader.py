from __future__ import annotations

import json

from utils import contract_loader


def test_load_contract_loads_existing_step1():
    contract = contract_loader.load_contract("step1")

    assert contract["step_id"] == "step1"
    assert contract["title"]
    assert "output_schema" in contract
    assert contract["output_schema"]["required"] == ["company_profile"]


def test_load_contract_missing_returns_fallback():
    contract = contract_loader.load_contract("not_exists")

    assert contract["step_id"] == "not_exists"
    assert contract["title"] == "未配置"
    assert contract["input_schema"] == {}
    assert contract["output_schema"] == {}


def test_load_contract_bad_json_returns_fallback(monkeypatch, temp_json_dir):
    (temp_json_dir / "broken.json").write_text("{bad json", encoding="utf-8")
    monkeypatch.setattr(contract_loader, "CONTRACTS_DIR", temp_json_dir)

    contract = contract_loader.load_contract("broken")

    assert contract["step_id"] == "broken"
    assert contract["title"] == "未配置"


def test_validate_against_contract_required_fields_success_and_failure():
    contract = {
        "output_schema": {
            "required": ["summary", "detailed_analysis"],
        }
    }

    ok, reasons = contract_loader.validate_against_contract(
        {"summary": "ok", "detailed_analysis": {}},
        contract,
    )
    assert ok is True
    assert reasons == []

    ok, reasons = contract_loader.validate_against_contract({"summary": "ok"}, contract)
    assert ok is False
    assert reasons == ["缺少契约要求的顶层字段: detailed_analysis"]


def test_load_stage_contract_setup_has_seven_steps():
    contract = contract_loader.load_stage_contract("setup")

    assert contract["stage_id"] == "setup"
    assert len(contract["steps"]) == 7


def test_load_stage_contract_bad_json_returns_fallback(monkeypatch, temp_json_dir):
    (temp_json_dir / "setup.json").write_text("{bad json", encoding="utf-8")
    monkeypatch.setattr(contract_loader, "CONTRACTS_DIR", temp_json_dir)

    contract = contract_loader.load_stage_contract("setup")

    assert contract["stage_id"] == "setup"
    assert contract["steps"] == []


def test_get_setup_step_contract_returns_step_or_empty():
    stage_contract = {
        "steps": [
            {"step": 1, "component": "step_1_mode_select.html"},
            {"step": 2, "component": "step_2_company_info.html"},
        ]
    }

    assert contract_loader.get_setup_step_contract(stage_contract, 1)["component"] == "step_1_mode_select.html"
    assert contract_loader.get_setup_step_contract(stage_contract, 99) == {}
