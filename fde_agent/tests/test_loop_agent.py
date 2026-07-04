from __future__ import annotations

import json

from utils import loop_agent


def _voc_output(summary: str = "用户整体满意，但包装和说明书仍需改进。") -> dict:
    return {
        "summary": summary,
        "detailed_analysis": {
            "user_pain_points": ["包装易损"],
            "product_suggestions": ["升级包装"],
            "feature_requests": ["增加防水"],
            "sentiment": {"positive": 70, "negative": 30},
        },
    }


def test_extract_rules_detects_shorter_summary_more_suggestions_and_sentiment_shift():
    original = _voc_output("用户整体满意，但包装、说明书、配件标识、物流防护和售后说明仍存在较多改进空间。")
    edited = _voc_output("包装需改进。")
    edited["detailed_analysis"]["product_suggestions"] = ["升级包装", "补充多语言说明"]
    edited["detailed_analysis"]["sentiment"] = {"positive": 45, "negative": 55}

    rules = loop_agent.extract_rules(
        {
            "ai_initial_output": original,
            "user_final_output": edited,
        }
    )

    assert "summary 应更简洁，避免冗长" in rules
    assert "product_suggestions 可补充更多维度" in rules
    assert "sentiment 比例用户偏好需重新校准" in rules


def test_append_feedback_creates_and_appends_one_record(isolated_feedback_log):
    entry = loop_agent.append_feedback(
        "voc_analysis",
        {"review": "good"},
        _voc_output(),
        _voc_output("更简短总结"),
        log_path=isolated_feedback_log,
    )

    records = json.loads(isolated_feedback_log.read_text(encoding="utf-8"))
    assert len(records) == 1
    assert records[0]["id"] == entry["id"]
    assert records[0]["skill_id"] == "voc_analysis"


def test_submit_feedback_returns_required_entry_fields(monkeypatch, isolated_feedback_log, tmp_path):
    monkeypatch.setattr(loop_agent, "FEEDBACK_LOG_PATH", isolated_feedback_log)
    monkeypatch.setattr(loop_agent, "SKILLS_DIR", tmp_path / "skills")

    original = _voc_output("用户整体满意，但包装、说明书、配件标识和物流防护仍需改进。")
    edited = _voc_output("包装需改进。")

    entry = loop_agent.submit_feedback(
        "task_voc_001",
        original,
        edited,
        skill_id="voc_analysis",
        original_input={"company_id": "demo"},
    )

    assert entry["task_id"] == "task_voc_001"
    assert "learned_rules" in entry
    assert entry["original_input"] == {"company_id": "demo"}
    assert entry["ai_initial_output"] == original
    assert entry["user_final_output"] == edited

    persisted = json.loads(isolated_feedback_log.read_text(encoding="utf-8"))
    assert len(persisted) == 1


def test_run_loop_retries_until_checker_passes():
    calls = []

    def fake_llm(_system_prompt: str, payload: dict) -> dict:
        calls.append(payload)
        if len(calls) == 1:
            bad = _voc_output("这是一条首轮输出")
            bad["detailed_analysis"]["sentiment"] = {"positive": 90, "negative": 20}
            return bad
        return _voc_output("二轮合格输出")

    result = loop_agent.run_loop(
        "voc_analysis",
        {"reviews": ["包装一般"]},
        llm_factory=fake_llm,
        max_iterations=3,
    )

    assert result["status"] == "ok"
    assert result["iterations"] == 2
    assert result["used_mock"] is False
    assert len(calls) == 2
    assert "_checker_feedback" in calls[1]
