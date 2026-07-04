"""
Loop-Agent 核心模块（v2 升级版）

实现 .cursorrules 第 8 节 + BACKEND_DEV_PLAN_V2.md 第三节 Loop-Agent 架构：
1. 知识固化：SkillLoader 从 data/skills/{skill_id}/SKILL.md 读取执行手册
2. Maker-Checker：双 Agent 循环，Checker 校验不合格则 Maker 重试
3. 状态外置：反馈回流原子写入 data/feedback_log.json
4. 数据兜底：LLM 失败时降级到 SKILL.md 中的 mock_output，禁止白屏
5. 【v2 新增】submit_feedback()：对外标准 API（含 task_id/learned_rules 字段）
6. 【v2 新增】extract_rules()：从反馈差异启发式提取新规则，写入 learned_rules.json
7. 【v2 新增】_log_error()：结构化错误日志写入 data/errors.log
8. 【v2 新增】run_loop 支持契约 schema 作为 Checker 数据源

防御性编程要点（.cursorrules 第 5 节 + SKILL_V2 第四节）：
- 所有 JSON 读取使用 .get(key, default)
- 所有文件操作包 try-except，异常写入 errors.log
- 所有 LLM 调用失败必须降级到 mock，绝不抛异常到上层
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

# ============================================================
# 路径常量：以本文件所在位置为锚点，保证从任意 cwd 启动都正确
# ============================================================

_BASE_DIR = Path(__file__).resolve().parent.parent  # fde_agent/
DATA_DIR = _BASE_DIR / "data"
SKILLS_DIR = DATA_DIR / "skills"
FEEDBACK_LOG_PATH = DATA_DIR / "feedback_log.json"
ERRORS_LOG_PATH = DATA_DIR / "errors.log"

# Maker-Checker 循环最大重试次数（防止死循环，.cursorrules 8.3）
DEFAULT_MAX_ITERATIONS = 3


# ============================================================
# 【v2 新增】结构化错误日志（SKILL_V2 第四节）
# ============================================================

def _log_error(module: str, message: str, exc: BaseException | None = None) -> None:
    """
    将一条错误以 JSON 行格式追加到 data/errors.log（结构化日志）。

    SKILL_V2.md 第四节：所有外部调用异常必须捕获并记录到 errors.log。
    设计为「 append + 吞异常 」：日志失败也不抛，避免日志逻辑本身拖垮主流程。
    """
    record = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "module": module,
        "message": message,
    }
    if exc is not None:
        record["exception"] = f"{type(exc).__name__}: {exc}"

    try:
        ERRORS_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(ERRORS_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as log_exc:
        # 连日志都写失败，仅 print，绝不抛
        print(f"[loop_agent] errors.log 写入失败: {log_exc}")


# ============================================================
# 知识固化：SKILL.md 加载器（保留 v1 逻辑，v2 增契约感知）
# ============================================================

class SkillLoader:
    """
    从 data/skills/{skill_id}/SKILL.md 加载执行手册。

    .cursorrules 8.1：业务逻辑（如 VOC 分析维度）必须从 SKILL.md 读取，
    Agent 启动时加载作为执行手册，确保行为确定性。
    """

    def __init__(self, skill_id: str):
        self.skill_id = skill_id
        self.skill_path = SKILLS_DIR / skill_id / "SKILL.md"
        self.name = skill_id
        self.description = ""
        self.sections: dict[str, str] = {}
        self.mock_output: dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """读取并解析 SKILL.md；文件缺失时降级为空手册（禁止抛异常）"""
        try:
            raw = self.skill_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            print(f"[SkillLoader] WARN: 未找到 {self.skill_path}")
            return
        except OSError as e:
            _log_error("SkillLoader.load", f"读取失败 {self.skill_path}", e)
            return

        # 解析 YAML-like 的顶层 "- **key**: value"
        m_name = re.search(r"-\s\*\*name\*\*:\s*`?([^`\n]+)`?", raw)
        if m_name:
            self.name = m_name.group(1).strip()
        m_desc = re.search(r"-\s\*\*description\*\*:\s*(.+)", raw)
        if m_desc:
            self.description = m_desc.group(1).strip()

        self.sections = self._split_sections(raw)
        self.mock_output = self._extract_json_block(
            self.sections.get("mock_output", "")
        )

    @staticmethod
    def _split_sections(raw: str) -> dict[str, str]:
        """按 '## xxx' 标题切片，返回 {section_name: body}"""
        pattern = re.compile(r"^##\s+(\w+)\s*$", re.MULTILINE)
        result: dict[str, str] = {}
        matches = list(pattern.finditer(raw))
        for i, m in enumerate(matches):
            name = m.group(1)
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
            result[name] = raw[start:end].strip()
        return result

    @staticmethod
    def _extract_json_block(text: str) -> dict[str, Any]:
        """从 markdown 文本中提取第一个 ```json ... ``` 代码块"""
        if not text:
            return {}
        m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)
        if not m:
            return {}
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            return {}

    def get_section(self, name: str, default: str = "") -> str:
        """防御性读取段落，缺失返回默认值"""
        return self.sections.get(name, default)


# ============================================================
# LLM 调用封装（防御性降级）
# ============================================================

def _call_llm(system_prompt: str, user_payload: dict[str, Any]) -> dict[str, Any] | None:
    """
    调用 LLM 生成结构化 JSON。失败返回 None（由调用方降级到 mock）。

    .cursorrules 第 2 节：使用 openai 官方 SDK；
    .cursorrules 第 4 节：所有 LLM 逻辑必须 try-except，失败降级到 mock。
    本函数刻意只负责"调用 + 解析"，不负责兜底，兜底逻辑在 run_loop() 中。
    """
    try:
        # 延迟导入 openai：阶段二未必已配 KEY，避免模块加载即崩溃
        import openai  # type: ignore
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            return None  # 无 KEY 视同不可用，触发 mock 降级

        client = openai.OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as e:
        # 网络/鉴权/解析任意失败都吞掉，记录到 errors.log，绝不让上层白屏
        _log_error("_call_llm", "LLM 调用失败，将降级 mock", e)
        return None


# ============================================================
# Checker：本地规则校验（独立于 LLM，保证确定性）
# ============================================================

def check_voc_output(output: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    本地版的 Checker 校验，对照 SKILL.md 中 validation_rules。

    为何不直接让 LLM 当 Checker：本地规则确定性强、零成本、零延迟，
    适合做首轮过滤；LLM Checker 仅在需要语义判断时才启用。
    返回 (是否通过, 不通过原因列表)。
    """
    reasons: list[str] = []

    summary = output.get("summary", "")
    if not isinstance(summary, str) or not summary.strip():
        reasons.append("summary 必须为非空字符串")
    elif len(summary) > 80:
        reasons.append(f"summary 长度 {len(summary)} 超过 80 字")

    detail = output.get("detailed_analysis", {})
    for key in ("user_pain_points", "product_suggestions", "feature_requests"):
        arr = detail.get(key, [])
        if not isinstance(arr, list) or len(arr) == 0:
            reasons.append(f"detailed_analysis.{key} 不能为空数组")

    sentiment = detail.get("sentiment", {})
    pos = sentiment.get("positive")
    neg = sentiment.get("negative")
    if pos is None or neg is None:
        reasons.append("detailed_analysis.sentiment 缺少 positive/negative")
    elif (pos + neg) != 100:
        reasons.append(f"sentiment 正负相加应为 100，实际 {pos + neg}")

    return (len(reasons) == 0, reasons)


def check_with_contract(
    output: dict[str, Any],
    contract: dict[str, Any] | None,
) -> tuple[bool, list[str]]:
    """
    【v2 新增】契约驱动的 Checker。

    若提供了 contract，则优先用契约的 output_schema.required 校验顶层字段，
    再叠加 check_voc_output 的细粒度规则（仅对 voc 类输出有意义）。
    """
    reasons: list[str] = []

    # 1. 契约顶层 required 校验
    if contract:
        schema = contract.get("output_schema", {})
        for field in schema.get("required", []):
            if field not in output:
                reasons.append(f"缺少契约 required 字段: {field}")

    # 2. 细粒度规则（对 VOC 类输出有效，其他类型会被忽略）
    _, voc_reasons = check_voc_output(output)
    reasons.extend(voc_reasons)

    return (len(reasons) == 0, reasons)


# ============================================================
# Maker-Checker 主循环
# ============================================================

def run_loop(
    skill_id: str,
    user_input: dict[str, Any],
    *,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    llm_factory: Callable[[str, dict[str, Any]], dict[str, Any] | None] | None = None,
    contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    执行一次 Maker-Checker 循环（.cursorrules 8.3）。

    流程：
      1. SkillLoader 读取 data/skills/{skill_id}/SKILL.md 作为执行手册
      2. Maker Agent 按 maker_prompt 生成初版 output
      3. Checker 按契约 schema + validation_rules 校验
      4. 不通过则把 reasons 喂回 Maker 重试，最多 max_iterations 次
      5. 全部失败则降级到 SKILL.md 中的 mock_output，禁止抛异常

    Args:
        llm_factory: 可注入的 LLM 调用函数，便于单测 mock；默认走 _call_llm。
        contract: v2 新增。若提供，Checker 会优先按契约 output_schema 校验。

    Returns:
        包含 output / status / iterations / used_mock 的结构化结果
    """
    skill = SkillLoader(skill_id)
    call_llm = llm_factory or _call_llm
    maker_prompt = skill.get_section(
        "maker_prompt",
        "你是 Maker Agent，请根据输入生成结构化 JSON。",
    )

    last_reasons: list[str] = []
    output: dict[str, Any] = {}

    for iteration in range(1, max_iterations + 1):
        # 把上轮 Checker 反馈拼进 user_payload，让 Maker 针对性修正
        payload = dict(user_input)
        if last_reasons:
            payload["_checker_feedback"] = last_reasons

        output = call_llm(maker_prompt, payload) or {}

        if not output:
            # LLM 不可用，立刻降级，不再循环
            return _fallback_to_mock(skill, user_input, iteration, "llm_unavailable")

        passed, last_reasons = check_with_contract(output, contract)
        if passed:
            output.setdefault(
                "generated_at",
                datetime.now().astimezone().isoformat(),
            )
            return {
                "output": output,
                "status": "ok",
                "iterations": iteration,
                "used_mock": False,
            }

    # 循环用尽仍未通过 → 降级 mock
    return _fallback_to_mock(skill, user_input, max_iterations, "checker_failed")


def _fallback_to_mock(
    skill: SkillLoader,
    user_input: dict[str, Any],
    iterations: int,
    reason: str,
) -> dict[str, Any]:
    """
    降级到 SKILL.md 的 mock_output（.cursorrules 4.数据兜底）。

    若 mock_output 也为空（Skill 未配置），返回最小可用占位，禁止白屏。
    """
    mock = skill.mock_output or _minimal_placeholder()
    print(
        f"[loop_agent] 降级 mock: skill={skill.skill_id} "
        f"iterations={iterations} reason={reason}"
    )
    return {
        "output": mock,
        "status": "mock",
        "iterations": iterations,
        "used_mock": True,
        "fallback_reason": reason,
    }


def _minimal_placeholder() -> dict[str, Any]:
    """Skill 未配置 mock 时的最后兜底"""
    return {
        "summary": "（暂无分析结果，已降级展示占位）",
        "detailed_analysis": {
            "user_pain_points": ["暂无数据"],
            "product_suggestions": ["暂无数据"],
            "feature_requests": ["暂无数据"],
            "sentiment": {"positive": 50, "negative": 50},
        },
        "generated_at": datetime.now().astimezone().isoformat(),
    }


# ============================================================
# 反馈回流：状态外置到 feedback_log.json（.cursorrules 8.4）
# ============================================================

def append_feedback(
    skill_id: str,
    original_input: dict[str, Any],
    ai_initial_output: dict[str, Any],
    user_final_output: dict[str, Any],
    *,
    company_id: str = "",
    diff_summary: str = "",
    loop_iteration: int = 0,
    log_path: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """
    将一次反馈回流原子追加到 data/feedback_log.json（v1 保留 API，向后兼容）。

    .cursorrules 8.4：用户修改 AI 输出时，必须把 (原始输入, AI初始输出, 用户最终修改)
    打包追加到 feedback_log.json，作为未来自我进化的数据集。
    .cursorrules 8.2：状态外置，绝不能仅存在于 session_state。

    写入策略：读 → 追加 → 原子写（先写临时文件再 rename）
    """
    target = Path(log_path) if log_path else FEEDBACK_LOG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    try:
        if target.exists():
            raw = target.read_text(encoding="utf-8").strip()
            if raw:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    records = parsed
    except (json.JSONDecodeError, OSError) as e:
        _log_error("append_feedback", f"读取 {target} 失败，重建空数组", e)
        records = []

    entry = {
        "id": f"fb_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}",
        "skill_id": skill_id,
        "timestamp": datetime.now().astimezone().isoformat(),
        "company_id": company_id,
        "original_input": original_input,
        "ai_initial_output": ai_initial_output,
        "user_final_output": user_final_output,
        "diff_summary": diff_summary,
        "loop_iteration": loop_iteration,
    }
    records.append(entry)

    tmp_path = target.with_suffix(target.suffix + ".tmp")
    try:
        tmp_path.write_text(
            json.dumps(records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp_path, target)
    except OSError as e:
        _log_error("append_feedback", f"写入 {target} 失败", e)

    return entry


# ============================================================
# 【v2 新增】submit_feedback + extract_rules
# ============================================================

def submit_feedback(
    task_id: str,
    original_output: dict[str, Any],
    user_edits: dict[str, Any],
    *,
    skill_id: str = "",
    company_id: str = "",
    original_input: dict[str, Any] | None = None,
    loop_iteration: int = 0,
) -> dict[str, Any]:
    """
    【v2 标准 API】提交用户反馈，自动写入 feedback_log + 触发规则提取。

    BACKEND_DEV_PLAN_V2.md 三.3 + SKILL_V2.md 三.1：
    - 必须包含 task_id / original_output / user_edits 完整上下文
    - 同步调用 extract_rules() 尝试从差异中学习新规则

    与 append_feedback 的关系：本函数是 v2 的对外门面，内部转调 append_feedback
    并补充 task_id 字段；同时驱动规则提取闭环。

    Args:
        task_id: 业务任务标识（如 "step3_voc_20260704"）
        original_output: AI 初始输出
        user_edits: 用户最终修改后的输出
        skill_id: 关联的 Skill（用于把规则写到对应 learned_rules.json）
    """
    original_input = original_input or {}

    # 1. 计算差异摘要（粗粒度：哪些顶层 key 被改了）
    changed_keys = [
        k for k in set(original_output) | set(user_edits)
        if original_output.get(k) != user_edits.get(k)
    ]
    diff_summary = "用户修改了字段: " + ", ".join(sorted(changed_keys)) if changed_keys else "无修改"

    # 2. 写入 feedback_log（复用 v1 的原子写入逻辑）
    entry = append_feedback(
        skill_id=skill_id,
        original_input=original_input,
        ai_initial_output=original_output,
        user_final_output=user_edits,
        company_id=company_id,
        diff_summary=diff_summary,
        loop_iteration=loop_iteration,
    )
    # 补充 v2 字段
    entry["task_id"] = task_id

    # 3. 触发规则提取（SKILL_V2 三.3：在反馈处理逻辑中尝试提取新技能点）
    try:
        learned = extract_rules(entry)
        entry["learned_rules"] = learned
        # 把学到的规则持久化到对应 skill 目录
        if skill_id and learned:
            _persist_learned_rules(skill_id, learned)
    except Exception as e:
        _log_error("submit_feedback", "规则提取失败（不影响主流程）", e)
        entry["learned_rules"] = []

    return entry


def extract_rules(feedback_entry: dict[str, Any]) -> list[str]:
    """
    【v2】从一条反馈中启发式提取新规则。

    BACKEND_DEV_PLAN_V2.md 三.2 实时规则学习：
    分析 original_output 与 user_final_output 的差异，归纳可复用的规则。
    本版用启发式（heuristic）规则，避免引入 NLP 依赖。

    提取策略：
    - summary 被改短 → "summary 应更简洁"
    - 数组字段被删元素 → "{field} 应更聚焦，避免堆砌"
    - 数组字段被加元素 → "{field} 可补充更多维度"
    - 数值字段被调整 → "{field} 用户偏好不同的取值"
    """
    rules: list[str] = []
    original = feedback_entry.get("ai_initial_output", {})
    edited = feedback_entry.get("user_final_output", {})

    # summary 长度变化
    orig_summary = original.get("summary", "")
    edit_summary = edited.get("summary", "")
    if isinstance(orig_summary, str) and isinstance(edit_summary, str):
        if len(edit_summary) < len(orig_summary) * 0.7:
            rules.append("summary 应更简洁，避免冗长")
        elif len(edit_summary) > len(orig_summary) * 1.3:
            rules.append("summary 可适当增加细节")

    # 数组字段增删
    orig_detail = original.get("detailed_analysis", {})
    edit_detail = edited.get("detailed_analysis", {})
    for field in ("user_pain_points", "product_suggestions", "feature_requests"):
        o_arr = orig_detail.get(field, [])
        e_arr = edit_detail.get(field, [])
        if not isinstance(o_arr, list) or not isinstance(e_arr, list):
            continue
        if len(e_arr) < len(o_arr):
            rules.append(f"{field} 应更聚焦，减少冗余条目")
        elif len(e_arr) > len(o_arr):
            rules.append(f"{field} 可补充更多维度")

    # 情感比例调整
    o_sent = orig_detail.get("sentiment", {})
    e_sent = edit_detail.get("sentiment", {})
    o_pos = o_sent.get("positive")
    e_pos = e_sent.get("positive")
    if isinstance(o_pos, int) and isinstance(e_pos, int) and abs(o_pos - e_pos) >= 15:
        rules.append("sentiment 比例用户偏好需重新校准")

    return rules


def _persist_learned_rules(skill_id: str, rules: list[str]) -> None:
    """
    把提取出的规则追加到 data/skills/{skill_id}/learned_rules.json。

    文件不存在则创建，已存在则去重合并。规则学习是后台 Loop，
    任何 IO 失败都吞掉记日志，绝不阻断主流程。
    """
    target = SKILLS_DIR / skill_id / "learned_rules.json"
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        existing: list[str] = []
        if target.exists():
            raw = target.read_text(encoding="utf-8").strip()
            if raw:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    existing = parsed

        # 去重合并
        merged = list(dict.fromkeys(existing + rules))
        target.write_text(
            json.dumps(merged, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError) as e:
        _log_error("_persist_learned_rules", f"持久化规则到 {target} 失败", e)


# ============================================================
# 自测入口：python utils/loop_agent.py
# ============================================================

if __name__ == "__main__":
    # 用 mock LLM 工厂跑通 Maker-Checker，验证链路（无需真实 API KEY）
    def _fake_llm(system_prompt: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        # 模拟一个首轮故意不合格（情感相加≠100）→ 二轮修正的 Maker
        if payload.get("_checker_feedback"):
            return {
                "summary": "用户对产品质量满意，但包装需改进。",
                "detailed_analysis": {
                    "user_pain_points": ["包装破损"],
                    "product_suggestions": ["升级包装"],
                    "feature_requests": ["防水"],
                    "sentiment": {"positive": 70, "negative": 30},
                },
            }
        return {
            "summary": "初版报告",
            "detailed_analysis": {
                "user_pain_points": ["包装破损"],
                "product_suggestions": ["升级包装"],
                "feature_requests": ["防水"],
                "sentiment": {"positive": 60, "negative": 30},  # 故意 != 100
            },
        }

    print("=== run_loop 测试（带契约）===")
    result = run_loop(
        "voc_analysis",
        {"comments": ["包装很差", "质量很好"]},
        llm_factory=_fake_llm,
        contract={"output_schema": {"required": ["summary", "detailed_analysis"]}},
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n=== submit_feedback 测试（v2 API + 规则提取）===")
    original = result["output"]
    user_edited = {
        "summary": "短",  # 故意改短，触发"应简洁"规则
        "detailed_analysis": {
            "user_pain_points": ["仅保留一条痛点"],  # 数量减少，触发"应聚焦"规则
            "product_suggestions": ["升级包装", "增加说明书", "改色彩"],
            "feature_requests": ["防水"],
            "sentiment": {"positive": 90, "negative": 10},  # 比例大幅调整
        },
    }
    entry = submit_feedback(
        task_id="step3_voc_test_001",
        original_output=original,
        user_edits=user_edited,
        skill_id="voc_analysis",
        original_input={"comments": ["包装很差", "质量很好"]},
        loop_iteration=result["iterations"],
    )
    print(json.dumps(entry, ensure_ascii=False, indent=2))

    # 验证 learned_rules.json 已持久化
    learned_path = SKILLS_DIR / "voc_analysis" / "learned_rules.json"
    if learned_path.exists():
        print(f"\nlearned_rules.json 内容: "
              f"{learned_path.read_text(encoding='utf-8')}")

    print(f"\nfeedback_log.json 当前条数: "
          f"{len(json.loads(FEEDBACK_LOG_PATH.read_text(encoding='utf-8')))}")
