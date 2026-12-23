# DeepSeek Chat

独立的 DeepSeek 聊天页面：注册登录、会话管理、SSE 流式对话、深度思考、联网搜索、Markdown 流式渲染、模型切换，三容器 Docker 编排。

## 快速开始

```bash
cp .env.example .env      # 填入 DEEPSEEK_API_KEY
docker compose up -d --build
```

打开 http://localhost:8080

## 文档

- 设计：`docs/specs/2026-12-23-deepseek-chat-design.md`
- 计划：`docs/plans/2026-12-23-deepseek-chat-plan.md`
- 分支规范：`docs/gitflow.md`

## 技术栈

前端 React 19 + Vite 7 + TypeScript；后端 FastAPI + SQLAlchemy 2.0(async) + PyJWT；数据库 MySQL 8.0。
