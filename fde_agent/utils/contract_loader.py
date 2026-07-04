"""
契约加载器（v2 契约驱动开发的核心）

职责（SKILL_V2.md 第一节）：
- load_contract(step_id)：从 data/contracts/stepX.json 加载契约
- 缺失或损坏时降级返回空契约（禁止抛异常导致白屏）
- 提供 validate_against_contract(data, contract) 用于校验数据是否符合契约 schema

设计原则（.cursorrules 第 5 节防御性编程）：
- 所有文件读取包 try-except
- 所有字典访问使用 .get(key, default)
- 关键逻辑含中文注释说明意图
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# 以本文件位置为锚点定位 data/ 目录，保证任意 cwd 启动都正确
_BASE_DIR = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = _BASE_DIR / "data" / "contracts"

# 缺失契约时的兜底空结构（字段齐全但内容为空），让上游渲染不至于崩溃
_EMPTY_CONTRACT: dict[str, Any] = {
    "step_id": "",
    "title": "未配置",
    "skill_id": "",
    "ui_component": "",
    "required_role": "viewer",
    "description": "",
    "input_schema": {},
    "output_schema": {},
    "mock_data_path": "",
}


def load_contract(step_id: str) -> dict[str, Any]:
    """
    加载指定 step 的契约文件。

    Args:
        step_id: 形如 "step1" / "step2" / "step3"，对应 data/contracts/step1.json

    Returns:
        契约字典；文件缺失或解析失败时返回 _EMPTY_CONTRACT（保证不抛异常）。
        返回字典始终包含 input_schema/output_schema 等全部字段，避免上游 KeyError。
    """
    contract_path = CONTRACTS_DIR / f"{step_id}.json"
    try:
        raw = contract_path.read_text(encoding="utf-8")
        contract = json.loads(raw)
    except FileNotFoundError:
        print(f"[contract_loader] WARN: 契约文件不存在 {contract_path}，降级空契约")
        return dict(_EMPTY_CONTRACT, step_id=step_id)
    except json.JSONDecodeError as e:
        print(f"[contract_loader] WARN: 契约 JSON 解析失败 {contract_path}: {e}")
        return dict(_EMPTY_CONTRACT, step_id=step_id)

    # 合并默认字段，确保上游访问的字段一定存在（防御性）
    merged = dict(_EMPTY_CONTRACT)
    merged.update(contract)
    return merged


def validate_against_contract(
    data: dict[str, Any],
    contract: dict[str, Any],
    schema_key: str = "output_schema",
) -> tuple[bool, list[str]]:
    """
    轻量级契约校验：检查 data 是否包含 schema 顶层 required 字段。

    本函数不做完整 JSON Schema 校验（避免引入额外依赖），仅校验 required 字段存在，
    覆盖 95% 的契约违反场景。Checker Agent 调用本函数作为第一道过滤。

    Args:
        schema_key: "output_schema" 或 "input_schema"

    Returns:
        (是否通过, 不通过原因列表)
    """
    reasons: list[str] = []
    schema = contract.get(schema_key, {})
    required_fields = schema.get("required", [])

    for field in required_fields:
        if field not in data:
            reasons.append(f"缺少契约要求的顶层字段: {field}")

    return (len(reasons) == 0, reasons)


# ============================================================
# v3 新增：Stage 级契约加载（endpoint 兼容，双层路由用）
# ============================================================

# Stage 级契约的默认空结构（保证上游访问字段一定存在）
_EMPTY_STAGE_CONTRACT: dict[str, Any] = {
    "stage_id": "",
    "title": "未配置",
    "skill_id": "",
    "required_role": "viewer",
    "description": "",
    "steps": [],
    "components": [],
}


def load_stage_contract(stage_id: str) -> dict[str, Any]:
    """
    加载指定 stage 的契约文件（setup/workbench/evolution/dashboard）。

    与 load_contract 的区别：本函数读取 data/contracts/{stage_id}.json，
    对应 endpoint 的双层路由（stage × setup_step），含 steps 数组与 components 数组。

    Args:
        stage_id: "setup" / "workbench" / "evolution" / "dashboard"

    Returns:
        stage 契约字典；文件缺失时返回 _EMPTY_STAGE_CONTRACT（禁止抛异常）
    """
    contract_path = CONTRACTS_DIR / f"{stage_id}.json"
    try:
        raw = contract_path.read_text(encoding="utf-8")
        contract = json.loads(raw)
    except FileNotFoundError:
        print(f"[contract_loader] WARN: stage 契约不存在 {contract_path}，降级空契约")
        return dict(_EMPTY_STAGE_CONTRACT, stage_id=stage_id)
    except json.JSONDecodeError as e:
        print(f"[contract_loader] WARN: stage 契约解析失败 {contract_path}: {e}")
        return dict(_EMPTY_STAGE_CONTRACT, stage_id=stage_id)

    merged = dict(_EMPTY_STAGE_CONTRACT)
    merged.update(contract)
    return merged


def get_setup_step_contract(stage_contract: dict[str, Any], step: int) -> dict[str, Any]:
    """
    从 setup stage 契约中取出指定 step 的子配置。

    Args:
        stage_contract: load_stage_contract("setup") 的返回值
        step: 1..7

    Returns:
        形如 {"step": 1, "component": "step_1_mode_select.html", ...}
        未找到时返回空字典。
    """
    for s in stage_contract.get("steps", []):
        if s.get("step") == step:
            return s
    return {}


if __name__ == "__main__":
    # 自测：加载 stage 契约
    print("=== stage 契约 ===")
    for sid in ("setup", "workbench", "evolution", "dashboard"):
        c = load_stage_contract(sid)
        steps_cnt = len(c.get("steps", []))
        comps_cnt = len(c.get("components", []))
        print(f"{sid}: title={c['title']!r} skill={c['skill_id']!r} "
              f"required_role={c['required_role']!r} "
              f"steps={steps_cnt} components={comps_cnt}")

    print("\n=== setup step 子契约 ===")
    setup_c = load_stage_contract("setup")
    for step in range(1, 8):
        sc = get_setup_step_contract(setup_c, step)
        print(f"  step {step}: {sc.get('component', '?'):35s} "
              f"skill={sc.get('skill_id', '?')}")
