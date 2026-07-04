"""
视图层：HTML 模板渲染引擎（迁移自 endpoint/fde-agent-streamlit/app.py）

职责（SKILL_V2.md 第一节契约驱动）：
- 把 frontend/components/*.html 中的 {{placeholder}} 替换为业务数据
- 用 frontend/layouts/base.html 外壳包裹整页，注入 styles.css / app.js
- 提供构造 HTML 片段的辅助函数（card / row / metric / tag / nav_pill / message）

与 v1 阶段一 render_component 的区别：
- v1 的 render_component 直接 st.iframe(文件路径)
- 本模块的 render_template 返回 HTML 字符串，由调用方用 components.html 一次性嵌入整页
"""

from __future__ import annotations

import html as html_lib
from pathlib import Path
from typing import Any

# 以本文件位置为锚点定位 frontend/ 目录（不依赖 cwd，从任意目录启动都正确）
_BASE_DIR = Path(__file__).resolve().parent.parent  # fde_agent/
FRONTEND = _BASE_DIR / "frontend"
COMPONENTS = FRONTEND / "components"
LAYOUTS = FRONTEND / "layouts"
ASSETS = FRONTEND / "assets"


# ============================================================
# 文件读取（防御性）
# ============================================================

def read_text(path: Path) -> str:
    """UTF-8 安全读取文本文件"""
    return path.read_text(encoding="utf-8")


# ============================================================
# HTML 片段构造器（与 endpoint 保持完全一致的语义）
# ============================================================

def esc(value: Any) -> str:
    """HTML 转义，避免业务数据破坏页面结构"""
    return html_lib.escape(str(value), quote=True)


def tag(text: str, active: bool = False) -> str:
    """构造一个标签 pill"""
    cls = "pill active" if active else "pill"
    return f'<span class="{cls}">{esc(text)}</span>'


def nav_pill(label: str, active: bool) -> str:
    """构造顶部导航 pill"""
    cls = "nav-pill active" if active else "nav-pill"
    return f'<span class="{cls}">{esc(label)}</span>'


def card(title: str, body: str, chips: list[str] | None = None) -> str:
    """构造一张卡片"""
    chip_html = (
        f'<div class="chips">{"".join(tag(item) for item in chips or [])}</div>'
        if chips else ""
    )
    return f'<div class="card"><h3>{esc(title)}</h3><p>{esc(body)}</p>{chip_html}</div>'


def metric(label: str, value: str, note: str = "") -> str:
    """构造一个指标块"""
    return (
        f'<div class="metric"><small>{esc(label)}</small>'
        f'<strong>{esc(value)}</strong><p>{esc(note)}</p></div>'
    )


def row(left: str, right: str = "", status: str = "ok") -> str:
    """构造一行带状态点的记录"""
    dot = f'<span class="status-dot {esc(status)}"></span>'
    return f'<div class="file-row">{dot} <strong>{esc(left)}</strong><p>{esc(right)}</p></div>'


def message(role: str, text: str) -> str:
    """构造一条聊天消息"""
    cls = "message user" if role == "user" else "message ai"
    name = "你" if role == "user" else "FDE Agent"
    return f'<div class="{cls}"><small>{name}</small><p>{esc(text)}</p></div>'


# ============================================================
# 模板渲染引擎
# ============================================================

def render_template(name: str, values: dict[str, Any]) -> str:
    """
    替换组件模板中的 {{placeholder}}。

    Args:
        name: frontend/components/ 下的文件名，如 "step_1_mode_select.html"
        values: 占位符键值，键不含花括号（如 "industry_cards" 自动匹配 {{industry_cards}}）

    Returns:
        替换后的 HTML 字符串。文件不存在时返回可见的红色错误占位。
    """
    template_path = COMPONENTS / name
    try:
        template = read_text(template_path)
    except FileNotFoundError:
        return (
            f'<div style="padding:20px;color:red;border:2px dashed red;">'
            f'组件模板未找到: {esc(name)} (路径: {template_path})'
            f'</div>'
        )

    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))
    return template


def render_page(parts: list[str]) -> str:
    """
    用 base.html 外壳包裹 body 片段，注入 styles.css 与 app.js。

    所有 parts 会被换行拼接成最终的 body。这是 endpoint 单次嵌入模式的核心：
    调用方 components.html(render_page(parts)) 把整页一次性交给浏览器。
    """
    base_path = LAYOUTS / "base.html"
    styles_path = ASSETS / "styles.css"
    script_path = ASSETS / "app.js"

    try:
        base = read_text(base_path)
    except FileNotFoundError:
        # base 缺失也兜底：直接拼接 body，至少内容可见
        return "\n".join(parts)

    try:
        styles = read_text(styles_path)
    except FileNotFoundError:
        styles = ""

    try:
        script = read_text(script_path)
    except FileNotFoundError:
        script = ""

    return (
        base.replace("{{styles}}", styles)
        .replace("{{script}}", script)
        .replace("{{body}}", "\n".join(parts))
    )
