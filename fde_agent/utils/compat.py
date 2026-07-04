"""
skill_id 兼容层

前端（endpoint）使用业务化命名：voc_review_insight / listing_optimization / ad_review
后端 Loop-Agent 内核（loop_agent.py / SKILL.md）使用技术化命名：voc_analysis

本模块负责双向映射，让两层互不打扰：
- 前端按钮 → check_permission(role, "voc_review_insight") 通过
- 后端调用 → call_llm_api("voc_analysis", ...) 走对应 SKILL.md
"""

# 前端命名 → 后端命名
FRONTEND_TO_BACKEND: dict[str, str] = {
    "voc_review_insight": "voc_analysis",
    "listing_optimization": "listing_optimization",  # 暂未独立 SKILL，同名
    "ad_review": "ad_review",
    "interview": "interview",
    "feedback_review": "feedback_review",
}

# 后端命名 → 前端命名（反向查表）
BACKEND_TO_FRONTEND: dict[str, str] = {v: k for k, v in FRONTEND_TO_BACKEND.items()}


def to_backend_skill(skill_id: str) -> str:
    """把前端 skill_id 转成后端 SKILL.md 用的 id"""
    return FRONTEND_TO_BACKEND.get(skill_id, skill_id)


def to_frontend_skill(skill_id: str) -> str:
    """把后端 skill_id 转成前端 roles.json 用的 id"""
    return BACKEND_TO_FRONTEND.get(skill_id, skill_id)


if __name__ == "__main__":
    # 自测：映射闭环
    for fe in ("voc_review_insight", "listing_optimization", "ad_review"):
        be = to_backend_skill(fe)
        back = to_frontend_skill(be)
        print(f"{fe:25s} → backend={be:20s} → frontend={back}  roundtrip_ok={fe == back}")
