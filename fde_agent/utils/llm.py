"""
LLM 调用统一入口

对外暴露 call_llm_api(prompt_key, params) -> dict，
内部委托给 loop_agent.run_loop（避免与 Loop-Agent 重复实现 Maker-Checker 逻辑）。

设计意图（v2 契约式 + Loop 整合）：
- 业务代码只需调用本函数，无需感知 Maker-Checker 细节
- 自动套用契约（若提供），走 run_loop 的契约校验路径
- LLM 不可用时自动降级到 SKILL.md 的 mock_output
"""

from __future__ import annotations

from typing import Any

from utils.loop_agent import run_loop, SkillLoader, _call_llm  # noqa: F401
from utils.prompts import get_prompt


def call_llm_api(
    skill_id: str,
    params: dict[str, Any],
    *,
    contract: dict[str, Any] | None = None,
    use_mock_only: bool = False,
) -> dict[str, Any]:
    """
    调用 LLM 生成结构化结果（统一入口）。

    Args:
        skill_id: 关联的 Skill，用于加载 SKILL.md 与 prompt
        params: 业务参数（如 comments / company_id）
        contract: 契约字典，传入后 Checker 会按 output_schema 校验
        use_mock_only: True 时跳过 LLM 直接返回 mock（调试/演示用）

    Returns:
        run_loop 的标准结果结构：{output, status, iterations, used_mock}
        其中 output 是最终可用数据，status 为 "ok" 或 "mock"。

    保证：本函数永不抛异常（run_loop 内部已做完整降级）。
    """
    if use_mock_only:
        # 直接走 mock 路径：注入一个永远返回 None 的 LLM 工厂，触发 run_loop 降级
        return run_loop(
            skill_id,
            params,
            llm_factory=lambda _p, _u: None,
            contract=contract,
        )

    # 正常路径：run_loop 内部会延迟导入 openai，无 KEY 时自动降级
    return run_loop(skill_id, params, contract=contract)


def get_mock_output(skill_id: str) -> dict[str, Any]:
    """
    直接读取某 skill 在 SKILL.md 中配置的 mock_output（不走 LLM）。

    用于前端"先加载 mock 兜底，再尝试 LLM 覆盖"的范式（v1 阶段二指令）。
    """
    skill = SkillLoader(skill_id)
    return skill.mock_output or {}
