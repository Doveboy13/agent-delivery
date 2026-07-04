"""
Endpoint 前端渲染兼容层

封装 endpoint/fde-agent-streamlit/app.py 的「模板替换 + 整页组装 + components.html」三段式，
让 fde_agent 的契约驱动路由能直接渲染 endpoint 的全部前端组件。

设计原则（保留 endpoint 原貌，便于前端同学后续无缝接管）：
- {{key}} 字符串模板替换（mustache 风格，非 Jinja）
- 整页 = base.html 外壳 + styles.css + app.js + 拼接后的组件 body
- 单次 components.html 输出（streamlit 1.58 仍可用，弃用警告可接受）
- 所有 HTML helper（card/row/metric 等）从 endpoint 1:1 迁移，保持视觉一致

防御性编程（.cursorrules 第 5 节）：
- 所有文件读取包 try-except，缺失返回空占位
- 所有 session_state 访问走 .get(key, default)
"""

from __future__ import annotations

import html as html_lib
import json
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

# ============================================================
# 路径常量：以本文件位置为锚点（fde_agent/utils/ → fde_agent/static/）
# ============================================================

_BASE_DIR = Path(__file__).resolve().parent.parent  # fde_agent/
STATIC_DIR = _BASE_DIR / "static"
COMPONENTS_DIR = STATIC_DIR / "components"
LAYOUTS_DIR = STATIC_DIR / "layouts"
ASSETS_DIR = STATIC_DIR / "assets"


# ============================================================
# 基础 IO：读文本 / 读 JSON（防御性）
# ============================================================

def read_text(path: Path) -> str:
    """UTF-8 安全读取文本；缺失返回空字符串（禁止抛异常）"""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"[endpoint_renderer] WARN: 文件不存在 {path}")
        return ""
    except OSError as e:
        print(f"[endpoint_renderer] WARN: 读取失败 {path}: {e}")
        return ""


def load_json(name: str) -> dict[str, Any]:
    """从 data/mock/ 加载 JSON；缺失/损坏返回 {}"""
    target = _BASE_DIR / "data" / "mock" / name
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[endpoint_renderer] WARN: 加载 {target} 失败: {e}")
        return {}


# ============================================================
# HTML helper 函数（1:1 迁移自 endpoint app.py:26-57）
# ============================================================

def esc(value: Any) -> str:
    """HTML 转义"""
    return html_lib.escape(str(value), quote=True)


def tag(text: str, active: bool = False) -> str:
    """技能标签 pill"""
    cls = "pill active" if active else "pill"
    return f'<span class="{cls}">{esc(text)}</span>'


def nav_pill(label: str, active: bool) -> str:
    """顶部导航胶囊"""
    cls = "nav-pill active" if active else "nav-pill"
    return f'<span class="{cls}">{esc(label)}</span>'


def card(title: str, body: str, chips: list[str] | None = None) -> str:
    """信息卡片（标题 + 正文 + 可选标签）"""
    chip_html = (
        f'<div class="chips">{"".join(tag(item) for item in chips or [])}</div>'
        if chips else ""
    )
    return f'<div class="card"><h3>{esc(title)}</h3><p>{esc(body)}</p>{chip_html}</div>'


def metric(label: str, value: str, note: str = "") -> str:
    """指标块"""
    return (
        f'<div class="metric"><small>{esc(label)}</small>'
        f'<strong>{esc(value)}</strong><p>{esc(note)}</p></div>'
    )


def row(left: str, right: str = "", status: str = "ok") -> str:
    """状态行（带状态点）"""
    dot = f'<span class="status-dot {esc(status)}"></span>'
    return (
        f'<div class="file-row">{dot} <strong>{esc(left)}</strong>'
        f'<p>{esc(right)}</p></div>'
    )


def message(role: str, text: str) -> str:
    """聊天消息气泡"""
    cls = "message user" if role == "user" else "message ai"
    name = "你" if role == "user" else "FDE Agent"
    return f'<div class="{cls}"><small>{name}</small><p>{esc(text)}</p></div>'


# ============================================================
# 核心：模板替换 + 整页组装 + components.html 输出
# ============================================================

def render_template(component_name: str, values: dict[str, Any]) -> str:
    """
    读取 static/components/{component_name}，做 {{key}} → str(value) 替换。

    对应 endpoint app.py:60-64 的逻辑。component_name 形如 "step_1_mode_select.html"。
    文件缺失时返回可见的错误占位（红色提示框），禁止白屏。
    """
    path = COMPONENTS_DIR / component_name
    template = read_text(path)
    if not template:
        return (
            f'<div style="padding:20px;color:red;border:2px dashed red;">'
            f'组件未找到: {component_name}</div>'
        )

    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))
    return template


def render_full_page(parts: list[str], height: int = 1200, scrolling: bool = True) -> None:
    """
    组装 base.html + styles.css + app.js + body，单次 components.html 输出。

    对应 endpoint app.py:67-75 + 466 的逻辑。
    parts 是已渲染好的 HTML 片段列表（header / body / 可选 chat drawer）。

    关于 components.html 弃用：streamlit 1.58+ 仍可用，仅控制台 deprecation 警告，
    不影响功能。保留它是为了完整复用 endpoint 的整页设计（base.html + shared CSS/JS），
    迁移到 st.iframe 会破坏整页结构（iframe 之间不共享 CSS/JS）。
    """
    base = read_text(LAYOUTS_DIR / "base.html")
    styles = read_text(ASSETS_DIR / "styles.css")
    script = read_text(ASSETS_DIR / "app.js")

    page = (
        base.replace("{{styles}}", styles)
        .replace("{{script}}", script)
        .replace("{{body}}", "\n".join(parts))
    )

    components.html(page, height=height, scrolling=scrolling)


# ============================================================
# 自测：验证模板替换链路通畅（不需要 streamlit 上下文也能跑）
# ============================================================

if __name__ == "__main__":
    # 验证 1：所有组件文件能被读取
    print("=== 组件清单（来自 manifest.json）===")
    manifest_path = STATIC_DIR / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for name in manifest.get("components", []):
            exists = (COMPONENTS_DIR / name).exists()
            print(f"  {'OK' if exists else 'MISS':3s} {name}")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"manifest 读取失败: {e}")

    # 验证 2：模板替换
    print("\n=== render_template 测试 ===")
    rendered = render_template(
        "step_1_mode_select.html",
        {"industry_cards": card("测试行业", "测试描述"), "custom_industry": "测试自定义"},
    )
    has_placeholder = "{{" in rendered
    print(f"  渲染后长度: {len(rendered)} 字符")
    print(f"  残留占位符: {'是（异常）' if has_placeholder else '否（正常）'}")

    # 验证 3：4 份 mock 可加载
    print("\n=== mock 数据加载测试 ===")
    for name in ("mock_company_endpoint", "mock_knowledge_pack", "mock_skills", "mock_chat_history"):
        data = load_json(name + ".json")
        print(f"  {name}: {len(data)} 个顶层键")
