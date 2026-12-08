# GeoToolsGuide — 开发智能体地理计算选型指南

> 核查日期：2026-12-08。适用项目：Geo-emergency Mapping。
> 本文面向开发智能体：用于定位已有实现、选择计算引擎和制定验收条件。
> 依据当前本地产品源码编写，不代表 GitHub 远端版本或运行中服务已同步。
> 本次只编写指南，没有新增业务能力、修改依赖或执行模型调用。

## 1. 开发边界与基本结论

先阅读 [开发文件边界](AGENTS.md)。本文及新增测试、计划、验证记录均放在 `files_for_dev/`；产品运行不能依赖这个目录。平台 Agent 产品代码分别位于 `backend/app/agent/`、`frontend/src/agent/`，通用 GIS 业务留在现有业务模块。

本项目建议沿用以下分工；其中多数已落实：

| 工具/引擎 | 应承担的职责 | 不应据此作出的推论 |
|---|---|---|
| Turf.js | 浏览器已有少量几何的即时交互计算 | 临时结果不代表完整数据集；Turf 不替代服务端校验 |
| PostGIS | 库内空间检索、全层统计、叠加与融合、WGS84 椭球量算 | 存有道路不等于已实现通行路线规划 |
| GeoPandas + Shapely | Python 矢量读取、清洗、坐标转换、几何与属性处理 | 需要保存不等于必须经过 GeoPandas |
| Rasterio + NumPy | 栅格窗口读取、掩膜、波段运算、栅格统计 | 分块读取不自动保证所有中间结果都恒定内存 |
| GDAL/OGR | 数据格式、重投影、拼接、裁剪及底层矢量/栅格 I/O | 所有复杂算法都应调用 GDAL |
| PyProj / PROJ | CRS 转换、椭球量算辅助 | 设置 CRS 标签不等于转换坐标 |
| MapLibre GL JS / CesiumJS | 二维/三维渲染、拾取、镜头和屏幕交互 | 渲染引擎不负责全库分析或业务结果正确性 |
| PostGIS + 文件存储 | 业务矢量、元数据、任务和大型文件的持久化 | 计算引擎与存储介质不必一一绑定 |

**决策优先级：数据位置 → 数据是否完整 → 计算类型/精度 → 规模与耗时 → 是否保存。**

同一个业务功能可组合引擎。例如：Turf 预览圆形范围 → PostGIS 查询范围内全部设施 → Rasterio 估算人口 → PostGIS/文件存储保存成果。

## 2. 当前版本事实

- 前端已使用 **MapLibre**，不要按早期 Leaflet 版本新增代码。
- Turf 已按模块安装，声明范围为 `^7.4.0`：area、bbox、boolean-valid、circle、distance、helpers、kinks、length、point-on-feature。精确解析版本以 lock 文件为准。
- 浏览器轻量 GIS 的统一入口为 [interactionGis.ts](../frontend/src/interactionGis.ts)。
- 后端声明 GeoPandas、Shapely、Rasterio、GeoAlchemy2；PyProj、NumPy 等也被业务直接使用。新增直接依赖时应同步检查依赖声明和实际 Docker 安装所用锁文件。
- [Dockerfile](../backend/Dockerfile) 安装 `requirements.lock` 和 `requirements-models.lock` 后再以 `--no-deps` 安装产品包；只修改 pyproject 不一定会改变镜像依赖。
- 当前核心服务没有以 `osgeo.gdal` 或 GDAL CLI 作为统一执行入口；Rasterio、GeoPandas 的相关 I/O 已利用 GDAL 生态。不要把新增 GDAL 命令写成已存在能力。
- PostGIS 主服务分析的是矢量 geometry/geography；人口及遥感数据主要是磁盘栅格文件，不能宣称已采用 PostGIS Raster。
- 当前没有发现已实现的通用路网规划、最近邻、通用缓冲 API 或候选点评分流程。道路采集、圆形绘制和面积测量不能作为这些能力已交付的依据。

依赖依据：[frontend/package.json](../frontend/package.json)、[backend/pyproject.toml](../backend/pyproject.toml)。历史说明可参阅 [GIS 计算职责划分](docs/gis-execution.md)，其中测试数字属于历史记录，不是本文重新运行的结果。

## 3. 已有功能与 GeoTools 映射

“已有”表示定位到产品实现，不表示本次重新验收通过。“建议”表示后续开发方式。

| 已有功能 | 当前实现/入口 | 使用哪些 GeoTools | 开发要求 |
|---|---|---|---|
| 两点距离、折线长度即时测量 | `interactionGis.measureInteraction` | Turf length | 返回米；标明球面估算；不请求后端 |
| 绘制多边形即时面积 | 同上 | Turf area + boolean-valid + kinks | 拒绝自交、退化和超限输入；返回平方米 |
| 圆形选区生成 | `interactionGis.circleCoordinates`、`mapInteractions.ts` | Turf distance + circle | 根据半径生成球面圆环；当前默认 96 段 |
| 临时图层包围盒 | `interactionGis.interactionBounds`、`vectorLayers.ts` | Turf bbox | 根据实际坐标重算，不能信任过期 bbox 元数据 |
| 凹面等要素标注落点 | `interactionGis.interactionAnchor`、`mapLibreData.ts` | Turf point-on-feature | 要素上的代表点不等于真实地点、质心或入口 |
| 点/线/曲线/手绘/文字、箭头编辑 | `drawing.ts`、`symbolEditing.ts`、二维/三维工具 | TypeScript 几何组装 + MapLibre/Cesium | 屏幕箭头与控制点保留渲染侧逻辑，不必强行改成 Turf |
| 三维尺、拾取和模型放置 | `mapTools3D.ts`、`Map3D.vue` | Cesium 坐标、拾取和场景 API | 不把尺子显示效果称为贴地路线或真实地形量算 |
| 正式两点大地线距离/面面积 | `POST /api/tools/measure` | PostGIS geography，ST_Distance/ST_Area | WGS84 椭球；原始坐标精度仍受数据质量限制 |
| 名称、类别、数据集、视口 POI 查询 | `GET /api/pois`、`gis/queries.py` | SQLAlchemy + PostGIS ST_Intersects | 数据库筛选与分页；返回 total 不等于本页数量 |
| 多边形范围 POI 查询 | `POST /api/analysis/within` | PostGIS ST_Covers | 保留包含边界点的语义；不要用当前屏幕点集代替 |
| 图层按视口加载、裁剪和简化 | `services/layer_index.py` | GiST、ST_Intersects、ST_Intersection、ST_SimplifyPreserveTopology | 仅为传输和显示优化；简化结果不得作正式统计输入 |
| 全范围多图层计数和面覆盖统计 | `POST /api/tools/range-analysis` | PostGIS 融合、相交、完全包含、裁剪和面积 | 使用原始全层数据；相交数与完全包含数分开 |
| 行政区树、选区、多级范围合并 | `administrative.py`、`layer_index.administrative_area` | Python 元数据 + PyProj/Shapely + PostGIS | 正式范围沿用数据库索引与融合；保留完整裁剪边界 |
| 人口估算 | `disaster.population_in_geometry` | Rasterio 窗口读取 + NumPy + Shapely | 人数/像元；边界覆盖比例加权；返回覆盖率和方法 |
| 水灾候选区筛查 | `POST /api/tools/disaster` | Rasterio + NumPy NDWI + PostGIS | 区分单景水体与扣除灾前水体后的候选区 |
| 火灾候选区筛查 | 同上 | Rasterio + NumPy NBR/dNBR + PostGIS | 波段和阈值明确；不宣称真实火线或蔓延模拟 |
| 地震相关影像变化筛查 | 同上 | Rasterio 对齐 + NumPy 相对辐射变化 + PostGIS | 需要灾前影像；不等同于建筑震损鉴定 |
| 栅格预览 | `workspace.make_raster_preview` | Rasterio WarpedVRT / 重采样 | 预览分辨率不等于分析分辨率，禁止在预览 PNG 上反推统计 |
| GeoJSON/CSV POI 导入 | `services/importer.py` | Pydantic + SQLAlchemy/GeoAlchemy2 | 简单点导入不必绕行 GeoPandas |
| 通用矢量导入、范围和绘制图层保存 | `api/workspace.py` | Shapely 校验 + PostgreSQL/空间索引 | 保存与计算分离；保留事务和来源记录 |
| DEM、人口、道路、水系、土地覆盖等采集 | `backend/geofetch/providers/` | GeoPandas、Rasterio、Shapely、osmium，按源适配 | 复用已有提供器与 worker；网络获取不属于 Turf |
| 大型线式 GeoJSON 缓存筛选 | `geofetch/spatial.py` | SQLite R-tree + 文件偏移 | 这是本地采集缓存索引，不能替代业务 PostGIS |
| 属性表表达式与当前结果分类图 | `expression.ts`、`ResultChart.vue` | 受限 TS 解析器、ECharts | 非空间条件无需 GIS 库；统计需注明数据覆盖范围 |
| 新闻/实况地名定位 | `locations.py`、`news.py` | 地名规则 + Shapely STRtree/行政范围 | 标记精确坐标、行政代表点与视图回退的区别 |
| 火灾示意模板、专题图导出 | `agent/templates/fireTemplates.ts`、`thematic.ts` 等 | MapLibre/Cesium 拾取与渲染、Canvas/导出工具 | 模板仅为示意；使用实际渲染成果，不让模型编造地理分析 |

以上入口为当前文件或函数名。开发前仍需读取对应 API 请求模型、图层 ID 转换和权限约束，不能从表格自行猜测参数。

## 4. Turf.js：浏览器即时 GIS 的使用约定

统一从 `frontend/src/interactionGis.ts` 扩展可复用纯函数，二维 MapLibre 和三维 Cesium 共用，避免分别实现两套量算公式。

### 4.1 已有参数与限制

- WGS84 二维坐标 `[longitude, latitude]`；长度单位米，面积单位平方米，显示层再转换。
- `measureInteraction` 接受最多 1000 个顶点，校验有限数值、坐标范围；面积校验自交和退化，闭合时不修改调用方原数组。
- 距离允许折线，面积接口当前接收一个外环点列，不能假称已支持带孔/多面交互面积。
- 结果含 `engine: "turf"`、`approximate: true`、`method`；这些元数据不能在前端展示或 Agent 摘要中丢失。
- 圆环段数限制在 8–256；归一化经度不代表所有下游模块已支持跨日期变更线多边形。
- 自由手绘采样上限为 8000 点，与 1000 点交互量算预算不同，超预算时不能静默截断后计算。
- `interactionBounds` 只保证几何包围盒，不保证日期变更线附近是最小包围区间。

### 4.2 可新增但尚未交付的能力

| 需求 | 可选 Turf 模块 | 是否应在前端执行 |
|---|---|---|
| 小量临时点落区高亮 | boolean-point-in-polygon | 可；须明确边界是否包含 |
| 临时点/线缓冲预览 | buffer | 可；大范围/复杂几何应转后端 |
| 少量临时面交、并、差 | intersect / union / difference | 可；需要新增依赖、预算和拓扑测试 |
| 简化绘图预览 | simplify | 可；保留原始几何，不能反写成正式统计源 |
| 在已加载点集中找最近点 | nearest-point | 可；必须说明仅限已加载集合，不能称全库最近设施 |

这些包未列入当前直接依赖，不能直接假定可用。按模块引入并核对所选版本 API。热点运算先限制顶点与数量，再视实测决定是否使用 Web Worker；当前不能宣称已有 Worker GIS 调度器。

Turf 以 GeoJSON 为输入，浏览器使用与模块化安装方式见 [官方入门](https://turfjs.org/docs/getting-started)。

## 5. PostGIS：完整数据与正式矢量计算

优先复用 [gis/queries.py](../backend/app/gis/queries.py)、[gis/operations.py](../backend/app/gis/operations.py)、[services/layer_index.py](../backend/app/services/layer_index.py) 和 [services/range_analysis.py](../backend/app/services/range_analysis.py)。

### 5.1 当前计算语义

- POI 存放在 `pois`；可查询的通用要素索引位于 `LayerFeature`。图层 payload/元数据与索引职责不同，不应不加区分另建数据副本。
- 范围统计先融合范围；对每个目标统计 ST_Intersects 相交数和 ST_Covers 完全包含数。
- 面积对相交面进行裁剪和去重融合后计算，重叠面不能重复加面积；点、线接触产生的面面积为零。
- 几何叠加在 geometry 上进行，面积再转 geography 以 `ST_Area(..., true)` 计算；“椭球面积”不等于所有拓扑运算都在球面完成。
- 显示端收到的视口裁剪/简化几何不作为全层分析输入；服务端只把最终统计和人口掩膜必要的最终范围传出数据库。
- 有效空结果返回零或明确空集合；缺少数据、无效范围与无覆盖不能统一伪装为零。

### 5.2 后续 POI/道路能力的选型

| 后续需求 | 推荐实现 | 必要条件 |
|---|---|---|
| 指定半径设施查询 | ST_DWithin(geography) | 米制参数、范围限制及匹配表达式的空间索引 |
| 全库最近 N 个设施 | PostGIS 空间索引候选检索 + 明确距离定义 | 不把球面 KNN 顺序直接当作严格椭球排序；保证所需排序语义 |
| 真正的缓冲面输出 | ST_Buffer(geography) 或合适投影 | 单位、分段误差、覆盖范围和几何合法性校验 |
| 道路与灾害范围相交、道路长度统计 | PostGIS | 原始道路数据及明确的长度计算坐标系 |
| 道路通行路线 | PostGIS + pgRouting 或专用路由引擎 | 连通拓扑、节点吸附、方向、成本、禁行规则 |
| 候选点评分 | PostGIS 计算指标 + Python 加权评分 | 指标定义、缺失值、正负向、归一化、权重和可复现解释 |

`ST_DWithin` 的 geography 参数以米计量，包含可利用空间索引的包围盒筛选；需要确保索引与查询表达式匹配。仅有 geometry 的 GiST 索引，不保证 `geom::geography` 查询能直接复用它。见 [ST_DWithin 文档](https://postgis.net/docs/ST_DWithin.html)。

只判断半径内对象，不必先构建缓冲面再相交；需要显示缓冲面时再生成几何。路线规划目前属于扩展项，不能把直线距离、疏散箭头或道路下载称为导航结果。

## 6. GeoPandas、Shapely、PyProj：后端矢量处理

GeoPandas 适合文件与表格式空间 ETL：读取矢量、字段标准化、类别映射、坐标转换、空间连接和有界批处理。已有 geofetch 提供器使用 GeoPandas 读取选区并转换 CRS；行政边界及轻量几何逻辑也使用 Shapely/PyProj。

开发原则：

1. 简单 GeoJSON 校验继续用现有 Shapely/请求模型，不为“保存”而额外创建 GeoDataFrame。
2. 数据已在 PostGIS 且任务是筛选/汇总/叠加时，优先下推数据库，避免全表拉到 Python。
3. GeoPandas 处理完成可以直接返回临时结果，也可以写库或导出；持久化由业务明确决定。
4. 大型矢量文件先做范围/字段过滤或批量读取，不默认整文件装入内存。
5. Shapely/GeoPandas 平面 distance/area/buffer 不在 EPSG:4326 上直接解释为米。
6. `set_crs` 标记数据原有 CRS；`to_crs` 转换坐标。业务量算不要默认 EPSG:3857 就具有足够精度。
7. 当前 landuse 提供器有 EPSG:3857 面积输出，不能拿这类提供器辅助指标替换正式 PostGIS 椭球面积；需要比较时明确方法差异。
8. PyProj 被直接调用时，应检查直接依赖与锁文件是否显式覆盖；不要依赖偶然的传递安装。

GeoPandas 的矢量 I/O 可通过 Pyogrio/Fiona 调用 GDAL/OGR，二者并非互斥的选型。见 [GeoPandas I/O 文档](https://geopandas.org/en/stable/docs/user_guide/io.html)。

## 7. Rasterio / GDAL：栅格、重型文件与混合计算

### 7.1 人口估算

当前 `population_in_geometry` 将 WGS84 范围转换到栅格 CRS，定位相交窗口，以 256×256 块读取。完整内部像元求和，边界像元按覆盖比例分配人口，返回 `population_coverage` 与方法说明。

- 当前假定数据为人数/像元。人口密度栅格需额外面积换算，不能直接求和。
- 边界按覆盖比例计算意味着假设像元内人口均匀分布；结果属于估算。
- NoData、负值和非有限数值不当作有效人口；覆盖率不应从最终回答省略。
- 受窗口预算限制，并非对任意大区域无限制运行。

### 7.2 灾害筛查

当前链路：

```text
影像与灾前参考 → Rasterio 窗口读取/网格对齐
→ NumPy NDWI、NBR/dNBR 或辐射变化阈值
→ Rasterio shapes 将候选像元矢量化
→ PostGIS 修复、提取面、融合、椭球面积
→ Rasterio 人口估算 → 保存候选区域图层
```

源码预算：最多 6,000,000 窗口像元、最多 5000 个候选面碎片。超过时明确拒绝并提示缩小范围。结果保留 `screening_only`、`synthetic`、阈值及方法；不把筛查称为真实灾情确认。

### 7.3 GDAL 扩展的使用条件

裁剪、重投影、重采样、拼接、概览、栅格化、矢量化可以选 Rasterio 或明确安装后的 GDAL 工具。现有 Python 业务优先复用 Rasterio；只有需要特定工具流程、驱动或大文件能力时再引入显式 GDAL CLI。

- 先核对运行镜像中实际 GDAL 版本、驱动和可执行程序。装有 Rasterio 不等于存在 `gdalwarp`。
- 禁止让模型传任意命令、路径或 SQL；固定工具入口、允许参数、输入资产 ID 和受控成果目录。
- 对长期任务沿用任务状态、超时、取消与成果登记，按任务/用户隔离文件。
- `geofetch.processing.crop_raster` 按窗口流式写盘；同文件的 `mask` 和 `merge` 仍可能分配完整输出数组。不要把所有函数统称为恒定内存流式处理。
- 波段计算需核对 NoData、CRS、分辨率、网格对齐和重采样方式；不能把预览图或强制降采样成果当原分辨率分析结果。
- 水文、火势蔓延、复杂网络和优化模型按相应算法另行设计；GDAL负责其中的 I/O 和转换环节。

参考：[GDAL 工具目录](https://gdal.org/en/stable/programs/)、[Rasterio 窗口读写](https://rasterio.readthedocs.io/en/stable/topics/windowed-rw.html)。不要仅按最新版文档推断当前镜像支持的命令。

## 8. 持久化与展示必须分开

| 结果 | 推荐保存位置/方式 |
|---|---|
| 即时测量与交互预览 | 浏览器状态；用户未要求保存时不入库 |
| Agent 模板临时图层 | 沿用现有 Agent 临时图层约束，不调用持久化绘制接口 |
| 用户明确保存的范围/绘图/矢量 | 现有 WorkspaceData/POI 与空间索引流程 |
| 大型遥感、人口栅格与采集文件 | 受控文件存储，数据库记录资产元数据 |
| 分析候选区域 | 现有事务和图层登记，保存方法、输入来源和参数 |
| 专题图图片 | 现有成果文件与 artifact 访问机制 |

“仅前端显示”也可能需要后端计算；“需要保存”也可能仅需校验后入库。不要用保存意图覆盖精度与计算位置的判断。

MapLibre 与 Cesium 负责实际画面、坐标拾取和样式；Canvas/导出工具负责版面。Turf/GDAL 不替代这些渲染职责。模板箭头、标题和示意线不是模型计算出的真实救援路线。

## 9. 向平台 Agent 暴露 GeoTools

### 9.1 当前已有调用路径

- Agent 编排：[backend/app/agent/loop.py](../backend/app/agent/loop.py)。
- 工具桥接：[backend/app/agent/cli_tools.py](../backend/app/agent/cli_tools.py) 与 [backend/app/cli.py](../backend/app/cli.py)。
- 浏览器动作目录：[backend/app/agent/platform.py](../backend/app/agent/platform.py)。
- 浏览器任务执行：[frontend/src/agent/platformBridge.ts](../frontend/src/agent/platformBridge.ts) 和 [frontend/src/App.vue](../frontend/src/App.vue)。

业务 API 用动态 OpenAPI operation-id；不要在指南之外猜造一个尚未注册的工具名。先查询 catalog/schema，再调用。保留 CLI 的允许操作检查，不通过增加通用 SQL/Shell 工具绕过业务约束。

现有 `map.measure` 示例参数：

```json
{
  "operation": "map.measure",
  "arguments": {
    "kind": "distance",
    "coordinates": [[114.30, 30.58], [114.31, 30.58]],
    "precision": "postgis"
  }
}
```

它是传给 `platform_tool` 的参数对象：提供坐标且指定 `precision: "postgis"` 时调用正式测量 API；省略 precision 时使用 Turf；缺少坐标则启动交互测量，返回 `awaiting_user`。同一任务也可以直接经允许的业务 operation-id 调用测量 API；应优先选不依赖浏览器的路径。

注意：Turf 长度函数支持多点折线，但当前服务端距离 API **只接受恰好两个点**。不能把多点原样转发后宣称已支持椭球折线长度，应新增明确实现或告知限制。

### 9.2 统一结果约定（新增工具建议，并非所有现有接口都已实现）

```json
{
  "status": "completed",
  "engine": "postgis",
  "method": "WGS84 spheroid area",
  "unit": "m2",
  "approximate": false,
  "scope": "full_source",
  "input_layer_ids": [],
  "warnings": [],
  "result": {}
}
```

至少明确：实际执行引擎、算法、单位、数据范围、近似性、输入引用、警告与结果。异步任务另有 task_id/status；文件成果沿用 artifact。完成、等待用户、排队、运行、失败应能区分。不要把缺少 error 字段当成任务已完成。

`approximate: false` 只表示当前正式算法口径，不承诺源数据无误差或满足测绘认证。最终回答应保留“估算”“候选筛查”“模拟”“覆盖不足”等实际限定。

## 10. 开发前的选择流程

1. 已有接口能解决吗？先复用并核对权限、参数和数据覆盖范围。
2. 只是镜头、样式、箭头或弹窗？留在 MapLibre/Cesium/TypeScript 渲染交互层。
3. 只涉及少量已知几何、要求立即反馈？使用 interactionGis/Turf，返回明确估算口径。
4. 需要完整数据库、正式范围统计或跨图层关系？使用 PostGIS。
5. 是文件式矢量清洗或有界 Python 分析？使用 GeoPandas/Shapely/PyProj。
6. 是栅格、波段或大型文件处理？使用 Rasterio/NumPy，必要时 GDAL。
7. 同时包含矢量和栅格？在引擎间传最终掩膜、统计或资产引用，避免传整个数据集。
8. 最后决定是否保存，并复用现有元数据、权限、事务、任务和成果机制。

## 11. 验收要求与代码阅读清单

本文为文档变更。本次核对了依赖、代码入口和现有测试文件，没有重新运行以下测试；历史测试记录不得转写为本次通过。

| 修改类型 | 应验证的行为 | 已有测试入口 |
|---|---|---|
| Turf 即时交互 | 米/平方米基准、输入不变、自交/退化/非有限输入、顶点预算、圆形与凹面落点 | [interactionGis.test.ts](frontend/tests/interactionGis.test.ts) |
| 正式量算与融合 | 两点椭球距离、孔洞、重叠去重、空结果、边界 | [test_gis_execution.py](backend/tests/test_gis_execution.py) |
| 全层统计 | 数据量大于显示预算仍完整计数、范围与图层类型错误 | [test_range_analysis.py](backend/tests/test_range_analysis.py)、test_gis_execution.py |
| 人口与遥感 | NoData、边界分数覆盖、波段/参考网格、无重叠、超预算、仅筛查语义 | [test_external_disaster.py](backend/tests/test_external_disaster.py) |
| 视口传输优化 | 裁剪/简化不改变正式统计源、范围变化后的请求与预算 | [test_viewport.py](backend/tests/test_viewport.py)、[viewport.test.ts](frontend/tests/viewport.test.ts) |
| Agent/CLI 暴露 | schema、白名单、等待/失败/完成区分、权限与真实成果 | [test_tool_registry.py](backend/tests/test_tool_registry.py)、backend/app/agent 与 CLI |

补充验收原则：

- Turf 与 PostGIS 使用不同模型时，分别验证各自基准，不要求数字完全相等；比较须说明算法和误差容许值。
- 不把高纬、跨日期变更线或多环支持从某个库的能力推断为整个产品已支持；逐个接口检查。
- 性能预算用代表性数据实测；没有记录的耗时、吞吐、准确率不写成项目指标。
- 测试、截图、日志和临时验证副本只放 `files_for_dev/`。产品代码不得反向导入本文或本目录任何文件。
- 新功能需要运行相应测试与构建；产品依赖或部署有变动时，按 AGENTS.md 在不含开发包的干净产品副本上验证独立性。本次未修改这些内容，未重跑产品构建或独立性验收。

## 12. 维护本指南

新增 GeoTools 后同步更新功能映射中的“已有/建议”状态、代码入口、实际引擎、数据/精度限制和验收用例。新增路线、缓冲、重型算法时，先交付真实业务实现，再把它标记为已有能力；不以模型提示词、绘图示意或工具目录名称代替实现。


## 13. 2026-12-08 改造验收补充

人口估算现已采用 Shapely 2 批量边界求交、完整块直接汇总、不相交块跳过读取与块内几何裁剪；仍保留覆盖率、边界分数权重和像元预算。旋转栅格改为实际仿射四角构面。NumPy/PyProj 已显式列入直接依赖，锁定版本未变。Turf/PostGIS 的既有职责不变，前文未来扩展项仍不是已交付功能。

本轮实际执行了 22 项部署、99 项后端、94 项前端测试及独立产品验证。四组配对性能测试结果、方法与限制见 [改造与性能实测](docs/geotools-performance-2026-12-08.md)，不得把人口统计函数的加速比例写成整个平台的加速比例。
