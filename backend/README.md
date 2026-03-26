# RunDeck Agent Backend

基于 FastAPI 和 Agno AI Agent 构建的智能 RunDeck 监控和诊断后端服务。该服务不仅能同步 RunDeck 的任务执行状态，还利用 LLM 提供自动化的失败日志诊断、报告生成和告警分发功能。

## 目录结构说明

- **`agent/`**: AI Agent 核心逻辑
  - 包含了基于 `agno` 框架定义的智能体 (`log_analyzer_agent.py`)，工具链 (`tools/`) 以及 Prompt 定义 (`prompts.py`)。主要用于解析和诊断任务失败原因。
- **`api/`**: FastAPI 路由定义 (REST endpoints)
  - 提供了供前端调用的 REST API 接口定义，处理 HTTP 请求和响应。
- **`db/`**: 数据库连接配置
  - SQLAlchemy 异步数据库连接和会话依赖 (`session.py` 等)。
- **`job_descriptions/`**: 任务说明文档
  - 存放和业务相关的各个 Job 的上下文描述文件，可供 AI Agent 在诊断时提供先验知识以提高精度。
- **`models/`**: 数据模型
  - 包含 SQLAlchemy ORM 模型（与数据库表结构映射）和 Pydantic Schemas（数据验证和序列化）。
- **`scheduler/`**: 定时任务管理
  - 基于 APScheduler 的定时任务配置，例如每天定时生成并发送运行报告（`run_daily_report`）。
- **`services/`**: 核心业务逻辑层
  - **`rundeck_client.py`**: 负责调用真实的 RunDeck REST API 进行同步。
  - **`daily_report.py`**: 负责统计汇总并生成日报。
  - **`alert_dispatcher.py`**: 负责将告警或诊断结果推送到 企业微信/Email 等渠道。
- **`scripts/`**: 运维和开发辅助脚本
  - **`mock_rundeck_data.py`**: 测试脚本。用于向真实的 Rundeck 服务器写入 Mock 的 Project 和 Job 测试数据，并触发带随机成功/失败现象的真实运行记录。
  - **`get_token.py`**: 自动登录 Rundeck 并申请生成 API Token 的辅助脚本，常用于初始环境配置。
- **`main.py`**: 应用入口文件，负责初始化 FastAPI 实例和挂载路由。
- **`config.py`**: 应用级别的参数配置（从 `.env` 加载环境变量）。

## 开发与运行

1. 确保安装了 `uv` 或者相关的虚拟环境管理工具。
2. 安装依赖：
   ```bash
   uv pip install -r requirements.txt
   ```
3. 配置环境变量：复制 `.env.example` 到 `.env` 并填入相应的 Rundeck 地址与 Token。
4. 启动服务：
   ```bash
   uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

## Mock 数据生成

如果是在全新环境开发，需要模拟 Rundeck 中的任务和报错，可以运行以下命令在真实的 Rundeck 服务器中填充测试数据：

```bash
uv run python scripts/mock_rundeck_data.py
```
*此脚本会自动创建一个名为 `DevOps-Mocks` 的测试项目，生成 4 个带有随机成功/报错逻辑的 Job，并连续触发它们的执行以产生测试运行记录。*
