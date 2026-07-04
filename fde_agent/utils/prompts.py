"""
Prompt 集中管理（.cursorrules 第 2 节第 4 条）

所有 LLM prompt 必须提取到本文件统一管理，禁止散落在业务代码里。
按 skill_id 索引，每个 prompt 是一段 system message 文案。

注意（SKILL_V2.md 三.2）：
真正的「执行手册」仍优先取自 data/skills/{skill_id}/SKILL.md 的 maker_prompt 段，
本文件是「兜底 Prompt」——SKILL.md 未配置时使用，确保 Maker 永远有 prompt 可用。
"""

PROMPTS: dict[str, str] = {
    "voc_analysis": (
        "你是一位资深的跨境电商客户评论分析师。"
        "请根据输入的评论列表，生成结构化 JSON：包含 summary（不超过80字）、"
        "detailed_analysis（user_pain_points / product_suggestions / "
        "feature_requests / sentiment{positive,negative}，正负相加=100）。"
        "仅基于评论事实提炼，禁止编造。"
    ),
    "solution_generation": (
        "你是一位跨境电商 AI 落地方案顾问。"
        "请根据企业的 company_profile，生成 implementation_path（实施路径数组）、"
        "capability_config（recommended_skills + permission_matrix）、"
        "governance_rules（治理规则数组）。方案要具体可执行。"
    ),
    "interview": (
        "你是一位企业访谈分析师。请根据用户提交的问答答案，"
        "提炼出 company_profile：company_id / platform / business_model / "
        "category / monthly_sales 等字段。"
    ),
    "workspace": (
        "你是一位工作台数据组装助手。请根据 company_id 和 role，"
        "返回该角色可见的 tasks 列表和可用 skills 列表。"
    ),
}

# 默认兜底 prompt：skill_id 未在 PROMPTS 中注册时使用
DEFAULT_PROMPT = (
    "你是 FDE Agent 系统中的 Maker Agent。"
    "请根据用户输入生成符合契约 schema 的结构化 JSON。"
)


def get_prompt(skill_id: str) -> str:
    """获取指定 skill 的 prompt，未注册则返回 DEFAULT_PROMPT"""
    return PROMPTS.get(skill_id, DEFAULT_PROMPT)
