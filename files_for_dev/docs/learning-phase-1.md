# 第一阶段：原理、阅读路径与面试准备

## 模块 A：数据与空间数据库

**原理**：关系表管理来源和业务属性，geometry 管理空间位置。SRID=4326 表示 WGS84，经度在前。GiST 储存几何包围盒以加速候选筛选；精确空间关系由 PostGIS 继续判断。把 geometry 输出为 GeoJSON，浏览器才能画出同一批对象。

**核心代码**：`backend/app/models/spatial.py`；`backend/alembic/versions/0001_initial.py`；`backend/app/services/importer.py`；`backend/app/schemas/spatial.py`。

**需独立掌握**：建表/外键/空间索引；解释 `geometry(Point,4326)`；SQLAlchemy 事务；Pydantic 校验；文件 SHA-256、唯一约束和 ON CONFLICT 的幂等逻辑。整批验证后写入，写入仍依赖数据库事务确保原子性。

**面试问题**：

1. geometry 和 geography 的单位有什么不同？为什么 WGS84 下不能把 ST_Distance(geometry) 当米？
2. 为什么经纬度范围合法仍不能证明数据是 WGS84？GCJ-02 如何影响叠加显示？
3. 两个用户同时导入同一文件，为什么“先查再插”不够？
4. 数据集和点位写入中途失败，怎样避免元数据有记录而点位缺一半？

**难点与处理**：首次集成发现 multipart 将数字字段传成字符串，Literal[4326] 拒绝合法表单；改为有上下界的整数校验，同时保留 JSON 请求的 Literal 限制。GeoJSON 严格要求闭合环，拒绝自相交；不静默修复几何，不偷偷猜测坐标系。

**生产改进**：角色授权、持久审计、导入任务状态、批量 ETL 和错误行报告、真实来源许可、备份恢复、数据库最小权限。当前服务角色兼任迁移，生产应拆分 migration/app 用户。

## 模块 B：确定性空间查询

**原理**：用户多边形经 Pydantic/Shapely 校验后，以参数绑定传入 `ST_GeomFromGeoJSON`，指定 SRID；`ST_Covers(region, geom)` 选出内部和边界点。多边形孔洞中的点不应返回。查询独立于 AI，也不依赖前端重新计算。

**核心代码**：`backend/app/gis/queries.py`；`backend/app/api/routes.py`；`files_for_dev/backend/tests/test_api.py`；`backend/app/main.py`。

**需独立掌握**：写出 ST_Covers 范围 SQL；对比 ST_Contains 的边界语义；参数化过滤；limit/offset 的稳定排序；statement_timeout；HTTP 422/504 与 request_id。

**面试问题**：

1. 为什么边界点在 ST_Contains 和 ST_Covers 下可能不同？
2. GiST 索引是否直接给出最终空间结果？执行计划中的 Filter 有何含义？
3. 为什么只有十几行的表可能走顺序扫描？
4. 为什么不让模型直接生成 SQL？结构化工具怎样复用这里的业务层？
5. 为什么 `total=1000`、当前 features=100 时，前端图表不能说是整个区域的类别统计？

**难点与处理**：用真实数据库测试孔洞和边界，避免用 mock“证明”空间关系；使用 `pg_sleep` + 局部 statement_timeout 触发真实查询取消，验证 504 错误；自动测试用独立数据库和外部回滚事务。

**生产改进**：请求体总量限制、用户级配额、连接池容量、查询取消、count 成本优化、游标分页。点位与 total 为两个 READ COMMITTED 查询，并发导入时可短暂不一致；有严格一致性要求时采用合适的事务隔离级别。

## 模块 C：WebGIS 与联调

**原理**：Leaflet 使用 `[纬度,经度]`，GeoJSON 使用 `[经度,纬度]`，必须在绘图入口正确转换。中央地图、结果表和分类图都来自同一份后端响应。图层开关只控制显示，不改变数据库结果。Nginx 代理 `/api` 保持同源，无需放开任意 CORS。

**核心代码**：`frontend/src/components/MapView.vue`；`frontend/src/App.vue`；`frontend/src/composables/useWorkbench.ts`；`frontend/src/api/client.ts`；`frontend/src/geometry.ts`；`files_for_dev/frontend/tests/e2e/workbench.spec.ts`。

**需独立掌握**：Vue ref 与 watch；组件 props/emit；GeoJSON 契约；生命周期清理地图和图表；异步加载/错误状态；浏览器网络面板查真实请求；避免弹窗 HTML 注入。

**面试问题**：

1. 为什么图层“消失”可能是经纬顺序写反？
2. 前端绘制多边形后，谁负责验证合法性，谁负责计算结果？
3. 如何证明前端没有用静态数组伪装 API 结果？
4. Leaflet 弹窗显示导入名称时怎样避免脚本注入？

**难点与处理**：弹窗使用 DOM textContent；多边形闭合时不修改原顶点数组；统计图明确标记“当前页”；浏览器测试与 Vitest 单元测试分开执行。

**生产改进**：大量点聚合/矢量瓦片、可配置底图、移动端分析面板、更全面的无障碍交互、筛选条件与已展示结果的状态区分，以及导入进度。

## 当前可如实使用的简历描述

独立搭建 GeoInsight 地理空间分析平台第一阶段，采用 Vue 3、FastAPI、SQLAlchemy 2 与 PostGIS；实现 WGS84 POI 数据校验与幂等导入、GiST 空间索引、参数化筛选和多边形范围查询，通过 GeoJSON 联动地图、结果表格与分类图；构建真实 PostGIS 集成测试及 Docker Compose 运行环境。

不要写“已实现大模型 Agent/选址推荐/高并发性能提升”，这些尚未完成。测试数量和执行结果以 verification.md 的真实记录为准。
