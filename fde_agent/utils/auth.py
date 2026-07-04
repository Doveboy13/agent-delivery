"""
权限管理模块（RBAC-Lite）

实现 BACKEND_DEV_PLAN_V2.md 第二节「权限管理」+ SKILL_V2.md 第二节「权限管理集成」：
- check_permission(role, skill_id)：每个 render_stepX 入口必须调用
- get_current_role()：从 st.session_state.current_role 读取（角色变量化，禁止硬编码）
- load_roles()：启动时把 data/roles.json 载入 session_state
- render_role_switcher()：顶部角色切换器

设计原则：
- 所有外部读取包 try-except，失败降级为 viewer（最小权限原则）
- 所有字典访问走 .get() 兜底
- "admin" 角色拥有 ["*"] 通配，直接放行
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# 延迟导入 streamlit：本模块可能在非 streamlit 上下文（如单元测试）被调用
import streamlit as st

_BASE_DIR = Path(__file__).resolve().parent.parent
ROLES_PATH = _BASE_DIR / "data" / "roles.json"

# 默认角色（无任何配置时的最小权限兜底）
DEFAULT_ROLE = "viewer"


def load_roles() -> dict[str, Any]:
    """
    从 data/roles.json 读取角色权限映射。

    文件缺失或损坏时返回最小默认配置，保证系统可用（禁止抛异常）。
    本函数应被 app.py 启动时调用一次，结果缓存到 st.session_state.roles。
    """
    try:
        raw = ROLES_PATH.read_text(encoding="utf-8")
        roles = json.loads(raw)
        if isinstance(roles, dict) and roles:
            return roles
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[auth] WARN: roles.json 读取失败，使用默认配置: {e}")

    # 兜底：至少给一个 viewer 角色，避免系统完全不可用
    return {
        DEFAULT_ROLE: {
            "label": "运营",
            "skills": ["interview", "workspace"],
            "description": "默认最小权限角色",
        }
    }


def get_current_role() -> str:
    """
    获取当前会话角色（角色变量化，SKILL_V2.md 二.2）。

    角色存储在 st.session_state.current_role，未设置时默认 viewer。
    禁止在业务代码中硬编码角色名（如 if role == "manager"）。
    """
    return st.session_state.get("current_role", DEFAULT_ROLE)


def check_permission(role: str, skill_id: str) -> bool:
    """
    校验角色是否拥有访问指定 skill 的权限（SKILL_V2.md 二.1 强制权限检查）。

    逻辑：
    1. 角色未配置 → 拒绝（最小权限）
    2. skills 含 "*" → 管理员通配，放行
    3. skills 显式包含 skill_id → 放行
    4. 其他 → 拒绝

    Args:
        role: 角色标识（admin/manager/viewer）
        skill_id: 契约中定义的 skill_id（如 interview/solution_generation）

    Returns:
        bool: 是否有权限
    """
    if not role or not skill_id:
        return False

    # 从 session_state 拿 roles（已由 load_roles_into_state 预载）
    roles = st.session_state.get("roles", {})
    role_cfg = roles.get(role, {})
    allowed_skills = role_cfg.get("skills", [])

    # 通配符：管理员
    if "*" in allowed_skills:
        return True

    return skill_id in allowed_skills


def render_role_switcher() -> None:
    """
    在 Streamlit 顶部渲染角色切换器。

    切换时写入 st.session_state.current_role，触发页面重跑，
    进而让各 render_stepX 入口的 check_permission 重新判定。
    """
    roles = st.session_state.get("roles", {})
    if not roles:
        st.session_state.roles = load_roles()
        roles = st.session_state.roles

    # 角色 label → role_id 的映射，便于下拉显示
    label_to_id = {cfg.get("label", rid): rid for rid, cfg in roles.items()}
    current = get_current_role()
    current_label = roles.get(current, {}).get("label", current)

    st.sidebar.markdown("### 权限角色")
    selected_label = st.sidebar.selectbox(
        "当前角色",
        options=list(label_to_id.keys()),
        index=list(label_to_id.keys()).index(current_label)
        if current_label in label_to_id
        else 0,
        key="_role_switcher",
    )
    new_role = label_to_id.get(selected_label, DEFAULT_ROLE)
    if new_role != st.session_state.get("current_role"):
        st.session_state.current_role = new_role
        # 角色切换不需 rerun：selectbox 本身会触发脚本重跑


def init_auth_state() -> None:
    """
    在 app.py 启动时调用一次，初始化权限相关 session_state。

    幂等：已初始化则跳过。
    """
    if "roles" not in st.session_state:
        st.session_state.roles = load_roles()
    if "current_role" not in st.session_state:
        st.session_state.current_role = DEFAULT_ROLE


if __name__ == "__main__":
    # 非 streamlit 上下文自测：直接验证 load_roles + check_permission 逻辑
    print("=== load_roles 自测 ===")
    roles = load_roles()
    for rid, cfg in roles.items():
        print(f"  {rid}: {cfg.get('label')} skills={cfg.get('skills')}")

    print("\n=== check_permission 自测（直接对 dict 校验）===")
    def _check(role: str, skill: str, roles_dict: dict) -> bool:
        cfg = roles_dict.get(role, {})
        skills = cfg.get("skills", [])
        return "*" in skills or skill in skills

    for role in ("admin", "manager", "viewer"):
        for skill in ("interview", "solution_generation", "voc_analysis"):
            ok = _check(role, skill, roles)
            print(f"  {role:8s} x {skill:22s} = {'允许' if ok else '拒绝'}")
