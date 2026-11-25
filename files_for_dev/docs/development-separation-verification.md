# 开发目录分离验收 · 2026-11-24

当前项目路径 `/home/casm/Projects/Geoemergency_Mapping`，分支 `main`。未修改 `java-python` 分支，未提交或推送。保留操作前用户已经删除 `prompt_backend`、`prompt_frontend` 的状态。

## 整理结果

- 原 `docs`、开发 `scripts`、`.agents/skills`、前后端测试与测试配置、前端资源检查脚本归入 `files_for_dev`。
- 本地专题图参考图、种子打包产物及 IDE 状态归档也已迁入，延续不提交本地材料的策略。IDE 运行时自行重建的 `.idea` 仍由 Git 忽略。
- 生产部署入口位于 `deploy`；种子下载/校验位于后端 `app/bootstrap`，数据来源与许可位于 `data/SOURCES.md`。
- 平台智能体独立为后端 `app/agent` 和前端 `src/agent`，前端对话区与消息编排从工作区外壳拆出。
- 生产 Compose 与 Dockerfile 不再包含测试文件/服务。开发验证使用独立 Compose 项目，不接触已有业务数据卷。
- 独立镜像启动检查发现 GEOFETCH_ROOT 缺省时会写入不可写的 `/app/runtime`；Dockerfile 已将默认运行数据位置设为镜像中有权限的 `/var/lib/geoinsight/geofetch`。

## 实际验证

| 项目 | 结果 |
| --- | --- |
| 前端单元测试 | 22 文件，94 项通过；含新增的消息编排、模板桥接、失败恢复测试 |
| 后端/API/PostGIS 测试 | 92 项通过；包含用户模型、智能体循环、任务归属和种子完整性校验 |
| 前端类型检查与生产构建 | 通过 |
| Cesium / MapLibre 生产资源验证 | 通过 |
| 公开 OpenAPI 对比 | 与重构前运行实例的完整定义一致 |
| 无开发目录的独立副本 | 前后端 Docker 构建通过；不复制本地凭据、依赖目录或开发文件 |
| API 镜像启动 | 无源码挂载，真实 Uvicorn 进程启动，读取 OpenAPI 成功 |
| 产品 CLI | `geoemergency --help` 和 `python -m app.cli --help` 均通过 |
| Web 镜像 | Nginx 配置验证通过 |
| 文件迁移完整性 | 171 个删除/拆分的已跟踪旧路径均有目标文件，用户原有两处删除除外 |
| Compose 配置、脚本语法、差异空白检查 | 通过 |
| Playwright | 只验证配置与 3 条用例收集，没有执行浏览器端到端流程 |

独立性检查关闭约 400 MB 默认种子的网络下载，未重发 Release 或改动种子清单。种子下载脚本仅移动位置，完整性/安全解包校验由后端测试覆盖。本轮未用真实大模型服务重跑对话，模型响应测试使用模拟服务。没有重启原本运行的产品实例。

日志位于本地 `files_for_dev/verification/`（不入 Git）；独立副本、临时验证镜像和测试数据库已清理。已有依赖弃用提示、测试栅格无坐标参考提示及 Cesium 大包提示不影响本轮验证结果。

## 后续复查

修复旧文档遗留的测试命令及一处相对链接。独立性检查改为保留软链接并拒绝指向副本外部或被排除文件的链接，避免复制时展开链接掩盖反向依赖；4 项开发工具回归测试通过。产品无开发目录的镜像构建、API 启动、完整 OpenAPI 对比和 CLI 检查再次通过，日志为 `verification/product-boundary-followup.log`。本次未修改业务逻辑，未重跑此前已通过的 94 项前端和 92 项后端业务测试。
