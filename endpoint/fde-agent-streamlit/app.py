from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components


ROOT = Path(__file__).parent
FRONTEND = ROOT / "frontend"
COMPONENTS = FRONTEND / "components"
DATA = ROOT / "data"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_json(name: str) -> dict[str, Any]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def tag(text: str, active: bool = False) -> str:
    cls = "pill active" if active else "pill"
    return f'<span class="{cls}">{esc(text)}</span>'


def nav_pill(label: str, active: bool) -> str:
    cls = "nav-pill active" if active else "nav-pill"
    return f'<span class="{cls}">{esc(label)}</span>'


def card(title: str, body: str, chips: list[str] | None = None) -> str:
    chip_html = f'<div class="chips">{"".join(tag(item) for item in chips or [])}</div>' if chips else ""
    return f'<div class="card"><h3>{esc(title)}</h3><p>{esc(body)}</p>{chip_html}</div>'


def metric(label: str, value: str, note: str = "") -> str:
    return f'<div class="metric"><small>{esc(label)}</small><strong>{esc(value)}</strong><p>{esc(note)}</p></div>'


def row(left: str, right: str = "", status: str = "ok") -> str:
    dot = f'<span class="status-dot {esc(status)}"></span>'
    return f'<div class="file-row">{dot} <strong>{esc(left)}</strong><p>{esc(right)}</p></div>'


def message(role: str, text: str) -> str:
    cls = "message user" if role == "user" else "message ai"
    name = "你" if role == "user" else "FDE Agent"
    return f'<div class="{cls}"><small>{name}</small><p>{esc(text)}</p></div>'


def render_component(name: str, values: dict[str, Any]) -> str:
    template = read_text(COMPONENTS / name)
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))
    return template


def render_page(parts: list[str]) -> str:
    base = read_text(FRONTEND / "layouts" / "base.html")
    styles = read_text(FRONTEND / "assets" / "styles.css")
    script = read_text(FRONTEND / "assets" / "app.js")
    return (
        base.replace("{{styles}}", styles)
        .replace("{{script}}", script)
        .replace("{{body}}", "\n".join(parts))
    )


def init_state() -> None:
    company = load_json("mock_company.json")
    pack = load_json("mock_knowledge_pack.json")
    skills = load_json("mock_skills.json")
    chat = load_json("mock_chat_history.json")

    defaults = {
        "stage": "setup",
        "setup_step": 1,
        "published": False,
        "analysis_progress": 0,
        "analysis_index": 0,
        "uploaded_files": ["会议纪要-6月.md", "Amazon运营周报.xlsx", "Listing优化SOP.pdf"],
        "company_profile": company,
        "knowledge_pack": pack,
        "skills": skills["skills"],
        "chat_messages": chat["messages"],
        "custom_industry": "可输入其他行业，例如 Walmart 运营团队、TikTok Shop 团队、独立站品牌团队。",
        "understanding_overrides": {},
        "voc_task": "分析 2024-05 的 Amazon Review，找出高频差评原因、卖点机会和 Listing 优化动作。",
        "voc_progress": 0,
        "voc_ran": False,
        "feedback_submitted": False,
        "feedback_accepted": False,
        "show_chat": True,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def header_values() -> dict[str, str]:
    labels = {
        "setup": "AI 开荒配置",
        "workbench": "企业 AI 工作台",
        "evolution": "进化补给站",
        "dashboard": "管理总览",
    }
    nav = "".join(nav_pill(label, st.session_state.stage == key) for key, label in labels.items())
    return {
        "company_name": st.session_state.company_profile["company_name"],
        "current_step_label": labels[st.session_state.stage],
        "nav_pills": nav,
        "publish_status": "已发布" if st.session_state.published else "尚未发布",
    }


def chat_values() -> dict[str, str]:
    skills = st.session_state.skills
    return {
        "company_name": st.session_state.company_profile["company_name"],
        "chat_messages": "".join(message(item["role"], item["text"]) for item in st.session_state.chat_messages),
        "available_skills": "".join(tag(skill["name"]) for skill in skills[:3]),
        "memory_scope": "企业画像、AI 开荒包、知识库摘要、当前页面、员工角色和最近聊天记录。",
    }


def setup_component() -> tuple[str, int]:
    step = st.session_state.setup_step
    company = st.session_state.company_profile
    pack = st.session_state.knowledge_pack

    if step == 1:
        industries = [
            ("Amazon 品牌精品", "以 CLAWHUNT 为样板，跑通评论洞察到岗位工作台的闭环。"),
            ("TikTok Shop", "适合内容、达人、客服和履约链路，赛后扩展。"),
            ("Walmart / 独立站", "适合作为跨平台能力复制方向，MVP 只展示。"),
        ]
        return render_component(
            "step_1_mode_select.html",
            {
                "industry_cards": "".join(card(title, body, ["推荐"] if idx == 0 else []) for idx, (title, body) in enumerate(industries)),
                "custom_industry": st.session_state.custom_industry,
            },
        ), 760

    if step == 2:
        cards = [
            ("公司类型", company["industry"]),
            ("主要团队", "、".join(company["teams"])),
            ("平台/市场", "、".join(company["markets"])),
            ("品类", "、".join(company["categories"])),
            ("核心痛点", "；".join(company["core_pains"])),
            ("敏感边界", "、".join(company["restricted"])),
        ]
        return render_component(
            "step_2_company_info.html",
            {"company_cards": "".join(card(title, body) for title, body in cards)},
        ), 860

    if step == 3:
        uploaded = "".join(row(name, "已进入解析队列") for name in st.session_state.uploaded_files)
        coverage = "".join(
            [
                metric("会议/周报", "已覆盖", "可抽取业务规则"),
                metric("SOP", "已覆盖", "可沉淀流程"),
                metric("评论数据", "Mock", "用于 VOC Skill"),
                metric("广告报表", "待补", "后续 Connector"),
            ]
        )
        return render_component(
            "step_3_upload_docs.html",
            {"uploaded_files": uploaded, "coverage_metrics": coverage},
        ), 780

    if step == 4:
        steps = [
            "读取上传文件与 mock 评论数据",
            "抽取公司事实、岗位和业务边界",
            "识别首批可落地任务和 Skills",
            "生成企业画像与 Company Brain 草稿",
            "整理开荒包和权限规则",
        ]
        active = st.session_state.analysis_index
        step_rows = "".join(
            row(item, "完成" if idx < active else ("运行中" if idx == active else "等待"), "ok" if idx < active else ("active" if idx == active else ""))
            for idx, item in enumerate(steps)
        )
        logs = "".join(row(f"Step {idx + 1}", item, "ok" if idx < active else "active") for idx, item in enumerate(steps[: active + 1]))
        return render_component(
            "step_4_ai_parse.html",
            {
                "analysis_progress": st.session_state.analysis_progress,
                "analysis_steps": step_rows,
                "analysis_logs": logs,
            },
        ), 820

    if step == 5:
        items = [
            ("公司类型", "跨境电商公司，Amazon 品牌精品模式。"),
            ("主要团队", "运营、产品、设计、供应链、物流和广告运营。"),
            ("核心痛点", "经验分散、Listing 优化依赖老员工、评论洞察难以进入产品和设计动作。"),
            ("资料覆盖", "会议纪要、周报、组织架构、SOP、Listing 已覆盖；客服工单和广告搜索词待补。"),
            ("默认敏感边界", "利润、采购成本、供应商合同不进入普通员工工作台。"),
            ("首批能力判断", "优先发布 VOC 评论洞察 Skill，再扩展 Listing 优化和广告复盘。"),
        ]
        html_cards = "".join(card(title, st.session_state.understanding_overrides.get(title, body), ["可编辑", "有证据"]) for title, body in items)
        return render_component("step_5_confirm_understanding.html", {"understanding_cards": html_cards}), 860

    if step == 6:
        package_metrics = "".join(
            [
                metric("知识库", str(len(pack["knowledge_base"])), "Company Brain 草稿"),
                metric("数字员工", str(len(pack["digital_employees"])), "首批岗位助手"),
                metric("Skills", str(len(st.session_state.skills)), "VOC 可运行"),
                metric("Connectors", str(len(pack["connectors"])), "Mock 状态"),
            ]
        )
        sections = [
            ("企业知识库", "、".join(pack["knowledge_base"])),
            ("数字员工", "、".join(pack["digital_employees"])),
            ("Connector / MCP", "、".join(f'{item["name"]}：{item["status"]}' for item in pack["connectors"])),
            ("权限规则", "；".join(pack["permissions"])),
        ]
        return render_component(
            "step_6_generate_package.html",
            {
                "package_metrics": package_metrics,
                "package_sections": "".join(card(title, body) for title, body in sections),
            },
        ), 900

    scope = "".join(row(item, "将开放到员工工作台") for item in ["Amazon 运营助手", "VOC 评论洞察 Skill", "评论数据 Mock Connector", "全局 FDE Agent 对话"])
    checks = "".join(row(item, "通过", "ok") for item in pack["permissions"])
    return render_component(
        "step_7_publish_confirm.html",
        {"publish_scope": scope, "permission_checks": checks},
    ), 760


def workbench_component() -> tuple[str, int]:
    skills = st.session_state.skills
    role_agents = "".join(row(name, "已绑定岗位上下文和首批 Skills") for name in st.session_state.knowledge_pack["digital_employees"])
    skill_rows = "".join(row(skill["name"], f'{skill["version"]} / {skill["owner"]}') for skill in skills)
    catalog = render_component(
        "workbench_skill_catalog.html",
        {"role_agents": role_agents, "skill_catalog": skill_rows},
    )
    voc = skills[0]
    detail = render_component(
        "workbench_skill_detail.html",
        {
            "skill_name": voc["name"],
            "skill_description": voc["scene"],
            "skill_scene": voc["scene"],
            "skill_inputs": voc["inputs"],
            "skill_permissions": voc["permissions"],
        },
    )
    runner = render_component(
        "voc_skill_runner.html",
        {
            "voc_task": st.session_state.voc_task,
            "voc_sources": "".join(tag(item) for item in ["Review Mock Data", "Q&A", "Listing 文案", "Company Brain"]),
            "voc_progress": st.session_state.voc_progress,
            "voc_steps": "".join(
                row(label, status, "ok" if st.session_state.voc_ran else "active")
                for label, status in [
                    ("读取评论数据", "已准备" if st.session_state.voc_ran else "等待运行"),
                    ("归因高频差评", "完成" if st.session_state.voc_ran else "等待运行"),
                    ("生成 Listing 动作", "完成" if st.session_state.voc_ran else "等待运行"),
                ]
            ),
        },
    )
    parts = [catalog, detail, runner]
    if st.session_state.voc_ran:
        parts.append(voc_report_component())
    return "\n".join(parts), 1700 if st.session_state.voc_ran else 1250


def voc_report_component() -> str:
    metrics = "".join(
        [
            metric("核心痛点", "5", "质量、包装、气味、容量、价格"),
            metric("高频差评", "38%", "集中在质量稳定性"),
            metric("机会卖点", "6", "可进入 Listing 和图片 Brief"),
            metric("下一步动作", "7", "运营/产品/客服联动"),
        ]
    )
    sections = [
        ("高频差评归因", "质量不稳定、包装破损、容量误解、气味残留、安装说明不清。"),
        ("卖点机会", "突出耐用、易清洁、真实容量、使用场景和售后承诺。"),
        ("Listing 优化", "标题补充核心场景词，五点加入问题规避，A+ 增加尺寸与使用步骤图。"),
        ("产品/运营动作", "补充质检口径、更新 FAQ、客服沉淀标准回复，设计侧输出图片 Brief。"),
    ]
    return render_component(
        "voc_report.html",
        {
            "voc_metrics": metrics,
            "voc_report_sections": "".join(f'<div class="report-section"><h3>{esc(title)}</h3><p>{esc(body)}</p></div>' for title, body in sections),
        },
    )


def evolution_component() -> tuple[str, int]:
    if st.session_state.feedback_submitted:
        queue = row("VOC 报告反馈：质量归因需要加入客服工单", "来自 Amazon 运营 / 待审核", "active")
    else:
        queue = row("暂无反馈", "员工提交反馈后进入这里", "")

    version = "VOC Skill v1.1" if st.session_state.feedback_accepted else "VOC Skill v1.0"
    note = "已采纳反馈，新增客服工单归因规则。" if st.session_state.feedback_accepted else "等待管理员审核反馈。"
    changes = [
        "补充客服工单作为可选输入",
        "报告中增加证据来源说明",
        "低分反馈自动进入管理员审核队列",
    ]
    return render_component(
        "evolution_station.html",
        {
            "feedback_queue": queue,
            "skill_version": version,
            "version_note": note,
            "change_log": "".join(row(item, "已发布" if st.session_state.feedback_accepted else "待发布", "ok" if st.session_state.feedback_accepted else "active") for item in changes),
        },
    ), 860


def dashboard_component() -> tuple[str, int]:
    body = """
    <section class="component">
      <div class="hero">
        <span class="tag accent">ADMIN DASHBOARD</span>
        <h1>AI 落地状态总览</h1>
        <p>管理端看发布状态、员工使用情况、Skill 版本和反馈闭环。</p>
      </div>
      <div class="metric-grid">
        {metrics}
      </div>
    </section>
    """.format(
        metrics="".join(
            [
                metric("发布状态", "已发布" if st.session_state.published else "待发布", "员工工作台"),
                metric("VOC 运行", "1" if st.session_state.voc_ran else "0", "主链路"),
                metric("反馈", "1" if st.session_state.feedback_submitted else "0", "进化补给站"),
                metric("Skill 版本", "v1.1" if st.session_state.feedback_accepted else "v1.0", "VOC"),
            ]
        )
    )
    return body, 620


def active_body() -> tuple[str, int]:
    if st.session_state.stage == "setup":
        return setup_component()
    if st.session_state.stage == "workbench":
        return workbench_component()
    if st.session_state.stage == "evolution":
        return evolution_component()
    return dashboard_component()


def add_sidebar_controls() -> None:
    st.sidebar.title("FDE Demo 控制台")
    stages = {
        "setup": "AI 开荒配置",
        "workbench": "企业 AI 工作台",
        "evolution": "进化补给站",
        "dashboard": "管理总览",
    }
    for key, label in stages.items():
        if st.sidebar.button(label, use_container_width=True):
            st.session_state.stage = key
            st.rerun()

    st.sidebar.divider()
    st.session_state.show_chat = st.sidebar.checkbox("显示全局对话", value=st.session_state.show_chat)

    if st.session_state.stage == "setup":
        st.sidebar.caption(f"当前步骤：{st.session_state.setup_step}/7")
        col1, col2 = st.sidebar.columns(2)
        if col1.button("上一步", use_container_width=True):
            st.session_state.setup_step = max(1, st.session_state.setup_step - 1)
            st.rerun()
        if col2.button("下一步", use_container_width=True):
            st.session_state.setup_step = min(7, st.session_state.setup_step + 1)
            st.rerun()

        if st.session_state.setup_step == 3:
            uploaded = st.sidebar.file_uploader("上传企业文件", accept_multiple_files=True)
            if uploaded:
                names = [item.name for item in uploaded]
                st.session_state.uploaded_files = sorted(set(st.session_state.uploaded_files + names))

        if st.session_state.setup_step == 4:
            if st.sidebar.button("推进 AI 解析一步", type="primary", use_container_width=True):
                st.session_state.analysis_index = min(4, st.session_state.analysis_index + 1)
                st.session_state.analysis_progress = min(100, st.session_state.analysis_progress + 20)
                st.rerun()

        if st.session_state.setup_step == 5:
            edit = st.sidebar.text_area("编辑核心痛点理解", value=st.session_state.understanding_overrides.get("核心痛点", "经验分散、Listing 优化依赖老员工、评论洞察难以进入产品和设计动作。"))
            if st.sidebar.button("保存理解", use_container_width=True):
                st.session_state.understanding_overrides["核心痛点"] = edit
                st.rerun()

        if st.session_state.setup_step == 7:
            if st.sidebar.button("发布工作台", type="primary", use_container_width=True):
                st.session_state.published = True
                st.session_state.stage = "workbench"
                st.rerun()

    if st.session_state.stage == "workbench":
        st.sidebar.text_area("VOC 任务输入", key="voc_task")
        if st.sidebar.button("运行 VOC Skill", type="primary", use_container_width=True):
            st.session_state.voc_ran = True
            st.session_state.voc_progress = 100
            st.session_state.chat_messages.append({"role": "ai", "text": "VOC 评论洞察 Skill 已完成，报告已生成。"})
            st.rerun()
        if st.session_state.voc_ran and st.sidebar.button("提交反馈到进化补给站", use_container_width=True):
            st.session_state.feedback_submitted = True
            st.session_state.stage = "evolution"
            st.session_state.chat_messages.append({"role": "ai", "text": "已把 VOC 报告反馈送入进化补给站，等待管理员审核。"})
            st.rerun()

    if st.session_state.stage == "evolution":
        if st.session_state.feedback_submitted and st.sidebar.button("采纳反馈并升级 Skill", type="primary", use_container_width=True):
            st.session_state.feedback_accepted = True
            st.session_state.chat_messages.append({"role": "ai", "text": "管理员已采纳反馈，VOC Skill 已升级到 v1.1。"})
            st.rerun()

    st.sidebar.divider()
    prompt = st.sidebar.text_input("全局对话输入", placeholder="输入：你好 / 帮我调用 VOC Skill")
    if st.sidebar.button("发送给 FDE Agent", use_container_width=True) and prompt:
        st.session_state.chat_messages.append({"role": "user", "text": prompt})
        if "voc" in prompt.lower() or "评论" in prompt:
            st.session_state.stage = "workbench"
            st.session_state.chat_messages.append({"role": "ai", "text": "我可以调用 VOC 评论洞察 Skill。已为你打开数字员工里的运行面板。"})
        elif prompt.strip() in {"你好", "hello", "hi"}:
            st.session_state.chat_messages.append({"role": "ai", "text": "我是 CLAWHUNT FDE Agent，有什么可以帮你？"})
        else:
            st.session_state.chat_messages.append({"role": "ai", "text": "我会基于企业画像、开荒包、知识库和已发布 Skills 回答。这个入口下一步可以接真实模型。"})
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="FDE Agent Streamlit Demo", layout="wide")
    init_state()
    add_sidebar_controls()

    body, height = active_body()
    parts = [render_component("header.html", header_values()), body]
    if st.session_state.show_chat:
        parts.append(render_component("global_chat_drawer.html", chat_values()))
        height += 680

    components.html(render_page(parts), height=height, scrolling=True)


if __name__ == "__main__":
    main()

