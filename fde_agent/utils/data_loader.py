"""
Mock 数据加载器

职责：从 data/ 目录安全加载 JSON 数据（访谈/方案/工作台/分析结果等）。
对应 v1 阶段二指令中的 load_mock_data(file_name)。

设计原则（.cursorrules 第 5 节防御性编程）：
- 所有读取包 try-except
- 文件缺失或损坏时返回空字典 {}，禁止抛异常
- 路径以本文件位置为锚点，保证任意 cwd 启动都正确
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = _BASE_DIR / "data"
MOCK_DIR = DATA_DIR / "mock"


def load_mock_data(file_name: str, *, base_dir: Path | None = None) -> dict[str, Any]:
    """
    从 data/mock/ 加载指定 JSON 文件。

    Args:
        file_name: 文件名，如 "mock_company_data.json" 或 "mock_company_data"
        base_dir: 可选根目录（便于单测注入临时目录）；默认指向 fde_agent/data/mock

    Returns:
        解析后的字典；文件缺失或 JSON 损坏时返回 {} （禁止抛异常）
    """
    # 容错：用户传文件名时是否带 .json 后缀都支持
    if not file_name.endswith(".json"):
        file_name = file_name + ".json"

    root = base_dir if base_dir is not None else MOCK_DIR
    target = root / file_name

    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
        if isinstance(data, list):
            return {"_items": data}  # 列表型 JSON 包一层，方便上游统一访问
    except FileNotFoundError:
        print(f"[data_loader] WARN: mock 文件不存在 {target}")
    except json.JSONDecodeError as e:
        print(f"[data_loader] WARN: mock JSON 解析失败 {target}: {e}")

    return {}


def load_mock_by_contract(contract: dict[str, Any]) -> dict[str, Any]:
    """
    根据契约的 mock_data_path 字段加载对应 mock 数据。

    契约优先：业务代码只需传 contract，本函数负责解析路径并加载。
    路径是相对 fde_agent/ 的（如 "data/mock/mock_company_data.json"）。
    """
    mock_path = contract.get("mock_data_path", "")
    if not mock_path:
        return {}

    # 路径相对 fde_agent/ 解析
    target = _BASE_DIR / mock_path
    file_name = target.name
    parent = target.parent

    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[data_loader] WARN: 契约 mock 加载失败 {target}: {e}")

    # 回退到按文件名从 MOCK_DIR 加载
    return load_mock_data(file_name, base_dir=parent)


if __name__ == "__main__":
    # 自测：加载 4 个 mock 文件
    for name in (
        "mock_company_data",
        "mock_solution",
        "mock_workspace",
        "mock_analysis_result",
    ):
        data = load_mock_data(name)
        print(f"{name}.json: {len(data)} 个顶层键 → {list(data.keys())}")
