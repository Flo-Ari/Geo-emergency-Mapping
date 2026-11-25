# 平台智能体模块

本次分离为模块边界整理，不新增服务、不迁移数据库，也不改变模型配置、会话存储键或公开 URL。当前分支仍为 Python `main`，Java/Python 分支未改动。

## 后端（相对项目根目录）

| 文件 | 职责 |
| --- | --- |
| `backend/app/agent/__init__.py` | 聚合智能体路由，供 `app.main` 注册 |
| `backend/app/agent/schemas.py` | 模型设置、消息、附件、查询工具参数与账户输入验证 |
| `backend/app/agent/models.py` | 模型配置、账户、登录及模型连接测试 HTTP 接口 |
| `backend/app/agent/provider.py` | Chat Completions / Responses 传输、推理参数协商、用户配置读取 |
| `backend/app/agent/loop.py` | 有界循环、工具调用、结果观察、新闻/实况/POI 快捷工具 |
| `backend/app/agent/cli_tools.py` | 工具目录、参数结构、受限 CLI 子进程桥接 |
| `backend/app/agent/platform.py` | 浏览器任务、领取/完成、成果访问与用户归属检查 |

`app.services.user_models` 保留共享账户持久化和加密能力，`app.cli` 保留平台通用 CLI；智能体调用 GIS/新闻/获取数据业务接口，不复制这些业务实现。`/api/agent/*` 路径及既有 operationId 保持不变。

## 前端

`frontend/src/agent/components/ChatPanel.vue` 管理消息、滚动提示、输入框、附件与发送事件；`SessionRail.vue`、`ThinkingEffort.vue`、`AgentProfile.vue`、`ArtifactDialog.vue` 分别管理会话导航、思考强度、模型账户、成果预览。

`useChatSessions.ts` 维护会话数据；`useAgentConversation.ts` 负责意图识别、模型请求、回复处理、模板快捷路径，通过显式 `ConversationHost` 接口接入地图状态；`platformBridge.ts` 领取并返回浏览器任务结果；`templates/fireTemplates.ts` 保存手工制图模板；`attachments.ts`、`chatInput.ts` 处理输入。

工作区外壳仍在 `components/WorkbenchPanel.vue`；具体地图操作适配仍由 `App.vue` 提供，地图、专题图渲染和图层数据继续属于各自业务模块。公共 API 客户端、主题样式与共享类型为产品依赖，并非独立 npm 包。可以独立改造智能体逻辑和会话组件，但本次没有将智能体拆成独立部署服务。
