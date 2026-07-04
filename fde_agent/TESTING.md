# FDE Agent 测试清单

本清单用于进入阶段三之前验证当前系统边界：`app.py` 只负责全屏还原 endpoint legacy 前端；后端 `utils/*` 通过单元测试保障；本轮不实现 JS ↔ Python bridge。

## 1. 当前 legacy 前端还原测试

1. 启动服务：

```bash
cd fde_agent
/Users/apple/miniconda3/envs/fde_agent/bin/python -m streamlit run app.py
```

2. 打开浏览器中的服务地址。
3. 确认页面没有 Streamlit sidebar、没有“权限角色”、没有“FDE Agent 控制台”。
4. 走完整条前端交互链路：
   - 点击“开始配置我的企业 AI”。
   - 连续点击“下一步”进入资料上传和 AI 解析。
   - 点击“开始动态解析”。
   - 进入企业理解、生成开荒包、确认发布。
   - 点击“发布员工工作台”。
   - 进入数字员工 / VOC 页面。
   - 点击“运行 VOC Skill”。
   - 点击“提交到进化补给站”。
   - 如页面提供审核入口，继续点击“采纳反馈”。

## 2. 后端工具函数集成测试

运行后端单元测试：

```bash
cd fde_agent
/Users/apple/miniconda3/envs/fde_agent/bin/python -m pytest tests/test_contract_loader.py tests/test_auth.py tests/test_data_loader.py tests/test_loop_agent.py -q
```

这些测试覆盖：
- `utils/contract_loader.py` 的契约加载、坏 JSON fallback、required 字段校验、setup stage 子契约读取。
- `utils/auth.py` 的 RBAC-Lite 权限边界。
- `utils/data_loader.py` 的 mock 数据加载、缺失文件和坏 JSON 降级。
- `utils/loop_agent.py` 的 Maker-Checker 重试、反馈日志写入、规则提取。

## 3. 契约变更测试

当前 legacy 前端不读取 `data/contracts/*.json`，所以契约变更不会影响前端显示。

当前阶段只需通过 `tests/test_contract_loader.py` 验证契约文件仍可被后端加载。待阶段三或后续恢复 JS bridge / 契约渲染层后，再补充 UI 层契约联动测试。

## 4. 权限边界测试

当前 legacy 前端内部没有真实后端权限控制，也没有 URL/API 拦截层。

权限边界由 `utils/auth.py` 单元测试覆盖：
- `admin` 通过 `*` 通配访问任意 Skill。
- `manager` 可访问 `solution_generation`、`voc_analysis`。
- `viewer` 可访问 `interview`、`workspace`，不可访问 `solution_generation`、`voc_analysis`。

真正的 URL 绕过拦截和前端按钮权限禁用，需要后续 bridge/API 层实现后再做端到端验证。

## 5. Mock 降级测试

当前前端使用 legacy 单文件内置 mock/state，不依赖后端 mock 数据。

后端 mock 降级由 `tests/test_data_loader.py` 覆盖：
- 文件名自动补 `.json`。
- list JSON 包装为 `{ "_items": [...] }`。
- 文件不存在返回 `{}`。
- JSON 格式错误返回 `{}`。
- `load_mock_by_contract()` 根据 `mock_data_path` 加载数据。

## 6. 反馈日志格式验证

当前 E2E 只验证前端 JS state，不检查 `data/feedback_log.json`。

反馈日志写入通过 `submit_feedback()` 单元测试验证。日志条目应包含：
- `task_id`
- `original_input`
- `ai_initial_output`
- `user_final_output`
- `learned_rules`

测试使用临时日志文件隔离，避免污染真实 `data/feedback_log.json`。

## 7. Selenium 冒烟测试

运行完整测试：

```bash
cd fde_agent
/Users/apple/miniconda3/envs/fde_agent/bin/python -m pytest tests -q
```

`tests/e2e_smoke_test.py` 会：
- 使用随机端口自动启动 Streamlit。
- 轮询 `/_stcore/health`。
- 使用 Chrome headless 打开页面。
- 进入 Streamlit component iframe。
- 验证首页和关键按钮流程：开始配置、下一步、AI 解析、发布、运行 VOC、提交反馈。

如果本机 ChromeDriver 不可用，E2E 会输出明确失败原因；单元测试仍必须全部通过。
