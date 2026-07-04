"""
FDE Agent 应用入口（完全还原 endpoint 原始前端）

目标：不再用 Streamlit sidebar/控制台/静态组件拼接破坏前端体验。
本入口只做一件事：全屏渲染 endpoint 提供的 legacy/source-v7-6.html，
完整保留其中的 HTML/CSS/JS、data-action、data-route 和前端状态机交互。

说明：
- v2 的 contract/auth/loop/llm 内核文件保留，但暂不注入 UI，避免干扰原始前端。
- 后续如需真实后端交互，应单独实现 JS ↔ Python/HTTP bridge。

页面规格还原机制（page_sizing.py）：
- 旧实现 components.html(height=9600) 会把 100vh 撑到 9600px，使 fixed 定位的
  chat-drawer/chat-fab 被推到 iframe 底部，必须滚到底才看到全局对话。
- 现方案：注入 resize 脚本动态测量内容高度，postMessage 给父页面，父页面把
  iframe.height 改为真实值。后期前端改动 DOM 也自动跟随，零硬编码高度。
"""

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from utils.page_sizing import apply_page_size_js, inject_resize_script


APP_DIR = Path(__file__).resolve().parent
LEGACY_HTML = APP_DIR / "static" / "legacy" / "source-v7-6.html"


def load_legacy_html() -> str:
    """
    读取 endpoint 原始单文件前端源码。

    Returns:
        完整 HTML 字符串；若文件缺失，返回可见错误提示，避免页面白屏。
    """
    try:
        return LEGACY_HTML.read_text(encoding="utf-8")
    except FileNotFoundError:
        return f"""
        <!doctype html>
        <html lang="zh-CN">
        <body style="margin:0;background:#070b10;color:#fff;font-family:sans-serif;padding:32px;">
          <h1>前端源码缺失</h1>
          <p>未找到：{LEGACY_HTML}</p>
          <p>请确认 endpoint/fde-agent-streamlit/legacy/source-v7-6.html 已复制到 static/legacy/。</p>
        </body>
        </html>
        """


def hide_streamlit_shell() -> None:
    """
    隐藏 Streamlit 自带 UI 壳子，让页面只显示 endpoint 原始前端。

    作为"还原壳层"长期保留：清空 Streamlit 默认的 header/footer/sidebar/留白，
    确保 iframe 紧贴视口左上角，与独立打开 HTML 的体验一致。
    """
    st.markdown(
        """
        <style>
        /* 隐藏 Streamlit 自带 chrome */
        #MainMenu, header, footer { visibility: hidden !important; display: none !important; }
        [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
        [data-testid="stAppViewContainer"] { background: #070b10 !important; }

        /* 清空 html/body 默认外边距 */
        html, body { margin: 0 !important; padding: 0 !important; }

        /* 主块容器清留白，让 iframe 占满 */
        [data-testid="stMainBlockContainer"], .block-container {
            padding: 0 !important;
            margin: 0 !important;
            max-width: 100% !important;
            padding-top: 0 !important;
            padding-bottom: 0 !important;
            gap: 0 !important;
        }

        /* components.html 渲染出的 element-container 清上下留白 */
        [data-testid="stMainBlockContainer"] section[data-testid="element-container"] {
            padding: 0 !important;
            margin: 0 !important;
        }

        /* iframe 紧贴视口，无外边距 */
        iframe {
            display: block !important;
            width: 100vw !important;
            border: 0 !important;
            margin: 0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """
    全屏渲染 endpoint legacy 前端。

    流程顺序很关键（page_sizing 父页面监听器必须先注入，业务 iframe 后注入）：
    1. set_page_config：wide + collapsed sidebar，给 iframe 最大宽度。
    2. hide_streamlit_shell：清掉 Streamlit 自带 chrome 与留白。
    3. apply_page_size_js：注入父页面 message 监听器（在 iframe 之前，避免漏首批消息）。
    4. components.html(注入 resize 脚本的 legacy HTML, height=100, scrolling=False)：
       height=100 仅占位，父监听器收到首批 postMessage 后会把 iframe.height 改成真实值。
    """
    st.set_page_config(
        page_title="FDE Agent",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    hide_streamlit_shell()
    apply_page_size_js()

    html = inject_resize_script(load_legacy_html())
    components.html(html, height=100, scrolling=False)


if __name__ == "__main__":
    main()
