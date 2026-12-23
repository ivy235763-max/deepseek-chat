# Gitflow

本仓库严格执行以下规则，`main` 分支已开启远程保护。

## 分支模型

```
main  ──●────────────────●        (受保护，只接受 PR)
         \              /
dev   ────●──●──●──●──           (集成分支)
           \  \  \
feature/…   ●  ●  ●              (每个任务一条)
```

## 铁律

1. **main 禁止直接 commit / push / 强推 / 删除**。任何进入 main 的变更必须先开 PR，由 PR 合并。
2. 所有开发从 `dev` 拉出 `feature/<task>`，开发完成后 **`git merge --no-ff`** 合回 `dev`。
3. `feature/*` 分支只承载一个任务，合并后保留分支记录，便于评分方追溯。
4. 功能全部完成后：push `dev` → 开 PR（dev → main）→ 合并；合并时不得删除 main。

## 任务分支清单

| 分支 | 任务 |
|---|---|
| `feature/scaffold` | 后端脚手架与数据库层 |
| `feature/auth` | 注册、登录与鉴权 |
| `feature/conversations` | 会话与消息增删改查 |
| `feature/chat-sse` | DeepSeek 客户端与正文流式对话 |
| `feature/thinking-search` | 深度思考与联网搜索 |
| `feature/frontend-auth` | 前端脚手架与登录注册页 |
| `feature/chat-ui` | 聊天界面、SSE 解析与会话管理 |
| `feature/markdown-stream` | Markdown 流式渲染、思考面板与来源 |
| `feature/dockerize` | Docker 化与三容器编排 |

## 远程保护配置

```bash
gh api repos/ivy235763-max/deepseek-chat/branches/main/protection
```

应看到 `required_pull_request_reviews` 非空、`allow_force_pushes: false`、`allow_deletions: false`。
