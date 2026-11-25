# 2026-11-25 运行数据目录整理

用户要求下载缓存、处理成果等归入项目 data。采用宿主机 `data/geofetch` → 容器 `/data/geofetch` 绑定，不再使用隐藏的 geofetchdata 命名卷存放新增运行文件。数据库 pgdata 不变。

省市名称、模拟模型及许可证从 backend/app/data 改名为 backend/app/reference_data，并更新读取位置和 setuptools 包资源。app/storage.py 统一参考数据和可写数据路径，包含外部影像、用户专题图及模型密钥。

提供 deploy/manage.py migrate-data：检测当前项目旧卷，暂停原 API，复制并 SHA256 校验，保留源卷；拒绝覆盖目标用户数据，失败时恢复之前运行的 API。新镜像保留旧绝对路径软链接，历史任务 metadata 不需要改写。start 在发现未迁移旧卷时阻止空目录启动。

实际验证：
- 19 项部署、迁移、产品边界单元测试通过，包括密钥权限、结果保留、重复迁移、拒绝覆盖、失败恢复、旧配置补齐及启动保护。
- Docker Compose 配置校验通过（不需要守护进程）。
- Python 源码语法检查通过。
- 后端 wheel 实际构建通过，确认包含 reference_data 和许可证，不包含旧 app/data。
- 干净产品源码包生成通过，不含开发目录、凭据和用户运行数据。

限制：本阶段 Docker 守护进程及 Desktop socket 均不可用，未迁移实际数据卷、未启动新 API、未执行本次路径变更后的容器集成测试。此前维护的 94 后端、94 前端测试属于此次路径变更前，不作为本次容器验收。原数据卷未删除或修改。旧安装包已归档至 artifacts/installers/previous-2026-11-24，当前仅重建产品源码归档；恢复 Docker 后需重建平台安装包及执行迁移。

2026-11-26 后续：Docker 已恢复，容器集成与独立构建验证已补齐；实际迁移受共享卷写入者阻止，详见 [当日维护记录](maintenance-2026-11-26.md)。
