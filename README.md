# Git 提交分析工具 v2.0

这是一个基于Django的Web应用程序，用于分析Git提交记录并根据专案号匹配相关变更。**v2.0版本新增AI智能分析和历史记录存储功能。**

## 🚀 功能特性

### 核心功能
- 🔍 输入一个或多个专案号，智能搜索相关提交
- 📊 详细分析提交的变更内容和影响范围
- 🎯 提供精准的测试范围建议
- ⚠️ 智能评估变更风险等级
- 📈 生成专业的分析报告

### ✨ v2.0 新特性
- 🤖 **AI智能分析**: 使用大语言模型进行深度代码分析
- 💾 **历史记录存储**: 自动保存所有分析结果，支持历史查询
- 🔧 **灵活配置**: 支持环境变量配置，易于部署和管理
- 📋 **详细注释**: 全中文注释，代码可读性大幅提升
- 🛡️ **错误处理**: 完善的异常处理和用户友好的错误信息

## 📦 安装和运行

### 前提条件

- Python 3.8+
- Django 4.2+
- Git
- OpenAI API密钥（可选，用于AI分析功能）

### 快速开始

1. **克隆项目并安装依赖**：
```bash
git clone <repository-url>
cd git_analyzer
pip install -r requirements.txt
```

2. **配置环境变量**（可选）：
```bash
# 复制环境变量示例文件
cp env_example.txt .env

# 编辑 .env 文件，填入你的OpenAI API密钥
OPENAI_API_KEY=your_openai_api_key_here
AI_ANALYSIS_ENABLED=true
```

3. **初始化数据库**：
```bash
python3 manage.py migrate
```

4. **启动开发服务器**：
```bash
python3 manage.py runserver
```

5. **访问应用**：
   打开浏览器访问 `http://127.0.0.1:8000`

### 🔧 高级配置

#### AI分析配置
- `OPENAI_API_KEY`: OpenAI API密钥
- `OPENAI_MODEL`: 使用的模型（默认：gpt-3.5-turbo）
- `AI_ANALYSIS_ENABLED`: 是否启用AI分析（true/false）

#### 分析配置
- `MAX_COMMITS_PER_REQUEST`: 每次分析的最大提交数（默认：10）
- `MAX_DIFF_SIZE`: 最大代码差异大小（默认：50000字符）

#### 数据库配置
- `ENABLE_HISTORY`: 是否启用历史记录存储（默认：true）
- `CLEANUP_DAYS`: 自动清理天数（默认：30天）

## 📖 使用方法

### 🌐 Web界面使用

1. **启动服务器**后，在浏览器中访问 `http://127.0.0.1:8000`

2. **填写分析表单**：
   - **Git 仓库路径**: 支持多种格式
     - 📁 本地路径: `/path/to/local/repo`
     - 🌐 GitHub URL: `https://github.com/user/repo.git`
     - 🔗 GitHub短链: `user/repo`
   - **专案号**: 输入一个或多个专案号（每行一个）
   - **项目上下文**（可选）: 提供项目背景信息，帮助AI更好地分析

3. **开始分析**: 点击"开始分析"按钮

4. **查看分析结果**，包括：
   - 📋 匹配的提交记录
   - 📝 变更摘要（AI增强）
   - 🧪 建议的测试范围
   - ⚠️ 风险等级评估
   - 📊 文件变更统计
   - 🔍 详细的代码变更差异
   - 💼 业务影响分析（AI功能）
   - 🚀 部署注意事项（AI功能）

### 🔗 API接口使用

#### 分析接口
```bash
curl -X POST http://localhost:8000/analyze/ \
  -H "Content-Type: application/json" \
  -d '{
    "project_numbers": ["PROJ-001", "ISSUE-123"],
    "git_repo_path": "/path/to/your/repo",
    "enable_ai": true,
    "project_context": "这是一个电商系统的后端项目"
  }'
```

#### 历史记录接口
```bash
curl "http://localhost:8000/history/?repo_path=/path/to/repo&limit=10"
```

#### 配置信息接口
```bash
curl "http://localhost:8000/config/"
```

### 💻 命令行使用

使用Django管理命令进行测试：

```bash
python3 manage.py test_git_analysis /path/to/repo PROJ-001 ISSUE-123
```

### 🎬 演示脚本

运行演示脚本来测试功能：

```bash
python3 demo.py
```

注意：请先修改 `demo.py` 文件中的 `repo_path` 和 `project_numbers` 变量。

## 📝 示例

### 专案号格式示例
```
PROJ-001
ISSUE-123
TASK-456
BUG-789
FEATURE-2024-001
HOTFIX-001
```

### AI分析示例输出
```json
{
  "risk_level": "medium",
  "business_impact": "中等风险变更，建议进行充分测试",
  "deployment_notes": "部署前请确认相关功能正常工作",
  "code_quality": {
    "complexity": "medium",
    "maintainability": "good",
    "security_concerns": []
  },
  "ai_confidence": 0.85
}
```

## ⚠️ 注意事项

- 确保提供的Git仓库路径存在且可访问
- 专案号会在Git提交消息中进行模糊匹配
- AI分析需要有效的OpenAI API密钥
- 分析结果基于文件类型、变更数量和AI智能分析进行风险评估
- 历史记录会自动保存到数据库中，可通过配置控制清理策略

## 🛠️ 技术栈

### 后端框架
- **Django 4.2**: Web框架
- **Python 3.8+**: 编程语言
- **SQLite**: 默认数据库（支持PostgreSQL等）

### AI服务
- **OpenAI API**: GPT模型支持
- **自定义AI服务层**: 支持多种AI提供商

### 前端技术
- **Bootstrap 5**: UI框架
- **JavaScript (ES6+)**: 前端交互
- **响应式设计**: 支持移动端

### 其他工具
- **Git**: 版本控制分析
- **Python subprocess**: Git命令执行
- **JSON**: 数据存储和传输

## 🔄 版本更新

### v2.0.0 (当前版本)
- ✨ 新增AI智能分析功能
- 💾 新增历史记录存储
- 🔧 新增环境变量配置支持
- 📋 全面中文注释
- 🛡️ 完善错误处理机制
- 🔗 新增API接口

### v1.0.0
- 基础Git提交分析功能
- Web界面
- 基础风险评估
