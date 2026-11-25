# 开发资料与工具

本目录是 Codex 等开发智能体改造本项目所需资料的统一收纳位置，不是平台自身的智能体。整个目录可以移除；产品的安装、生产构建、数据库初始化、运行、CLI 和平台智能体不得依赖它。详细规则见 [AGENTS.md](AGENTS.md)。

## 目录

| 目录 | 用途 |
| --- | --- |
| `docs/` | 架构、计划、历史功能记录、验收文档及历史截图 |
| `skills/` | 开发技能；原 `.agents/skills` 已迁入此处 |
| `scripts/` | 测试、验证、示例导入、查询计划、种子打包及一次性维护脚本 |
| `backend/` | Python 测试及 pytest 配置 |
| `frontend/` | 前端测试、E2E 配置、生产资源验证脚本 |
| `tests/` | 开发工具自身的独立性验证回归测试 |
| `artifacts/` | 生成的种子包、截图、覆盖率与测试输出（不入 Git） |
| `verification/` | 本次验证日志、接口快照（不入 Git） |
| `cache/` | 开发缓存（不入 Git） |
| `editor/` | 原本地 IDE 状态归档（不入 Git） |
| `references/local/` | 用户提供的本地设计参考图（延续原来的不入 Git 策略） |

原根目录 `scripts/build.py`、`scripts/init-env.py` 是产品部署入口，已迁至 `deploy/`；后端种子下载脚本迁至 `backend/app/bootstrap/download_seed.py`。生产 Docker 不再复制测试，生产 Compose 不再定义测试服务。

原 `.agents` 的点号是 Linux/Unix 的隐藏目录命名约定，不表示 Python 模块或平台智能体。迁移后不在产品目录保留指向开发目录的软链接。需要使用项目技能时，显式读取 `files_for_dev/skills/<技能名>/SKILL.md`；新位置不会被当成原 `.agents/skills` 自动发现目录。

## 验证入口

以下命令在项目根目录运行，需要 Docker Compose、Node 22+、npm；先在 `frontend` 安装锁定依赖。

```bash
npm --prefix frontend ci
bash files_for_dev/scripts/test.sh

# 可单独运行：
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s files_for_dev/tests -v
node files_for_dev/scripts/frontend.mjs test
npm --prefix frontend run build
node files_for_dev/scripts/frontend.mjs assets
docker compose --env-file .env -f files_for_dev/docker-compose.test.yml run --build --rm test
docker compose --env-file .env -f files_for_dev/docker-compose.test.yml down
python3 files_for_dev/scripts/verify-product-boundary.py
```

后端使用独立 Compose 项目和临时 `geoinsight_test` 数据库，不接触业务数据卷。前端测试入口会在本目录内建立 `frontend/node_modules` 链接，复用产品的锁定依赖；该链接单向指向产品，删除本目录不会影响依赖安装。E2E 通过 `node files_for_dev/scripts/frontend.mjs e2e` 启动，默认目标为 8088；历史 E2E 用例需专用样例环境，不应对用户业务实例运行。

`verify-product-boundary.py` 在临时副本中排除整个开发目录和本地凭据，保留并检查软链接，拒绝指向副本外部或已排除文件的链接，再构建前后端镜像并检查后端导入及 CLI；为避免重复下载 400 MB 种子，独立性验证关闭种子下载，种子完整性校验另由后端测试覆盖。临时副本自动清理，正常实例不重启。

发布默认种子使用 `python3 files_for_dev/scripts/build-seed.py --population <人口栅格路径>`，输出位于 `artifacts/seeds/`；此操作会更新产品 `backend/seed-manifest.json`，应与对应 Release 附件一起审查和发布。

## 智能体设计入口

- 后端：[模块边界](docs/agent-module.md)、`backend/app/agent/`（相对项目根目录）。
- 前端：`frontend/src/agent/`，会话视图已从工作区外壳抽出，消息编排已从 `App.vue` 抽出。
- 历史资料：[原项目详细记录](docs/project-guide-history.md)；历史验收数字仅代表对应版本，当前结果见新验证记录。

本次整理与验证见 [目录分离验收](docs/development-separation-verification.md)，可复用要求见 [开发提示词](prompts/development-boundary.md)。

跨平台安装包与第三方工具接入见 [部署架构](docs/deployment-and-integrations.md)。`python3 files_for_dev/scripts/package-installers.py all` 生成 Windows Setup、deb、rpm 与 macOS 应用归档；需要相应打包工具，产物只写入 `artifacts/installers/`。删除开发包后，已安装的启动器及产品 Docker 构建仍可独立使用。
