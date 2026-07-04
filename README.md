# agent-delivery

> FDE Agent —— 跨境电商 FDE（Field Deployment Engineer）智能体交付平台。
> 面向黑客松节奏的 Streamlit + 静态 HTML 前端 + Loop-Agent 自我进化内核。

本仓库聚合了「前端原型源」「主交付应用」「后端开发规约」三套资产，目标是让前端、后端、AI Skill 三类贡献者在同一仓库内并行迭代、互不打扰。

---

## 一、项目定位

| 维度 | 说明 |
| --- | --- |
| **是什么** | 一个可演示、可进化的跨境电商 FDE Agent 系统：从「开荒配置」到「工作台运行 Skill」到「反馈回流进化」的完整闭环。 |
| **演示目标** | 极短时间内交付一个稳定、有视觉冲击力、断网也能跑的 demo。 |
| **架构目标** | 契约优先（Contract-First）、前后端解耦、权限可控制、Loop-Agent 自我进化。 |
| **三段式愿景** | ① 演示稳定（legacy 前端还原）→ ② 契约解耦（`data/contracts/*.json`）→ ③ 进化闭环（Maker-Checker + 反馈学习）。 |

---

## 二、仓库结构总览

```mermaid
flowchart LR
    subgraph endpoint["endpoint/  前端原型源"]
        EP1["legacy/source-v7-6.html<br/>单文件 demo"]
        EP2["frontend/components/*.html<br/>拆分组件"]
        EP3["data/*.json<br/>前端 mock"]
    end

    subgraph fde["fde_agent/  主交付应用"]
        FA1["app.py<br/>Streamlit 入口"]
        FA2["static/<br/>前端资产副本"]
        FA3["utils/<br/>后端内核"]
        FA4["data/<br/>契约+mock+skill"]
        FA5["tests/<br/>单测+e2e"]
    end

    subgraph backpoint["backpoint/  开发规约"]
        BP1[".cursorrules<br/>硬约束"]
        BP2["md/BACKEND_DEV_PLAN_V2.md<br/>后端三阶段计划"]
        BP3["md/SKILL_V2.md<br/>编码规范"]
    end

    EP1 -- "1:1 复制" --> FA2
    EP2 -- "参考/同步" --> FA2
    BP1 -. "约束" .-> FA3
    BP2 -. "指导" .-> FA3
```

三大顶层目录的分工：

- [endpoint/fde-agent-streamlit/](endpoint/fde-agent-streamlit/)：前端原型源头（前端同学产出），单文件 demo 与拆分组件双形态并存。
- [fde_agent/](fde_agent/)：**主交付物**。唯一可启动的应用，前端资产 + 后端内核 + 数据契约都在这里。
- [backpoint/](backpoint/)：开发规约（`.cursorrules` 与设计文档），是所有代码生成的「宪法」。

---

## 三、技术栈与硬约束

| 类别 | 选型 | 备注 |
| --- | --- | --- |
| 全栈框架 | Streamlit (`streamlit>=1.30.0`) | 唯一入口 `app.py` |
| 前端集成 | `streamlit.components.v1.html()` | 嵌入静态 HTML/CSS/JS，禁用 Streamlit 原生 UI 替代核心交互 |
| 语言 | Python 3.11 | |
| 数据存储 | **仅** `st.session_state` + 本地 JSON | 严禁 MySQL/PostgreSQL/MongoDB/Redis |
| LLM 调用 | `openai` 官方 SDK | Prompt 统一放 `SKILL.md`，禁止硬编码 |
| 环境管理 | **miniconda（强制）** | 禁止 pip / venv |

红线（来自 [backpoint/.cursorrules](backpoint/.cursorrules)）：

- 严禁使用 pip 安装依赖、严禁使用虚拟环境，统一 miniconda。
- 严禁引入 MySQL/Redis 等外部数据库。
- 严禁在 `.py` 中硬编码大段 Prompt；业务逻辑必须从 `data/skills/*/SKILL.md` 读取。
- 严禁绕过契约直接操作前端文件。
- 前端微调应改 `static/` 下 HTML，禁止改后端逻辑去适配样式。

---

## 四、架构与数据流

当前 `app.py` 处于 **legacy 还原模式**：全屏渲染 endpoint 的单文件前端，后端 `utils/*` 内核已就绪但暂未通过 JS bridge 注入 UI。这是阶段二的明确边界，目的是先把演示链路跑通。

```mermaid
flowchart TB
    Browser["浏览器"]

    subgraph streamlit["Streamlit 壳 (app.py)"]
        HideCSS["hide_streamlit_shell<br/>隐藏默认 chrome"]
        PageSize["apply_page_size_js<br/>父页面高度监听"]
        Inject["inject_resize_script<br/>注入自适应脚本"]
        Iframe["components.html<br/>渲染 legacy 前端"]
    end

    subgraph legacy["legacy 前端 (static/legacy/source-v7-6.html)"]
        State["前端状态机<br/>data-action / data-route"]
        MutationObs["MutationObserver<br/>上报真实高度"]
    end

    subgraph kernel["后端内核 (utils/, 已就绪待接入)"]
        Contract["contract_loader<br/>契约加载"]
        Auth["auth<br/>RBAC-Lite"]
        Loop["loop_agent<br/>Maker-Checker"]
        LLM["llm / openai SDK"]
        DataLoader["data_loader<br/>mock 降级"]
    end

    subgraph data["data/"]
        Contracts[("contracts/*.json")]
        Mock[("mock/*.json")]
        Skills[("skills/*/SKILL.md")]
        Roles[("roles.json")]
        Feedback[("feedback_log.json")]
    end

    Browser --> Iframe
    HideCSS --> PageSize --> Inject --> Iframe
    Iframe --> State
    State -. postMessage .-> MutationObs
    MutationObs -. 改 iframe 高度 .-> Iframe
    Contract --> Contracts
    Auth --> Roles
    Loop --> Skills
    Loop --> LLM
    Loop --> Feedback
    DataLoader --> Mock
```

关键现状：

- **前端真实路径**：`app.py` → 读 `static/legacy/source-v7-6.html` → 注入 resize 脚本 → `components.html` 全屏渲染。
- **后端内核**：`contract_loader` / `auth` / `loop_agent` / `data_loader` / `llm` 已完整实现并由单元测试覆盖，等待阶段三通过 JS ↔ Python bridge 接入 UI。
- **未桥接项**：前端按钮事件尚未真正调用 `run_loop()` / `submit_feedback()`；权限校验、契约渲染也只在后端单测中生效。

---

## 五、核心目录详解

### 5.1 `endpoint/fde-agent-streamlit/` —— 前端原型源

| 路径 | 作用 |
| --- | --- |
| [endpoint/fde-agent-streamlit/legacy/source-v7-6.html](endpoint/fde-agent-streamlit/legacy/source-v7-6.html) | 单文件完整 demo（HTML+CSS+JS 全内联），是当前主前端的真实来源 |
| [endpoint/fde-agent-streamlit/frontend/components/](endpoint/fde-agent-streamlit/frontend/components/) | 拆分后的组件（step_1 ~ step_7、workbench、voc、evolution 等） |
| [endpoint/fde-agent-streamlit/frontend/layouts/base.html](endpoint/fde-agent-streamlit/frontend/layouts/base.html) | 整页外壳，注入 `{{styles}}` `{{script}}` `{{body}}` |
| [endpoint/fde-agent-streamlit/frontend/assets/](endpoint/fde-agent-streamlit/frontend/assets/) | 共享 `styles.css` 与 `app.js` |
| [endpoint/fde-agent-streamlit/SKILL.md](endpoint/fde-agent-streamlit/SKILL.md) | 前端组件契约与 state/event 协议 |
| [endpoint/fde-agent-streamlit/app.py](endpoint/fde-agent-streamlit/app.py) | 早期组件化渲染版本（参考用，非主入口） |

### 5.2 `fde_agent/` —— 主交付应用

| 路径 | 作用 |
| --- | --- |
| [fde_agent/app.py](fde_agent/app.py) | **唯一入口**：隐藏 Streamlit chrome → 注入高度监听 → 渲染 legacy 前端 |
| [fde_agent/static/legacy/source-v7-6.html](fde_agent/static/legacy/source-v7-6.html) | 从 endpoint 1:1 复制的前端源（主前端，禁止与 endpoint 失同步） |
| [fde_agent/static/components/](fde_agent/static/components/) | 拆分组件副本（备用，配合 `endpoint_renderer.py`） |
| [fde_agent/utils/page_sizing.py](fde_agent/utils/page_sizing.py) | iframe 高度自适应核心机制（postMessage + MutationObserver） |
| [fde_agent/utils/contract_loader.py](fde_agent/utils/contract_loader.py) | 契约加载（stage + step 双层），坏文件降级空契约 |
| [fde_agent/utils/auth.py](fde_agent/utils/auth.py) | RBAC-Lite 权限校验 |
| [fde_agent/utils/loop_agent.py](fde_agent/utils/loop_agent.py) | Loop-Agent 内核：SkillLoader + Maker-Checker + 反馈回流 + 规则提取 |
| [fde_agent/utils/llm.py](fde_agent/utils/llm.py) | LLM 统一入口，委托 `run_loop` 走 Maker-Checker |
| [fde_agent/utils/data_loader.py](fde_agent/utils/data_loader.py) | mock 数据加载（契约驱动 + 文件名兜底） |
| [fde_agent/utils/view.py](fde_agent/utils/view.py) | HTML 模板渲染引擎（`{{placeholder}}` 替换） |
| [fde_agent/utils/endpoint_renderer.py](fde_agent/utils/endpoint_renderer.py) | endpoint 组件渲染兼容层（备用渲染路径） |
| [fde_agent/utils/compat.py](fde_agent/utils/compat.py) | skill_id 前后端命名双向映射 |
| [fde_agent/utils/prompts.py](fde_agent/utils/prompts.py) | Prompt 字典（辅助，主 Prompt 仍在 SKILL.md） |
| [fde_agent/data/contracts/](fde_agent/data/contracts/) | 契约文件（setup/workbench/evolution/dashboard + step1-3） |
| [fde_agent/data/skills/voc_analysis/SKILL.md](fde_agent/data/skills/voc_analysis/SKILL.md) | VOC 分析 Skill 执行手册（示例 + 模板） |
| [fde_agent/data/roles.json](fde_agent/data/roles.json) | 角色权限映射 |
| [fde_agent/data/feedback_log.json](fde_agent/data/feedback_log.json) | 反馈回流持久化（Loop 记忆载体） |
| [fde_agent/tests/](fde_agent/tests/) | 单元测试 + Selenium e2e 冒烟测试 |

### 5.3 `backpoint/` —— 开发规约

| 路径 | 作用 |
| --- | --- |
| [backpoint/.cursorrules](backpoint/.cursorrules) | **硬约束宪法**：技术栈、目录规范、状态管理、Loop-Agent 原则 |
| [backpoint/md/BACKEND_DEV_PLAN_V2.md](backpoint/md/BACKEND_DEV_PLAN_V2.md) | 后端三阶段开发计划 |
| [backpoint/md/SKILL_V2.md](backpoint/md/SKILL_V2.md) | 编程技能规范（契约驱动 / 权限 / Loop / 防御性编程） |

---

## 六、契约优先开发模式

所有后端业务逻辑只依赖契约结构，不直接操作前端数据。前端变更只需更新契约，后端无需改动。

### 双层契约结构

| 层级 | 文件 | 用途 |
| --- | --- | --- |
| **Stage 契约** | `setup.json` / `workbench.json` / `evolution.json` / `dashboard.json` | 对应 endpoint 的四大舞台，含 `steps[]` / `components[]` 数组 |
| **Step 契约** | `step1.json` / `step2.json` / `step3.json` | 单步细粒度契约（input_schema / output_schema / mock_data_path） |

### 加载与降级

[contract_loader.py](fde_agent/utils/contract_loader.py) 提供两个加载器，**任何文件缺失或 JSON 损坏都返回字段齐全的空契约，禁止抛异常导致白屏**：

- `load_contract(step_id)` → 读 `data/contracts/stepX.json`
- `load_stage_contract(stage_id)` → 读 stage 契约 + `get_setup_step_contract(stage, step)` 取子配置
- `validate_against_contract(data, contract)` → 校验顶层 required 字段（Checker 第一道过滤）

---

## 七、Loop-Agent 进化闭环

这是本系统区别于「单次问答工具」的核心能力。

```mermaid
flowchart LR
    Input["用户输入<br/>(comments 等)"]

    subgraph maker["Maker Agent"]
        Skill["SkillLoader<br/>读 SKILL.md"]
        Make["生成初版 output"]
    end

    subgraph checker["Checker"]
        Contract["契约 output_schema"]
        Rules["validation_rules"]
        Check{"通过?"}
    end

    Mock["mock_output 降级<br/>(断网也能展示)"]
    Output["最终 output"]

    subgraph feedback["反馈回流"]
        UserEdit["用户修改 output"]
        Submit["submit_feedback()"]
        Log[("feedback_log.json")]
        Extract["extract_rules()<br/>启发式规则提取"]
        Learned[("learned_rules.json")]
    end

    Input --> Skill --> Make
    Make --> Check
    Check -- "不通过 + 重试 N 次" --> Make
    Check -- "通过" --> Output
    Check -- "用尽重试" --> Mock --> Output
    Output --> UserEdit --> Submit --> Log
    Submit --> Extract --> Learned
    Learned -. 下次加载影响行为 .-> Skill
```

### 关键 API

| 函数 | 文件 | 作用 |
| --- | --- | --- |
| `run_loop(skill_id, user_input, contract=...)` | [loop_agent.py](fde_agent/utils/loop_agent.py) | 执行一次 Maker-Checker 循环，返回 `{output, status, iterations, used_mock}` |
| `submit_feedback(task_id, original_output, user_edits, ...)` | [loop_agent.py](fde_agent/utils/loop_agent.py) | 写 feedback_log + 自动触发规则提取 |
| `extract_rules(feedback_entry)` | [loop_agent.py](fde_agent/utils/loop_agent.py) | 从「AI 初始输出 vs 用户修改」差异归纳可复用规则 |
| `call_llm_api(skill_id, params, contract=...)` | [llm.py](fde_agent/utils/llm.py) | 业务层统一入口，内部委托 `run_loop` |

**接入现状**：上述 API 已实现并由单测覆盖；前端按钮调用链（JS bridge）尚未接入，当前 demo 走 legacy 前端内置 mock/state。

---

## 八、权限模型（RBAC-Lite）

权限配置在 [roles.json](fde_agent/data/roles.json)，校验在 [auth.py](fde_agent/utils/auth.py)。角色存储于 `st.session_state.current_role`，禁止硬编码角色名。

### Skill 访问矩阵

| Skill ID | admin | manager | viewer |
| --- | :-: | :-: | :-: |
| `interview`（开荒配置） | ✓ | ✓ | ✓ |
| `workspace`（工作台） | ✓ | ✓ | ✓ |
| `listing_optimization`（Listing） | ✓ | ✓ | ✓ |
| `solution_generation`（方案生成） | ✓ | ✓ | ✗ |
| `voc_analysis` / 前端 `voc_review_insight` | ✓ | ✓ | ✗ |
| `ad_review`（广告审核） | ✓ | ✓ | ✗ |
| `feedback_review`（反馈审核） | ✓ | ✓ | ✗ |

`admin` 通过 `["*"]` 通配放行。命名映射在 [compat.py](fde_agent/utils/compat.py)（前端 `voc_review_insight` ↔ 后端 `voc_analysis`）。

---

## 九、本地启动

### 方式一：命令行（推荐调试用）

```bash
cd fde_agent
bash run.sh
```

[run.sh](fde_agent/run.sh) 会自动：检测/创建 conda `fde_agent` 环境 → 校验 streamlit → 启动 `http://localhost:8501`。

环境创建基于 [environment.yml](fde_agent/environment.yml)（`python=3.11` + `streamlit>=1.30.0`，channel `conda-forge`）。

### 方式二：双击应用（演示用）

```bash
cd fde_agent
bash build_launcher.sh      # 生成 FDE Agent.app
# 双击 FDE Agent.app，自动开 Terminal + 浏览器，关窗口即停
```

[build_launcher.sh](fde_agent/build_launcher.sh) 会探测 miniconda、写入 `Info.plist`、生成可见 Terminal 启动器，跨机器可移植。

### 停止服务

- 命令行模式：`Ctrl+C`
- App 模式：关闭弹出的 Terminal 窗口（发送 SIGHUP）

---

## 十、测试

完整测试说明见 [fde_agent/TESTING.md](fde_agent/TESTING.md)。核心命令：

```bash
cd fde_agent
# 单元测试（契约/权限/数据/Loop）
/Users/apple/miniconda3/envs/fde_agent/bin/python -m pytest \
  tests/test_contract_loader.py tests/test_auth.py \
  tests/test_data_loader.py tests/test_loop_agent.py -q

# 全部测试（含 Selenium e2e 冒烟）
/Users/apple/miniconda3/envs/fde_agent/bin/python -m pytest tests -q
```

### 当前覆盖边界

| 已覆盖 | 未覆盖（阶段三） |
| --- | --- |
| `contract_loader` 契约加载/坏 JSON fallback/required 校验 | JS ↔ Python bridge 端到端 |
| `auth` RBAC 权限边界（admin/manager/viewer） | URL 绕过拦截、前端按钮禁用 |
| `data_loader` mock 加载/缺失降级 | 前端真实消费后端 mock |
| `loop_agent` Maker-Checker 重试/反馈写入/规则提取 | 真实 LLM 双 Agent（当前 Checker 走本地规则） |
| `e2e_smoke_test` Selenium 走完 legacy 前端主流程 | 契约变更的 UI 联动 |

---

## 十一、迭代指南

### 改前端样式 / 交互

1. **主路径（当前 demo）**：直接改 [fde_agent/static/legacy/source-v7-6.html](fde_agent/static/legacy/source-v7-6.html)，刷新即生效。
2. **保持同步**：同步修改 [endpoint/fde-agent-streamlit/legacy/source-v7-6.html](endpoint/fde-agent-streamlit/legacy/source-v7-6.html)，保持源头与交付物一致。
3. **组件化路径（备用）**：改 [fde_agent/static/components/](fde_agent/static/components/) 下对应 `.html`，通过 `endpoint_renderer.py` 拼装。

> 禁止为了适配前端样式去改后端 `app.py` 或 `utils/*`。

### 改后端业务逻辑（Skill 行为）

1. 改对应 [data/skills/*/SKILL.md](fde_agent/data/skills/voc_analysis/SKILL.md)：`maker_prompt` / `validation_rules` / `mock_output`。
2. 改数据形状：调整 [data/contracts/*.json](fde_agent/data/contracts/)。
3. **禁止**在 `.py` 中硬编码 Prompt 或业务规则。

### 新增一个 Skill

1. 在 [fde_agent/data/skills/](fde_agent/data/skills/) 下建 `{skill_id}/SKILL.md`（可参考 `voc_analysis`）。
2. 在 [roles.json](fde_agent/data/roles.json) 把新 skill_id 加入对应角色的 `skills` 列表。
3. 若前端命名与后端不同，在 [compat.py](fde_agent/utils/compat.py) 的 `FRONTEND_TO_BACKEND` 加映射。
4. 在 [tests/](fde_agent/tests/) 加该 skill 的 `run_loop` 单测（用 mock LLM 工厂）。

### 排坑清单

| 坑 | 现象 | 解法 |
| --- | --- | --- |
| iframe 高度不对 | chat-drawer/fab 被推到iframe底部，要滚到底才看到 | 由 [page_sizing.py](fde_agent/utils/page_sizing.py) 处理：注入 postMessage + MutationObserver，父页面动态改 `iframe.height`。改 DOM 自动跟随，零硬编码高度 |
| Streamlit chrome 没隐藏 | 出现 sidebar / header / 权限角色框 | `app.py` 的 `hide_streamlit_shell()` 已处理；若复现检查调用顺序 |
| 两套前端资产并存 | 改了 `static/components/` 没生效 | 当前主路径是 `static/legacy/source-v7-6.html`，组件化资产是备用 |
| `components.html` 弃用警告 | 控制台报 deprecation | streamlit 1.58+ 仍可用，可忽略；迁移到 `st.iframe` 会破坏整页 CSS/JS 共享 |
| conda 环境找不到 | `run.sh` 报环境不存在 | 脚本会自动按 `environment.yml` 创建；确保 miniconda 在 `~/miniconda3` |
| LLM 调用失败 | 页面显示占位数据 | 设计如此：`run_loop` 失败自动降级到 `SKILL.md` 的 `mock_output`，禁止白屏 |
| `feedback_log.json` 被污染 | 测试写了真实日志 | 单测用 `log_path` 参数注入临时文件（见 `test_loop_agent.py`） |

---

## 十二、当前阶段与路线图

对照 [BACKEND_DEV_PLAN_V2.md](backpoint/md/BACKEND_DEV_PLAN_V2.md) 的三阶段：

| 阶段 | 状态 | 内容 |
| --- | --- | --- |
| **阶段一：MVP 还原** | 已完成 | legacy 前端 1:1 还原，`page_sizing` 高度自适应，Streamlit chrome 隐藏 |
| **阶段二：契约 + 权限 + Loop 基础** | 已完成 | `contract_loader` / `auth` / `loop_agent`（含 `submit_feedback` / `extract_rules`）单测全绿 |
| **阶段三：闭环 + 性能** | 待办 | ① JS ↔ Python bridge 接入 UI；② 真实双 Agent（LLM Checker）；③ `st.cache_data` 缓存契约/权限；④ 错误日志前端可见；⑤ `feedback_log` 定期归档 |

---

## 十三、关键文件索引

| # | 文件 | 一句话 |
| :-: | --- | --- |
| 1 | [fde_agent/app.py](fde_agent/app.py) | 唯一 Streamlit 入口，全屏渲染 legacy 前端 |
| 2 | [fde_agent/static/legacy/source-v7-6.html](fde_agent/static/legacy/source-v7-6.html) | 当前主前端源（改样式改这里） |
| 3 | [fde_agent/utils/page_sizing.py](fde_agent/utils/page_sizing.py) | iframe 高度自适应核心机制 |
| 4 | [fde_agent/utils/contract_loader.py](fde_agent/utils/contract_loader.py) | 契约加载与降级 |
| 5 | [fde_agent/utils/auth.py](fde_agent/utils/auth.py) | RBAC-Lite 权限校验 |
| 6 | [fde_agent/utils/loop_agent.py](fde_agent/utils/loop_agent.py) | Loop-Agent 内核（Maker-Checker + 反馈学习） |
| 7 | [fde_agent/utils/llm.py](fde_agent/utils/llm.py) | LLM 统一入口 |
| 8 | [fde_agent/data/contracts/](fde_agent/data/contracts/) | 全部契约文件 |
| 9 | [fde_agent/data/skills/voc_analysis/SKILL.md](fde_agent/data/skills/voc_analysis/SKILL.md) | Skill 执行手册模板 |
| 10 | [fde_agent/data/roles.json](fde_agent/data/roles.json) | 角色权限配置 |
| 11 | [backpoint/.cursorrules](backpoint/.cursorrules) | 开发硬约束宪法 |
| 12 | [fde_agent/TESTING.md](fde_agent/TESTING.md) | 完整测试清单 |

---

## 贡献

- 前端同学：在 `endpoint/fde-agent-streamlit/` 产出，完成后同步到 `fde_agent/static/`。
- 后端同学：在 `fde_agent/utils/` + `fde_agent/data/` 迭代，遵循 `.cursorrules` 与 `SKILL_V2.md`。
- 任何代码生成前，请先读 [backpoint/.cursorrules](backpoint/.cursorrules) 与对应 `SKILL.md`。
