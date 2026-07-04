"""
动态页面规格模块（一比一还原前端的核心机制）

目标：
    让 Streamlit `components.html` 渲染的 iframe 高度始终等于 legacy HTML 真实内容高度，
    而不是写死一个固定值（旧实现 height=9600 会导致 fixed 定位的 chat-drawer/chat-fab
    被推到 iframe 底部，用户必须滚动到底才能看到全局对话）。

设计要点（auto_resize + inline_patch，已与用户确认）：
    - 不修改 static/legacy/source-v7-6.html，保留与 endpoint 的一比一对照关系。
    - 在 app.py 读取 legacy HTML 后，于 </body> 前字符串拼接注入一段 resize 脚本（幂等）。
    - 脚本在 iframe 内部测量 document.scrollHeight，通过 postMessage 上报给父页面。
    - 父页面（Streamlit 文档）监听 message，把 iframe.height 改写为上报值。
    - 触发时机覆盖：DOMContentLoaded / load / resize / MutationObserver / 路由切换，
      后期前端改 DOM 也能自动跟随，零硬编码高度。

实现细节：
    JS 模板里大量含 {} 花括号，若用 f-string 会与 Python 占位符冲突。
    因此本模块统一用 str.replace("__MSG_TYPE__", ...) 做单点替换，模板主体保持原样，
    便于阅读和后续维护，也避免转义出错。

防御性编程（.cursorrules 第五节）：
    - 所有字符串拼接均做边界处理，找不到 </body> 时追加到末尾。
    - 幂等标识避免重复注入。
"""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components


# 幂等标识：判断 resize 脚本是否已注入，避免重复插入
_INJECT_MARK = "<!-- fde-resize-injected -->"

# postMessage 类型标识，父子页面据此过滤消息
_MSG_TYPE = "fde-resize"


# ============================================================
# iframe 端：测量内容高度并 postMessage 上报
# ============================================================

# JS 模板（用 __MSG_TYPE__ 占位，避免与 f-string 冲突）
# 设计：iframe 既 postMessage 上报（兼容父页面监听），也直接通过 frameElement
# 改自身高度（最稳健，allow-same-origin 沙箱下可用，不依赖父页面配合）。
_RESIZE_SCRIPT_TPL = """
__INJECT_MARK__
<script>
(function () {
  var MSG_TYPE = "__MSG_TYPE__";
  var lastHeight = 0;

  function report() {
    var docEl = document.documentElement;
    var body = document.body;
    var h = Math.max(
      docEl ? docEl.scrollHeight : 0,
      body ? body.scrollHeight : 0
    );
    // 至少给一个最小可见高度，避免极端情况下塌成 0
    if (!h) h = Math.max(window.innerHeight || 0, 600);
    if (h !== lastHeight) {
      lastHeight = h;
      // 1) 通知父页面（兼容父监听器；若无监听器也无害）
      try { window.parent.postMessage({ type: MSG_TYPE, height: h }, "*"); } catch (e) {}
      // 2) 直接改自身在父文档中的 iframe 节点高度（allow-same-origin 下可用，
      //    不依赖父页面配合，最稳健的自适应方案）
      try {
        var fe = window.frameElement;
        if (fe) {
          fe.style.height = h + "px";
          fe.height = String(h);
          fe.scrolling = "no";
        }
      } catch (e) {}
    }
  }

  var debounced = null;
  function schedule() {
    if (debounced) clearTimeout(debounced);
    debounced = setTimeout(report, 80);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", schedule);
  } else {
    schedule();
  }
  window.addEventListener("load", schedule);
  window.addEventListener("resize", schedule);

  // 监听 body 子树变化，覆盖 legacy 路由切换 / 异步渲染 / 抽屉展开
  if (window.MutationObserver && document.body) {
    new MutationObserver(schedule).observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      characterData: false
    });
  }

  // 兜底：500ms / 1500ms 后强制再上报一次，覆盖字体/图片延迟加载
  setTimeout(report, 500);
  setTimeout(report, 1500);
  // 持续兜底：每 1s 检查一次（最多 10 次），应对 streamlit 重渲染
  var n = 0;
  var timer = setInterval(function () {
    schedule();
    if (++n >= 10) clearInterval(timer);
  }, 1000);
})();
</script>
""".strip()


def build_resize_script() -> str:
    """
    生成注入到 legacy HTML 内部的 resize 上报脚本（iframe 端）。

    Returns:
        含 <script> 标签的字符串。脚本逻辑：
        1. report() 读取 documentElement/body scrollHeight 取大值，postMessage 给父页面；
        2. 在 DOMContentLoaded / load / resize 时触发；
        3. 用 MutationObserver 监听 body 子树变化（覆盖 legacy 路由切换），80ms 防抖；
        4. 500ms / 1500ms 兜底再上报，避免字体/图片延迟导致首次高度偏小。
    """
    return (
        _RESIZE_SCRIPT_TPL
        .replace("__INJECT_MARK__", _INJECT_MARK)
        .replace("__MSG_TYPE__", _MSG_TYPE)
    )


# ============================================================
# 父页面（Streamlit 文档）端：监听并应用 iframe 高度
# ============================================================

_PARENT_LISTENER_TPL = """
<script>
(function () {
  var MSG_TYPE = "__MSG_TYPE__";

  // 关键：streamlit components.html 把这段脚本塞进了一个独立的 0 高度 iframe。
  // 业务 iframe 用 window.parent.postMessage 发消息，目标是它的 parent（即顶层
  // streamlit 文档）。本脚本要监听的是顶层文档的 message，而不是自身 iframe 的。
  // 因此用 top 引用顶层文档，并在顶层文档注册监听器和操作 iframe。
  var TOP = (function () {
    try { return window.top; } catch (e) { return window.parent; }
  })();

  // 防止重复注册（streamlit 重渲染会再次注入本脚本）
  if (TOP.__fdeResizeBound) { return; }
  TOP.__fdeResizeBound = true;

  function pickIframe() {
    var doc = TOP.document;
    var iframes = Array.prototype.slice.call(doc.querySelectorAll("iframe"));
    if (iframes.length === 0) return null;

    // streamlit components.html 渲染的 iframe：title="st.iframe"，src 为空，
    // 内容通过 srcdoc 注入。本监听器自身也套在一个 height=0 的 iframe 里，
    // 其 srcdoc 很短。业务 iframe 的 srcdoc 通常 > 50KB。
    // 按 srcdoc 长度降序取最大者，排除监听器自身。
    var ranked = iframes.map(function (f) {
      var srcdocLen = 0;
      try { srcdocLen = (f.srcdoc || "").length; } catch (e) {}
      var h = 0;
      try { h = parseInt(f.style.height, 10) || parseInt(f.height, 10) || 0; } catch (e) {}
      return { f: f, srcdocLen: srcdocLen, h: h };
    });
    ranked.sort(function (a, b) { return b.srcdocLen - a.srcdocLen; });
    if (ranked.length > 0 && ranked[0].srcdocLen > 1000) return ranked[0].f;

    ranked.sort(function (a, b) { return b.h - a.h; });
    return ranked[0].f;
  }

  function applyHeight(h) {
    var f = pickIframe();
    if (!f) return;
    h = Math.max(120, Math.floor(h || 0));
    if (f.height !== String(h)) f.height = h;
    f.style.height = h + "px";
    f.scrolling = "no";
  }

  TOP.addEventListener("message", function (ev) {
    var data = ev.data || {};
    if (data && data.type === MSG_TYPE && typeof data.height === "number") {
      applyHeight(data.height);
    }
  });

  // 兜底：300ms 后强制关闭业务 iframe 自身滚动条
  setTimeout(function () {
    var f = pickIframe();
    if (f) f.scrolling = "no";
  }, 300);
})();
</script>
""".strip()


def _build_parent_listener_script() -> str:
    """生成注入到 Streamlit 父页面的 iframe 高度监听脚本。"""
    return _PARENT_LISTENER_TPL.replace("__MSG_TYPE__", _MSG_TYPE)


# ============================================================
# 注入 & 应用
# ============================================================

def inject_resize_script(html: str) -> str:
    """
    在 legacy HTML 的 </body> 前插入 resize 脚本；幂等。

    Args:
        html: 原始 legacy HTML 字符串（来自 load_legacy_html）。

    Returns:
        注入后的 HTML 字符串。若已含幂等标识，原样返回。
        若找不到 </body>（大小写不敏感），追加到末尾，保证脚本始终能执行。
    """
    if _INJECT_MARK in html:
        return html

    script = build_resize_script()

    # 大小写不敏感查找最后一个 </body>
    lower = html.lower()
    idx = lower.rfind("</body>")
    if idx == -1:
        # 极端兜底：无 </body>，追加到末尾
        return html + "\n" + script

    return html[:idx] + script + "\n" + html[idx:]


def apply_page_size_js() -> None:
    """
    在 Streamlit 父页面注入 iframe 高度监听脚本。

    必须在 components.html 渲染业务 iframe **之前** 调用，否则首批 postMessage 会丢失。
    该脚本本身用 components.html 注入，height=0 并包裹在 0 高度容器里，不占文档流位置。
    """
    script = _build_parent_listener_script()
    components.html(
        f'<div style="height:0;overflow:hidden;">{script}</div>',
        height=0,
        scrolling=False,
    )


# ============================================================
# 自测：不依赖 Streamlit 也能跑（验证注入逻辑与幂等）
# ============================================================

if __name__ == "__main__":
    print("=== inject_resize_script 自测 ===")

    sample = "<!doctype html><html><body><h1>hi</h1></body></html>"

    injected = inject_resize_script(sample)
    assert _INJECT_MARK in injected, "FAIL: 未找到幂等标识"
    assert "postMessage" in injected, "FAIL: 未找到 postMessage"
    assert "MutationObserver" in injected, "FAIL: 未找到 MutationObserver"
    assert "</body>" in injected, "FAIL: </body> 被破坏"
    assert _MSG_TYPE in injected, "FAIL: 消息类型未替换"
    print(f"  PASS: 注入后长度 {len(injected)} 字符（原始 {len(sample)}）")

    twice = inject_resize_script(injected)
    assert twice == injected, "FAIL: 二次注入非幂等（重复插入）"
    print(f"  PASS: 二次注入幂等（长度 {len(twice)} == {len(injected)}）")

    no_body = "<html><body><p>x"
    injected2 = inject_resize_script(no_body)
    assert _INJECT_MARK in injected2, "FAIL: 无 </body> 时未注入"
    assert injected2.endswith("</script>"), "FAIL: 无 </body> 时脚本应追加到末尾"
    print(f"  PASS: 无 </body> 时追加到末尾（长度 {len(injected2)}）")

    # 大小写不敏感
    upper_body = "<HTML><BODY><p>x</BODY></HTML>"
    injected3 = inject_resize_script(upper_body)
    assert _INJECT_MARK in injected3, "FAIL: 大写 </BODY> 时未注入"
    print(f"  PASS: 大写 </BODY> 大小写不敏感（长度 {len(injected3)}）")

    print("\n=== 父页面监听脚本预览（前 200 字符）===")
    print(_build_parent_listener_script()[:200] + "...")

    print("\n=== resize 脚本预览（前 200 字符）===")
    print(build_resize_script()[:200] + "...")

    print("\n全部自测通过。")
