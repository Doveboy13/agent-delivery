# Skill: VOC 评论分析

> 本文件是 VOC 分析 Skill 的「执行手册」。Loop-Agent 启动时加载本文件作为
> 行为规范（.cursorrules 8.1 知识固化），Maker 与 Checker 两个 Agent 均依据
> 本文件工作。**修改本文件即修改 Agent 行为，禁止把 Prompt 硬编码进 .py 文件**。

- **skill_id**: `voc_analysis`
- **name**: VOC 评论分析
- **description**: 分析客户评论，提取关键洞察，输出结构化报告

---

## input_schema

调用本 Skill 时，`params` 必须满足以下结构：

```json
{
  "company_id": "string",
  "comments": ["string", "..."],
  "analysis_dimensions": ["用户痛点总结", "产品改进建议", "功能需求分析", "情感倾向分析"]
}
```

- `comments`：必填，列表，至少 1 条
- `analysis_dimensions`：选填，缺省时使用上述 4 个默认维度

---

## output_schema

Maker Agent 的产出必须严格符合以下结构（Checker 据此校验）：

```json
{
  "summary": "一句话总结，<= 80 字",
  "detailed_analysis": {
    "user_pain_points": ["痛点1", "痛点2"],
    "product_suggestions": ["建议1", "建议2"],
    "feature_requests": ["需求1"],
    "sentiment": { "positive": 60, "negative": 40 }
  },
  "generated_at": "ISO-8601 时间戳"
}
```

---

## validation_rules

Checker Agent 必须逐条核对，任一不通过则判定为「不合格」并要求 Maker 重试：

1. `summary` 必须存在且为非空字符串，长度 <= 80 字
2. `detailed_analysis` 必须包含全部 4 个键：`user_pain_points` / `product_suggestions` / `feature_requests` / `sentiment`
3. `sentiment` 的 `positive + negative` 必须等于 100（百分比）
4. 所有数组字段不能为空（至少 1 个元素）

---

## maker_prompt

> Maker Agent 的角色定义。Loop-Agent 会把本段拼装成 system message。

你是一位资深的跨境电商客户评论分析师。请根据输入的评论列表，按 output_schema 输出结构化 JSON。
要求：
- 基于评论事实提炼，禁止编造不存在的评论内容
- 情感倾向用百分比表示，正负相加必须为 100
- summary 用中文，简洁客观，不超过 80 字

---

## checker_prompt

> Checker Agent 的角色定义。

你是一位严格的质量审核员。请逐条对照 validation_rules 校验 Maker 的输出。
仅返回 JSON：`{"passed": true/false, "reasons": ["不通过的规则说明"]}`。

---

## mock_output

> LLM 调用失败时的降级数据（.cursorrules 4.数据兜底机制）。确保断网也能展示。

```json
{
  "summary": "用户对产品质量整体满意，但包装和说明书需改进。",
  "detailed_analysis": {
    "user_pain_points": ["包装容易破损", "说明书不够详细"],
    "product_suggestions": ["升级包装材料", "提供多语言说明书"],
    "feature_requests": ["增加防水功能"],
    "sentiment": { "positive": 70, "negative": 30 }
  },
  "generated_at": "2026-07-04T00:00:00+08:00"
}
```
