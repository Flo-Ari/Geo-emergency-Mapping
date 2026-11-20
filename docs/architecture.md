# MVP 架构与分阶段边界

## 当前工作目录检查

2026-11-02：`/home/casm/Projects/GeoinfoAgent` 只有需求文件 `prompt`；没有已有代码、依赖或 Git 仓库。保留原文件，初始化 Git main。宿主提供 Python 3.14 与 Docker，没有 Node/npm；开发验证用容器中的 Python 3.12 和 Node 22，避免修改宿主开发环境。

## 核心架构

```mermaid
flowchart LR
    U[用户] --> V[Vue 3 / Element Plus / MapLibre + Cesium / ECharts]
    V --> N[Nginx 同源 /api 代理]
    N --> F[FastAPI / Pydantic 参数校验]
    F --> S[业务服务 / SQLAlchemy 2 参数化查询]
    S --> P[(PostgreSQL 16 + PostGIS / GiST)]
    F --> L[请求 ID / 结构化日志]
    A[第三阶段：OpenAI 兼容 API / Ollama] -.工具调用.-> F
```

第一阶段数据流：文件上传 → 管理员认证 → UTF-8/格式/坐标校验 → 数据集和 POI 同事务入库 → GeoJSON 查询 → 地图及表格。范围查询为二维 `geometry` 拓扑判断，不产生距离数据；第二阶段距离与缓冲采用 geography 米制或合适的投影坐标系，绝不把角度当米。

单体 API 模块划分：

| 模块 | 责任 | 当前状态 |
|---|---|---|
| core | 环境配置、数据库会话、超时 | 已实现 |
| schemas | 请求响应模型、范围/坐标校验 | 第一阶段已实现 |
| models / alembic | 数据模型、迁移与索引 | 数据集与 POI 已实现 |
| services/importer | 有界上传、整批校验、幂等导入 | Point GeoJSON / CSV 已实现 |
| gis/queries | 可复用确定性空间业务函数 | 名称/类别/数据集/范围查询 |
| api | HTTP、鉴权、调用业务函数 | 第一阶段 API |
| agent | 结构化模型编排、工具日志 | 第三阶段规划，尚未创建假实现 |
| frontend | 全屏地图与悬浮 GIS 工作台 | 查询、绘图、导入、结果与图表 |

## 技术选型与取舍

- **MapLibre GL JS**：二维视图已迁移为 WebGL 引擎。按可视范围读取 GeoJSON，工作区每个图层使用独立原生数据源和 fill/line/symbol 图层，栅格使用 image source；保持用户图层顺序、样式、绘制、测量及地图弹窗。三维视图仍使用 Cesium。两个引擎通过统一的 256px XYZ 层级交换镜头位置，MapLibre 的 512px 层级在入口/出口转换，避免切换时比例跳变。
- **同步 SQLAlchemy Session + psycopg**：FastAPI 同步端点在线程池执行，模型和事务直观。单机 MVP 先避免混合异步事务复杂度。
- **GeoAlchemy2**：明确声明 `geometry(Point,4326)`；SQLAlchemy 安全构建查询，PostGIS 负责 `ST_Covers`。Shapely 仅做输入拓扑验证，未用本地模拟计算替代数据库查询。
- **数据库迁移提前**：虽第四阶段要求工程化完善，但第一阶段初始化表和索引就需要可重复的机制，因此直接采用 Alembic。
- **Compose 提前**：宿主缺少 Node、PostgreSQL，提前提供最小开发运行环境；这不代表第四阶段生产化已交付。
- **Kafka 后置**：用户要求保留 Kafka 技术方向。第一阶段都是短事务，同步完成即可；未来大型 ETL 可以引入 Kafka + 同一代码库的 worker + outbox、重试和幂等消费。当前不启动一个没有业务消费者的队列。
- **认证**：导入使用环境变量中的 Bearer 管理令牌，浏览器不持久化令牌。读 API 面向本地工作区。默认仅绑定 127.0.0.1；生产需用户身份与角色权限、TLS、网关限流与审计。
- **底图**：OSM 标准瓦片及署名；瓦片访问依赖网络，点位/范围结果独立于底图。批量离线下载和生产高流量须另行选择合规瓦片服务，不在本阶段实现。

## 数据库设计

| 表 | 关键字段 | 约束 / 索引 | 阶段 |
|---|---|---|---|
| datasets | id, name, source, checksum, srid, feature_count, imported_at | checksum 唯一；srid=4326；记录数>0 | 1 |
| pois | id, dataset_id, name, category, properties JSONB, geom | POINT/4326；合法非空经纬度；GiST(geom)；类别/外键 B-tree | 1 |
| roads | id, dataset_id, name, properties, geom(MultiLineString) | GiST；长度与来源 | 2 |
| regions | id, dataset_id, code, name, geom(MultiPolygon) | code 唯一；GiST | 2 |
| analysis_tasks | UUID, input, status, result, error, started_at, finished_at | 状态索引；结果大小与保留策略 | 3 |
| tool_executions | id, task_id, step, tool, validated_arguments, result_summary, duration_ms, error | task_id + step 唯一 | 3 |

道路/行政区扩展届时新增迁移与对应导入模型；第一阶段只承诺 POI，不提前用通用 geometry 表混合所有数据类型。

## 关键 API

| API | 请求/返回 | 阶段 |
|---|---|---|
| GET /api/health | 实际连接数据库并读取 PostGIS 版本 | 1 |
| GET /api/layers | datasets 元数据列表，含来源/SRID/时间/数量 | 1 |
| GET /api/pois | name/category/dataset_id/limit/offset → GeoJSON + total/truncated | 1 |
| POST /api/analysis/within | Polygon、srid、筛选分页 → GeoJSON | 1 |
| POST /api/admin/imports | Bearer、multipart file/name/source/srid → 数据集、duplicate | 1 |
| POST /api/analysis/buffer | 合法几何、距离米、目标类别 → 缓冲几何和对象 | 2 |
| POST /api/analysis/nearest | 坐标、数量、类型 → 椭球直线距离与对象 | 2 |
| POST /api/analysis/statistics | 区域/类别维度 → 汇总 | 2 |
| POST /api/analysis/intersection | 图层/几何 → 相交关系 | 2 |
| POST /api/analysis/site-selection | 候选点、指标、非负归一化权重 → 原始值/得分/排序 | 2 |
| POST /api/agent/query | 中文任务 → 意图、工具步骤、结果、GeoJSON、解释、警告 | 3 |
| GET /api/analysis/history/{id} | 已保存任务及工具执行记录 | 3 |

分页 `total` 是所有匹配点数量；`features` 是当前页；`truncated` 表示还有后续页。地图及前端分类图只表示当前页，不能假称为全区域统计。

## Agent 工具规划（尚未实现）

| 工具 | 参数要点 | 确定性实现 |
|---|---|---|
| search_pois | name/category/dataset_id/limit | 复用 query_pois |
| query_within_region | Polygon 或明确 region_id | 复用范围查询 |
| buffer_analysis | geometry + distance_m + filters | geography 缓冲及空间筛选 |
| find_nearest | point + n + category | KNN 候选筛选与 geography 精确距离 |
| spatial_statistics | region + group_by 白名单 | 空间谓词 + GROUP BY |
| evaluate_candidate_sites | candidates + weights + radius_m | 指标计算、正负向归一化、加权评分 |

工具 Pydantic 模型生成 JSON Schema。模型不能提供 SQL、表名或任意表达式。缺坐标/区域/半径时追问；限制单步条数、查询范围、数据库超时、任务总时间和工具步数。结果总结以工具数据为依据，第三阶段加入事实一致性检查及至少 20 道可重复评测题；当前不报告任何 Agent 成功率。

## GIS 执行层（2026-11-17）

前端即时几何交互使用模块化 Turf.js；原始图层空间相交、范围融合、去重面积与服务端椭球测量使用 PostGIS。遥感和人口栅格保留 Rasterio/GDAL 有界分窗，候选面融合与面积交回 PostGIS。职责、精度和工具调用约定见 [GIS 计算职责划分](gis-execution.md)。

## Java + Spring Boot 管理服务（2026-11-20）

新增 `management/`：Java 21 / Spring Boot 3.5。用户注册、登录、登出，外部资源目录及实况目录查询，平台浏览器任务生命周期与专题图成果访问由 Java 执行。原 Python API 是兼容入口，保持前端和 CLI 原路径与 OpenAPI 工具发现；`MANAGEMENT_URL` 控制转发。管理服务故障返回 503，不自动切回 Python 写库。

Python 继续负责模型配置加密、智能体调用和执行、GIS 文件接入、空间/遥感处理、数据获取及新闻采集。资源表由 Python 登记处理成果、Java 查询管理；平台任务表由 Java 管理生命周期，任务在浏览器或 Python 中执行。数据库结构变更统一使用 Alembic。会话 Cookie、密码格式和数据卷保持兼容。

详见 `management/README.md`，其中明确已迁移接口、保留在 Python 的模块和隔离联调步骤。
