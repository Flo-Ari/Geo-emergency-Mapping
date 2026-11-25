# Geo-emergency Mapping · 灾害应急制图系统

基于 PostGIS 的灾害应急制图平台，提供 MapLibre 二维地图、Cesium 三维场景、图层导入与编辑、空间查询、基础数据获取、实况新闻、遥感灾害筛查及专题图导出。平台智能体支持用户模型配置、循环工具调用、CLI 操作与专题图成果返回。

## 启动

需要 Docker Compose、Python 3.10+；下载私有默认种子需要已登录的 GitHub CLI，或提供 `GITHUB_TOKEN` / `SEED_URL`。本机无需安装 Node 或数据库。

```bash
python3 deploy/manage.py start
# 已构建过镜像时：python3 deploy/manage.py --no-build start
# 停止：python3 deploy/manage.py stop
```

旧版本使用命名卷 `geofetchdata`：首次升级应先运行 `python3 deploy/manage.py migrate-data`，校验复制完成后再 `start`。原卷保留，未迁移时启动器会阻止使用空目录启动。

工作台：<http://localhost:8088>；接口说明：<http://localhost:8008/docs>；健康检查：<http://localhost:8008/api/health>。默认端口只绑定本机。Docker Desktop 用户可按需要设置 `DOCKER_CONTEXT=desktop-linux`。

Windows Setup、Debian、RPM 与 macOS 应用的安装、前置条件及配置位置见 [跨平台部署](deploy/README.md)。这些入口沿用 Docker 架构，安装包不自带 Docker/Python。

`deploy/build.py` 仅将种子下载凭据作为 BuildKit secret 传入构建，不写入镜像。后端构建依据 `backend/seed-manifest.json` 下载并校验种子；启动时自动运行数据库迁移及幂等初始化。`SEED_URL` 镜像文件必须通过同一校验。离线部署可使用已构建的镜像。

## 使用与数据

- 文件页管理默认、用户及第三方图层，支持导入、显示、排序、样式编辑与专题图导出。
- 工作区提供 POI 分析、范围统计、基础数据获取、事件动态、实况新闻及受灾区域分析。
- 顶部账户菜单管理模型 API 与登录信息。未配置模型时，确定性查询和地图工具仍可使用。
- 平台 CLI 保留 `geoemergency` 和 `python -m app.cli` 两个入口，例如 `docker compose exec api geoemergency --help`。智能体通过相同 CLI 的受限操作目录执行工具。
- 模型配置、用户身份及任务状态保存在数据库。备份应同时保留数据库卷与 `data/geofetch/`（包括模型密钥加密文件）；不要用 `docker compose down -v` 清理日常运行环境。
- 默认数据来源和许可见 [data/SOURCES.md](data/SOURCES.md)。合成点、建筑和三维模型均为演示数据。行政边界、人口栅格与其他来源数据各自适用其许可；平台不将灾害筛查结果当作经人工核实的灾情。

## 产品结构

```text
backend/app/agent/       平台智能体：模型接口、循环执行、工具桥接、浏览器任务
backend/app/cli.py       平台通用 CLI（同时供人和智能体使用）
backend/app/bootstrap/   生产构建所需的种子下载及校验
backend/app/reference_data/ 只读省市名称表、模拟模型及许可证
backend/app/storage.py   统一运行数据路径
backend/app/             GIS、API、业务服务、数据模型与初始化
backend/app/integrations/ 第三方工具登记与适配层
backend/geofetch/        基础地理数据获取引擎与隔离 worker
backend/alembic/         数据库迁移
frontend/src/agent/      会话组件、会话状态、消息编排、工具桥接与模板
frontend/src/           地图工作台与业务工具
data/                   默认产品数据及来源许可
data/geofetch_download/  数据获取工具的可选本地原始输入
data/geofetch/           缓存、成果、任务、专题图与模型加密密钥（不入 Git）
deploy/                 跨平台部署管理、初始化与系统启动入口
docker-compose.yml      产品服务与持久数据卷
files_for_dev/        可选开发资料；产品构建和运行不依赖此目录
```

开发文档、测试、技能、截图与开发脚本统一保存在 [files_for_dev](files_for_dev/README.md)。删除这个目录不影响产品安装、构建、启动、平台智能体或 CLI；开发验证资料随之移除。实际业务数据、默认种子、许可证、构建配置和数据库迁移必须保留在产品目录。

许可证：[Apache-2.0](LICENSE)。第三方依赖及数据遵循各自许可。
