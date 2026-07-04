# FDE Agent 后端开发计划 (v2.0) - 契约式开发 + 权限管理

**目标**：构建可扩展、解耦、支持权限控制的后端框架，兼容动态前端变更和 Loop-Agent 进化能力。

---

### **一、核心架构调整**
1. **契约优先 (Contract-First)**：
   - 在 `data/contracts/` 目录下维护前端与后端交互的 **JSON 契约文件**（如 `step1.json`, `step2.json`）。
   - 后端代码仅依赖契约结构，不直接操作前端数据。前端变更只需更新契约文件，后端逻辑无需改动。

2. **权限管理 (RBAC-Lite)**：
   - 新增 `data/roles.json` 定义角色权限映射（如：`"admin"` 可访问所有 Skill，`"viewer"` 仅可查看报告）。
   - 在 `utils/auth.py` 中实现 `check_permission(role, skill_id)` 方法，确保每个功能点调用前进行权限校验。

3. **Loop-Agent 集成**：
   - 反馈数据存入 `data/feedback_log.json`，格式包含 `task_id`, `original_output`, `user_edits`, `learned_rules`。
   - 在 `loop_agent.py` 中实现 `submit_feedback()` 和 `extract_rules()` 方法，驱动进化循环。

---

### **二、阶段二：核心功能开发 (当前阶段)**
**目标**：实现契约驱动的业务逻辑、权限校验和基础 Loop 功能。

1. **契约绑定与数据加载**：
   - 编写 `load_contract(step_id)` 方法，从 `data/contracts/stepX.json` 加载契约数据。
   - 在 `app.py` 中，根据当前 `step` 加载对应契约，并渲染前端组件。

2. **权限管理模块**：
   - 在 `app.py` 启动时加载 `data/roles.json` 到内存（使用 `st.session_state.roles`）。
   - 每个 `render_stepX()` 函数开头加入权限检查：
     ```python
     if not check_permission(current_role, skill_id):
         st.warning("当前角色无权访问此功能。")
         return
     ```

3. **Loop-Agent 基础框架**：
   - 在 `loop_agent.py` 中实现 `submit_feedback()` 方法，将用户反馈写入 `feedback_log.json`。
   - 在 `app.py` 的反馈提交逻辑中调用 `submit_feedback()`。

---

### **三、阶段三：优化与闭环**
**目标**：集成高级 Loop 逻辑、错误处理和性能优化。

1. **Maker-Checker 模式**：
   - 在生成报告时，调用 Maker Agent 生成初稿，再用 Checker Agent 根据契约验证结果，必要时重试。

2. **实时规则学习**：
   - 在 `loop_agent.py` 中实现 `extract_rules()`，分析用户修改差异，提取新规则并追加到 `SKILL.md`（或单独规则文件）。

3. **异常处理与日志**：
   - 所有关键逻辑加入 `try...except`，错误日志写入 `data/errors.log`。
   - 前端展示错误提示，避免崩溃。

4. **性能优化**：
   - 使用 `st.experimental_memoization` 缓存契约加载和权限检查结果。
   - 压缩 `feedback_log.json` 定期归档。

---

### **四、交付物检查清单**
- [ ] 契约文件：`data/contracts/*.json` 结构完整。
- [ ] 权限配置：`data/roles.json` 定义清晰。
- [ ] 核心功能：所有 `render_stepX()` 函数完成且权限校验通过。
- [ ] Loop 功能：反馈提交、日志写入、基础规则提取功能可用。
- [ ] 测试覆盖：手动测试所有权限组合和反馈流程。

---