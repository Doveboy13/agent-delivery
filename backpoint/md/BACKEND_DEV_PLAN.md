# AI落地工程师-FDEAgent后端开发大纲

## 1. 项目架构设计

### 1.1 整体架构

```
+-------------------+     +-------------------+     +-------------------+
|   前端页面        |<--->|   后端服务        |<--->|   数据存储        |
|   (HTML/React)    | HTTP |   (Python/Streamlit)|     |   (JSON/Redis)    |
+-------------------+     +-------------------+     +-------------------+
```

### 1.2 技术栈选择

- **后端框架**: Python + Streamlit
- **数据存储**: 内存JSON文件为主，Redis为辅
- **AI集成**: OpenAI API + 自定义Agent-Skill
- **部署环境**: 本地开发，M4 MacBook Pro

## 2. 数据存储设计方案

### 2.1 存储策略

```
优先级：内存JSON > Redis
```

### 2.2 具体实现

- **核心数据**：使用JSON文件存储在`data/`目录下
- **临时数据**：使用Streamlit的`st.session_state`内存存储
- **缓存数据**：使用Redis缓存LLM调用结果（可选）
- **文件存储**：使用本地文件系统存储上传的文件

### 2.3 数据目录结构

```
data/
├── companies/          # 企业数据
│   ├── {company_id}.json
├── skills/             # Skill配置
│   ├── voc_analysis.json
│   ├── listing_optimization.json
├── templates/          # 模板数据
│   ├── report_template.html
├── mock_data/          # Mock数据
│   ├── sample_comments.json
└── config.json         # 系统配置
```

## 3. 功能接口设计

### 3.1 企业访谈接口

#### 3.1.1 获取访谈问题

- **URL**: `/api/interview/questions`
- **Method**: GET
- **Params**: None
- **Response**:

```json
{
  "questions": [
    {
      "id": "q1",
      "question": "您主要经营哪些平台？",
      "type": "multiple_choice",
      "options": ["Amazon", "eBay", "Walmart", "Shopify"]
    }
  ]
}
```

#### 3.1.2 提交访谈答案

- **URL**: `/api/interview/submit`
- **Method**: POST
- **Params**:

```json
{
  "company_id": "string",
  "answers": {
    "q1": "Amazon",
    "q2": "精品模式"
  }
}
```

- **Response**:

```json
{
  "company_profile": {
    "company_id": "string",
    "platform": "Amazon",
    "business_model": "精品模式",
    "created_at": "timestamp"
  }
}
```

### 3.2 方案生成接口

#### 3.2.1 生成AI落地方案

- **URL**: `/api/solution/generate`
- **Method**: POST
- **Params**:

```json
{
  "company_id": "string"
}
```

- **Response**:

```json
{
  "solution": {
    "company_profile": {},
    "implementation_path": [
      "VOC分析",
      "Listing优化",
      "竞品监控"
    ],
    "capability_config": {
      "recommended_skills": ["voc_analysis", "listing_optimization"],
      "permission_matrix": {
        "运营": ["view_voc", "view_listing"],
        "经理": ["edit_config", "view_report"]
      }
    },
    "governance_rules": [
      "评论数据每日更新",
      "报告每周生成"
    ]
  }
}
```

### 3.3 Skill执行接口

#### 3.3.1 执行VOC分析Skill

- **URL**: `/api/skill/voc_analysis`
- **Method**: POST
- **Params**:

```json
{
  "company_id": "string",
  "comments": ["评论文本1", "评论文本2"],
  "analysis_dimensions": ["用户痛点", "产品建议"]
}
```

- **Response**:

```json
{
  "report": {
    "summary": "分析总结",
    "detailed_analysis": {
      "user_pain_points": ["痛点1", "痛点2"],
      "product_suggestions": ["建议1", "建议2"]
    },
    "visualizations": [
      {
        "type": "word_cloud",
        "data": {"positive": 60, "negative": 40}
      }
    ],
    "generated_at": "timestamp"
  }
}
```

### 3.4 工作台接口

#### 3.4.1 获取工作台数据

- **URL**: `/api/workspace/data`
- **Method**: GET
- **Params**:

```json
{
  "company_id": "string",
  "role": "运营"
}
```

- **Response**:

```json
{
  "tasks": [
    {
      "id": "task1",
      "title": "VOC评论分析",
      "status": "pending",
      "due_date": "2024-01-01"
    }
  ],
  "skills": [
    {
      "id": "voc_analysis",
      "name": "VOC分析",
      "description": "分析客户评论",
      "available": true
    }
  ]
}
```

## 4. Agent-Skill开发规范

### 4.1 Skill基础规范

```python
class BaseSkill:
    def __init__(self, skill_id, name, description):
        self.skill_id = skill_id
        self.name = name
        self.description = description
    
    def validate_input(self, params):
        """验证输入参数"""
        raise NotImplementedError
    
    def execute(self, params):
        """执行Skill逻辑"""
        raise NotImplementedError
    
    def format_output(self, result):
        """格式化输出"""
        raise NotImplementedError
```

### 4.2 VOC分析Skill实现

#### 4.2.1 Skill定义

```python
class VOCSkill(BaseSkill):
    def __init__(self):
        super().__init__(
            skill_id="voc_analysis",
            name="VOC评论分析",
            description="分析客户评论，提取关键洞察"
        )
        self.analysis_dimensions = [
            "用户痛点总结",
            "产品改进建议",
            "功能需求分析",
            "情感倾向分析"
        ]
    
    def validate_input(self, params):
        """验证输入参数"""
        if not params.get("comments"):
            raise ValueError("缺少评论数据")
        if not isinstance(params["comments"], list):
            raise ValueError("评论数据必须是列表")
        return True
    
    def execute(self, params):
        """执行VOC分析"""
        # 1. 数据预处理
        processed_comments = self._preprocess_comments(params["comments"])
        
        # 2. 调用LLM分析
        analysis_result = self._call_llm_analysis(
            processed_comments, 
            params.get("analysis_dimensions", self.analysis_dimensions)
        )
        
        # 3. 生成可视化数据
        visualizations = self._generate_visualizations(processed_comments)
        
        return {
            "analysis": analysis_result,
            "visualizations": visualizations,
            "summary": self._generate_summary(analysis_result)
        }
    
    def format_output(self, result):
        """格式化输出"""
        return {
            "report": {
                "summary": result["summary"],
                "detailed_analysis": result["analysis"],
                "visualizations": result["visualizations"],
                "generated_at": datetime.now().isoformat()
            }
        }
```

### 4.3 Skill注册中心

```python
class SkillRegistry:
    def __init__(self):
        self.skills = {}
    
    def register_skill(self, skill):
        """注册Skill"""
        self.skills[skill.skill_id] = skill
    
    def get_skill(self, skill_id):
        """获取Skill"""
        return self.skills.get(skill_id)
    
    def execute_skill(self, skill_id, params):
        """执行Skill"""
        skill = self.get_skill(skill_id)
        if not skill:
            raise ValueError(f"Skill {skill_id} 不存在")
        
        skill.validate_input(params)
        result = skill.execute(params)
        return skill.format_output(result)
```

## 5. 前端改动应对策略

### 5.1 接口兼容性设计

- **版本控制**: 在API路径中包含版本号 `/api/v1/...`
- **向后兼容**: 新增字段不影响旧接口，旧字段标记为deprecated
- **接口文档**: 使用Swagger/OpenAPI生成文档

### 5.2 前端集成方案

- **静态文件服务**: Streamlit直接提供静态文件服务
- **组件化集成**: 使用`st.components.v1.html`嵌入HTML组件
- **状态同步**: 通过URL参数和session_state同步状态

### 5.3 热更新支持

- **开发模式**: 使用Streamlit的开发模式支持热重载
- **配置热更新**: 监听配置文件变化，动态加载

## 6. 测试闭环设计

### 6.1 单元测试

```python
import unittest
from unittest.mock import Mock, patch

class TestVOCSkill(unittest.TestCase):
    def setUp(self):
        self.voc_skill = VOCSkill()
    
    def test_validate_input_valid(self):
        params = {"comments": ["好评", "差评"]}
        result = self.voc_skill.validate_input(params)
        self.assertTrue(result)
    
    def test_validate_input_invalid(self):
        params = {"comments": ""}
        with self.assertRaises(ValueError):
            self.voc_skill.validate_input(params)
    
    @patch('your_module.call_llm_api')
    def test_execute_success(self, mock_llm):
        mock_llm.return_value = {"analysis": "mock result"}
        params = {"comments": ["评论1", "评论2"]}
        result = self.voc_skill.execute(params)
        self.assertIn("analysis", result)
```

### 6.2 集成测试

```python
import requests

class TestAPIIntegration(unittest.TestCase):
    def setUp(self):
        self.base_url = "http://localhost:8501"
    
    def test_interview_submit(self):
        url = f"{self.base_url}/api/interview/submit"
        data = {
            "company_id": "test_company",
            "answers": {"q1": "Amazon"}
        }
        response = requests.post(url, json=data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("company_profile", response.json())
```

### 6.3 E2E测试

```python
import streamlit.testing.v1 as stv1

class TestE2E(stv1.StreamlitRunner):
    def test_full_workflow(self):
        # 启动应用
        self.run("app.py")
        
        # 模拟用户操作
        self.script("interview.py").run()
        self.script("solution.py").run()
        self.script("workspace.py").run()
        
        # 验证结果
        self.assertNoException()
```

### 6.4 测试覆盖率

- **单元测试覆盖率**: ≥ 80%
- **集成测试**: 覆盖所有核心接口
- **E2E测试**: 覆盖完整业务流程

## 7. 开发环境配置

### 7.1 依赖管理

```bash
# requirements.txt
streamlit==1.27.0
openai==1.12.0
redis==5.0.1
pandas==2.1.0
matplotlib==3.7.0
python-dotenv==1.0.0
```

### 7.2 环境变量

```env
# .env
OPENAI_API_KEY=your_openai_key
REDIS_HOST=localhost
REDIS_PORT=6379
DATA_DIR=./data
DEBUG=true
```

### 7.3 启动命令

```bash
# 开发环境
streamlit run app.py --server.port=8501 --server.headless=false

# 生产环境
gunicorn -b :8501 -w 4 -k uvicorn.workers.UvicornWorker app:app
```

## 8. 部署与监控

### 8.1 部署方案

- **本地开发**: 直接运行Streamlit
- **云端部署**: 使用Vercel、Streamlit Community Cloud或自建服务器
- **容器化**: 使用Docker打包

### 8.2 监控指标

- **API响应时间**: 记录每个接口的响应时间
- **错误率**: 监控API错误发生率
- **LLM调用统计**: 记录调用次数和成本
- **用户活跃度**: 统计活跃用户和使用频率

### 8.3 日志管理

- **结构化日志**: 使用JSON格式记录日志
- **错误追踪**: 集成Sentry或类似工具
- **访问日志**: 记录API访问情况

## 9. 项目里程碑

### 9.1 第一天

- 环境搭建和依赖安装
- 基础框架搭建
- 核心数据模型定义
- 基础API接口实现

### 9.2 第二天

- Skill系统实现
- 前端组件集成
- 完整业务流程打通
- 单元测试覆盖

### 9.3 第三天

- 集成测试和E2E测试
- 性能优化和错误处理
- 文档完善和代码清理
- 演示准备和彩排

## 10. 风险与应对

### 10.1 技术风险

- **LLM调用不稳定**: 准备静态Mock数据作为兜底
- **前端集成复杂**: 采用iframe嵌入方案作为备选
- **性能瓶颈**: 使用Redis缓存和异步处理

### 10.2 时间风险

- **范围控制**: 严格限制MVP功能范围
- **并行开发**: 前后端并行，接口先行
- **优先级排序**: 核心功能优先开发

### 10.3 质量风险

- **测试驱动**: 先写测试再写实现
- **代码审查**: 团队成员互相审查代码
- **持续集成**: 设置自动化测试流程

**项目状态**: 开发中
**最后更新**: 2024-01-01
**负责人**: [11]

