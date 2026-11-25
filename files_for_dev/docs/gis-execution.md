# GIS 计算职责划分（2026-11-17）

## 前端：Turf.js 即时交互

`frontend/src/interactionGis.ts` 是浏览器轻量 GIS 入口，按模块导入 Turf，不加载全量 Turf 包。

- 距离、折线长度与面积测量直接在浏览器完成，无须请求测量 API；结果标注为 Turf.js 球面估算，基础单位为米、平方米。
- 圆形范围的半径与顶点使用 Turf 大圆距离和 circle；二维 MapLibre 与三维 Cesium 共用范围生成逻辑。
- 临时图层包围盒、要素落点使用 Turf bbox / pointOnFeature；后者确保落点在凹多边形要素上。
- 交互测量最多 1000 个顶点，检查有限 WGS84 坐标、自交和退化范围；保持原始输入不变。实时绘制仍由 frameQueue 按帧合并。
- 前端不能以已加载的视口样本推算全图层计数、面积或人口；这些任务始终走服务端。

## 服务端：PostGIS 原始数据分析

- `range_analysis.py` 在一条 SQL 中共享 MATERIALIZED 范围融合 CTE；每个目标图层通过 GiST 包围盒与 ST_Intersects 过滤，同时计算相交数、ST_Covers 完全包含数、裁剪并去重后的面面积。仅返回统计及人口统计必需的最终范围，不传回各目标的中间几何。
- 面积为 `ST_Area(geography, true)` 的 WGS84 椭球面积，线/点接触只计数、不产生面面积；重叠面先融合，洞保持为空。
- 行政区多选、父级范围、全国范围通过已索引的区县要素在 PostGIS 融合；获取数据与行政区选择接口共用这一路径，父子重复选择不会重复计算。
- `/api/tools/measure` 使用 PostGIS geography 的 ST_Distance / ST_Area 精算，返回 `engine=postgis, approximate=false`，供正式复核与 CLI 使用。
- 遥感候选区由 Rasterio 分窗读取和波段计算，候选面交由 PostGIS 修复、融合、计算面积，最后保存用户图层。人口统计保留 Rasterio/GDAL 的有界分窗和边界覆盖权重；不会把大型栅格发到 Turf 或主线程，也未把文件栅格误称为已入库的 PostGIS Raster。
- 保留既有查询超时、视口裁剪、请求取消与并发/要素数量预算。

## 工具调用

浏览器 `map.measure` 缺少坐标时启动交互测量；提供坐标时默认返回 Turf 即时估算。传 `precision: "postgis"` 可请求服务端椭球精算。CLI 直接调用 `/api/tools/measure` 也始终是 PostGIS 结果。Turf 球面值与 PostGIS 椭球值可能不同，不能混用为相同精度。

## 验证

- 前端 91 项测试：即时计算、球面基准、经度跨日期变更线、高纬度圆、自交/退化/超大输入拒绝、包围盒重算与凹面落点。
- 后端隔离库 92 项测试：原始全层计数、边界包含、重叠面积去重、孔洞、空范围、行政区 SQL 融合、灾害筛查、人口覆盖率及 PostGIS 精算；另以 6000 条新增点验证全层统计不受浏览器 2000 要素预算影响。
- 前端类型检查、生产构建、Cesium 与 MapLibre Worker 资源校验通过。

浏览器验收：MapLibre 两点测量显示 `8,216.95 米 · Turf.js 球面距离估算`；Cesium 三点面积显示 `21.25 平方千米 · Turf.js 球面面积估算`。API 访问日志确认这两次交互没有测量请求。部署后的 PostGIS 接口以 `[0,0]` 到 `[1,0]` 校验，返回 `111319.49079327 m`、`engine=postgis`、`approximate=false`。测试后已清除测量，未新增用户图层，恢复默认三维视图。

![Turf 浏览器即时测量](turf-interaction-measurement.png)
