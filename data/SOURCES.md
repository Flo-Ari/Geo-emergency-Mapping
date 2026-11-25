# 默认种子数据来源

- `poi/wuhan-demo.geojson`：项目自建 12 个合成设施点，CC0-1.0，不代表真实设施。
- `models/demo-models.geojson`、`models/landmark.gltf`：项目自建 6 个简化建筑和 1 个三维模型，均为模拟。
- `admin/中国_县.geojson`：用户提供的县级行政边界文件，CGCS2000，由服务端转换为 WGS84。界面名称“2026中国行政区划”是显示名称，不构成对边界数据年度、权威性或现势性的认证。
- `population/landscan-mosaic-2025-ambient_China.tif`：用户提供的 ORNL LandScan Mosaic 2025 ambient 中国区域人口数据；经纬度网格间距 0.0008333333333333334°，约 100 m。像元数值为人数，统计采用边界覆盖比例加权；不将 confidence、day、night 文件混入此种子包。
- 地形是 Esri World Elevation 远程服务，默认关闭；种子包不抓取或再发布该服务的瓦片。

种子附件发布至当前私有 GitHub 仓库，不更改仓库可见性。原始第三方数据的许可、署名及使用条件仍适用；本项目不将第三方数据重新授权为 CC0。SHA256 校验固定了构建输入。
