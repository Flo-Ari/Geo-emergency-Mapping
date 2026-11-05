省、市名称补充表来自 https://github.com/modood/Administrative-divisions-of-China 的 `dist/provinces.json`、`dist/cities.json`（2026-11-04 下载）；保留原 MIT 许可 `ADMIN_NAMES_LICENSE`。这些表仅提供行政代码对应的标签，几何和区县列表完全取自项目本地 `data/中国行政区划_区县/中国_县.geojson`，不代表最新官方行政区范围。

本地原始 CRS 为 EPSG:4490，服务转换为 EPSG:4326。忽略没有行政代码的七条境界线；34 个省级区域、2891 条区县面记录。全国、省、市范围由对应面要素合并；区和县属于同一级。台湾、香港、澳门和直辖市标签作相应补充。地图使用拓扑保持简化边界，获取裁剪始终使用完整边界。
