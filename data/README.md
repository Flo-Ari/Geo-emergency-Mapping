# 数据与版本控制

仓库保留 `wuhan-demo.geojson` 和工作台行政区功能所需的 `中国行政区划_区县/中国_县.geojson`。

`wuhan-demo.geojson` 是项目自行构造的 12 个 WGS84 合成点：医院、学校、公园各 4 个。名称和位置不代表真实设施，仅用于验证 API、空间查询与地图联动；这份合成样例可按 CC0-1.0 使用。

区县边界使用本项目本地提供的 GeoJSON，原始 EPSG:4490；后端转换为 EPSG:4326。它不代表最新官方边界。行政标签补充表的来源与许可见 `backend/app/data/README.md`。

DEM、NDVI、不透水面、土壤、降水 NetCDF、水系原始数据、采集缓存及未完成下载保留在本机，已通过 `.gitignore` 排除。Git 克隆不会下载这些大型文件；需要对应数据的流程应按自己的数据来源与许可在本地配置。

可选土地覆盖/EULUC 源文件放入 `data/geofetch-sources/`，或者在 `.env` 设置 `GEOFETCH_SOURCES` 指向本地源目录。API 和数据库中的用户数据、模型密钥及运行时成果均不随源码上传。
