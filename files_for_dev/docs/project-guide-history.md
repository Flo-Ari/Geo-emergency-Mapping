> 历史功能与验收记录；当前目录布局及开发命令以 ../README.md 为准。

# Geo-emergency Mapping · 灾害应急制图系统

基于 PostGIS 的灾害应急制图系统。支持真实 POI 导入、筛选、范围查询、专题图编辑导出、二维/三维场景、基础数据获取和可配置模型 API。未配置模型时也可完成确定性空间查询。

前端通过 `package-lock.json`、后端通过 `requirements.lock` 与 `requirements-models.lock` 固定已验证的依赖。

后续阶段按需求顺序推进：完整 GIS 分析 → AI Agent → 生产工程化。缓冲、最近邻、选址、服务端会话历史与 Kafka 尚未实现，不将占位 UI 当成已交付功能。

## 快速启动

需要 Docker Engine / Docker Desktop、Docker Compose、Python 3 和已登录的 GitHub CLI（私有种子下载）。不要求宿主安装 Node、PostgreSQL 或 Python 依赖。

```bash
gh auth login
python3 deploy/init-env.py
python3 deploy/build.py
docker compose up -d --no-build
```

`init-env.py` 仅创建不存在的 `.env`，不会覆盖原有配置。已有 `.env` 时直接跳过这一步。生成的数据库密码与管理令牌仅保存在本机 `.env`，已被 Git 忽略。

- 工作台：http://localhost:8088
- Swagger：http://localhost:8008/docs
- 健康检查：http://localhost:8008/api/health

网页加载依赖 API，底图依赖 OSM 网络访问；底图不可达时显示提示，查询结果不伪造。构建时自动下载并校验默认种子，初次启动幂等导入样例点与人口栅格登记。12 个样例均是明确标注的合成测试点，不代表真实设施。

重复执行 `python3 files_for_dev/scripts/import-demo.py` 会返回 `duplicate=true`，数据不会重复写入。文件内容相同但新名称/来源不同仍复用已有数据集；如需更新数据集，后续单独增加版本管理接口。

如果 Docker Desktop 已启动但提示找不到 `/var/run/docker.sock`，可先执行 `export DOCKER_CONTEXT=desktop-linux`；原生 Docker Engine 用户无需设置。

默认端口 8088/8008 仅绑定本机回环地址，可在 `.env` 修改 `WEB_PORT` / `API_PORT` 后重建容器。数据库不对外暴露端口。不要使用 `docker compose down -v` 清理日常环境，因为会删除持久数据。

## 使用

1. 点击左侧“POI分析”工具卡，在工作区下方显示区填写名称、类别或数据集，再点击“查询 POI”。底部输入框支持设施名称查询并保留实际反馈。
2. 点击“绘制范围”，选择矩形、圆形或自定义多边形；完成后自动查询并保存至“用户”图层。
3. “查询结果”可选择面范围与其他矢量图层，计算完整原始范围内的要素数、面积和人口估算；“POI查询记录”保留分页表格。类别分类位于“POI分析”。
4. 使用右侧工具栏定位、缩放、开关图层，以及“重置地图与筛选”。左上角智能体图标可收起面板。
5. 点击顶栏“文件”，显示区的“导入数据”支持 UTF-8 GeoJSON Point / CSV；填写名称、来源和 `.env` 中的管理员令牌。浏览器不会持久化令牌。
6. 文件页“专题图导出”截取当前二、三维场景，保留镜头；在预览中拖动、缩放地图框与图例/比例尺/指北针，设置各要素显隐、样式与文字，选择 PNG/JPEG/WebP 及保存文件夹后导出。
7. 顶部账户菜单配置模型 API，横排公司标志支持切换、编辑和删除。配置随用户保存在 PostgreSQL，支持本地身份恢复及注册绑定；登出或服务重启不会删除配置，思考参数由服务端自动协商。

前端依据 Figma 重构为全屏地图、悬浮面板和工具栏；[重构说明与实测记录](frontend-refactor.md)。

输入必须为 WGS84 / EPSG:4326，经度在前；拒绝非 4326 的 SRID 和旧式 GeoJSON crs，不自动转换 GCJ-02/BD-09。最大 2 MiB / 5000 条/次。范围仅支持 Polygon（含孔洞），最多 1000 顶点，经纬跨度各不超过 2 度；第一阶段不支持跨日期变更线。类别为精确匹配，名称为字面子串匹配，`%` 不会被当作 SQL 通配符。

## 测试与验证

```bash
# 独立 test-db、真实 PostGIS、单元/API/空间查询/超时测试
# 另运行前端单元测试、TypeScript 检查及生产构建
bash files_for_dev/scripts/test.sh

# 仅后端
docker compose --env-file .env -f files_for_dev/docker-compose.test.yml run --build --rm test

# 已导入内置样例的实例：确定性 HTTP 冒烟验证
python3 files_for_dev/scripts/smoke.py

# Compose 配置校验（不会输出密码）
docker compose config --quiet

# 真实查询计划，包括隔离临时表 10 万点示例
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < files_for_dev/scripts/explain.sql
```

浏览器端到端测试命令及实测结果见 [验证记录](verification.md)。E2E 测试要求目标工作区只导入内置 12 个样例点；不要对已有真实数据的实例运行此固定数量的测试。

## 项目结构

```text
backend/app/{api,core,models,schemas,services,gis}  API、类型、事务与确定性空间查询
backend/alembic/                                初始迁移与 GiST 索引
files_for_dev/backend/tests/                                  单元及真实数据库测试
frontend/src/{api,components,composables,types}             Vue 地图工作台
files_for_dev/frontend/tests/                                 单元与端到端测试
data/                                          合成样例及来源说明
docs/                                          架构、计划、学习与验证记录
files_for_dev/scripts/                                       环境初始化、导入、测试与 EXPLAIN
docker-compose.yml                             本地运行环境和独立测试数据库
```

工作区状态集中在 `composables/useWorkbench.ts`，页面、导入、结果和地图组件各司其职，暂未引入 Pinia；后续聊天/任务历史复杂后再评估共享状态方案。模型使用真实受限查询工具，未配置时保留设施名称查询。生产前必须补齐角色鉴权、最小权限数据库用户、TLS、网关限流、备份恢复和 CI。

## 设计与学习

- [MVP 架构、主要表/API/Agent 工具规划](architecture.md)
- [第一阶段详细任务与验收标准](phase-1-plan.md)
- [模块原理、核心代码、面试题、改进方向与简历描述](learning-phase-1.md)
- [第一阶段初始验证结果及限制](verification.md)
- [Figma 前端重构、最新验证与代码阅读路径](frontend-refactor.md)
- [默认数据与来源](default-data.md)

参考：[PostGIS ST_Covers](https://postgis.net/docs/ST_Covers.html)、[GeoJSON RFC 7946](https://www.rfc-editor.org/rfc/rfc7946)、[SQLAlchemy 2 文档](https://docs.sqlalchemy.org/en/20/)、[FastAPI](https://fastapi.tiangolo.com/)、[MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/)、[OSM 瓦片使用政策](https://operations.osmfoundation.org/policies/tiles/)。项目保留远端仓库的 Apache-2.0 许可证；第三方依赖和数据继续适用各自许可。

### 基础数据获取与专题图

工作区“数据获取”沿用地图选区进行获取与裁剪，仅保留参数与成果下载。后端集成的提供器位于 `backend/geofetch`（Apache-2.0），结果与缓存持久化于 `geofetchdata` 卷。土地覆盖/EULUC 源 ZIP 可放入 `data/geofetch_download`；也可用 `.env` 中 `GEOFETCH_SOURCES` 指定只读源目录。

文件页“专题图导出”进入专题图设置，地图、标题、副标题、图例、指北针、比例尺、底部文字及要素符号均有“是否显示”开关，底图图层也可单独关闭，保留数据栅格和矢量。可在右侧预览拖动、缩放地图框与图例/指北针/比例尺，地图框也支持百分比位置和尺寸输入；地图以中心等比裁剪，比例尺随实际缩放重算，移动或缩放复用缓存画布。可选择指北针与比例尺样式，设置图例字体、字号、行列、背景色带与数值不透明度百分比，以及标题、副标题和底部文字的字体、字号、对齐与位置。预览支持放大和拖动文字，比例尺居中紧凑排布。支持 PNG、JPEG、WebP，必须先选择导出文件夹才能导出；不支持文件夹选择的浏览器不会启用导出。所有专题图参数按三角分组收放，格式和位置选项随设置内容滚动，颜色面板不显示颜色代码。右上头像配置模型接口（Chat Completions/Responses），密钥仅保留于当前后端浏览器会话；登出会清除此配置。

界面采用两套风格：**Flow Glass（流光玻璃）** 与 **Normal Glass（普通玻璃）**。在 `frontend/src/flow-glass.css` 调整 `--flow-glass-*` 和 `--normal-glass-*`；普通玻璃不透明度默认 60%。工作区位于显示区上方，包含查询、结果、统计、数据获取、事件动态、实况与新闻、受灾区域分析七个工具。流光玻璃已回退为轻量的路网/水系状纹理，随地图拖动平移，不再采样地图或创建隐藏 Cesium 场景；模糊由 25px 降为 17.5px。可通过 `--flow-glass-blur`、`--flow-network-opacity` 修改。普通玻璃模糊为 19.6px。流光玻璃后续用于交互控件，背景面板与关闭按钮采用普通风格；本轮未按此规则全局改动现有组件。

默认图层分为“默认”和“用户”，拖动图层条可调整并记住顺序。默认包含测试点、`中国行政区划_区县`、地形、六栋自建模拟武汉建筑和一个自建 glTF 地标（非真实建筑/地标）。地形仅在三维启用，接入 Esri WorldElevation3D，无需配置 Cesium ion；保留地图/高程来源署名，只隐藏 Cesium 企业徽标。

数据获取的保存位置采用单行“保存位置 / 选择文件夹”按钮，使用浏览器 File System Access 将成果直接流式写入所选目录，不额外创建任务文件夹；后端成果名已平铺并处理同名冲突，全部写入成功后才请求后台数据库留存。浏览器不支持文件夹接口时，可逐个下载并确认保存，再入库。后台用 `fetch_artifacts` 和分块二进制表保存完整文件及 SHA-256，支持失败重试和幂等入库；数据库迁移由启动命令执行，原 POI 表保持兼容。

聊天支持加号选取/拖入文本、CSV、JSON、GeoJSON、PDF 和 PNG/JPEG/WebP（每次最多 4 个，单个 1 MiB，文本最多 24000 字符）；附件只随当前请求传入所配置的模型，本地会话仅保存附件名。图片/PDF 需要模型支持相应输入格式。

导出示例：[`docs/thematic-map-mapping.png`](thematic-map-mapping.png)。模型需支持所选接口协议与函数调用；当前验证使用模拟模型响应，真实连接需要在界面填写自己的服务配置。


数据获取的范围入口位于数据类型下方，按正常文档流滚动，可选“自定义范围”或“中国区县”。后者使用只读挂载的 `data/中国行政区划_区县/中国_县.geojson`，原始 EPSG:4490 转为 WGS84；行政区树支持全国、省、市、区县多选，父级裁剪边界由完整区县面合并。区县图层默认关闭，开启后按简化边界显示，裁剪使用完整边界。省、市名称补充表来源及许可见 [`backend/app/data/README.md`](../../backend/app/data/README.md)。

绘制完成会在 PostgreSQL `workspace_data` 中生成命名递增的范围 GeoJSON，可在“用户”页下载、排序、显隐、查看属性，并用于数据裁剪。上传面/线使用通用 GeoJSON 导入，POI 点保留原查询入口。采集成果在完成时登记用户图层元数据，GeoJSON 按任务文件读取，栅格提供有限大小的 WGS84 灰度预览；原文件的数据库二进制留存仍严格在本地保存确认后进行。切换二维/三维只更新地图，后台刷新不再向聊天追加查询完成消息。任务提示使用单一 4 秒透明度周期（0→1→0），在透明时更换内容。


地图加载采用当前视窗：二维移动/缩放结束、三维相机停止及窗口尺寸变化时，发送 WGS84 `bbox`，快速操作会取消旧请求并丢弃迟到响应。POI 使用原有 PostGIS GiST 索引；区县和用户矢量在服务端按需建立 `layer_features` 空间索引，使用视窗相交筛选、裁剪和随缩放简化。每个请求最多加载 500 个要素，前端对可见图层分配总计 2000 个要素的预算，并限制为 3 个并发请求。数据较密时显示放大查看的提示。栅格预览只读取当前窗口，最长边不超过 768px。源文件下载和数据获取裁剪继续使用完整数据。

`workspace_data.meta` 保存图层元数据，列表查询不读取大体积 GeoJSON payload；原始数据保留。区县图层每次进入工作区都默认为关闭，直到手动开启才请求地图几何。图层属性表显示当前地图可视范围内已加载的要素；缩放到图层使用范围元数据，不拉取全图。自定义获取范围传递图层编号，由服务端读取完整边界。绘制完成后显示区跳转到“文件 → 数据图层 → 用户”。图层列表预留滚动槽，切换分类保持组件宽度。详见 [`docs/frontend-refactor.md`](frontend-refactor.md) 的“前端 8”记录。

地图工具栏提供浏览器原生全屏（与 F11 类似的显示效果）及隐藏 UI；隐藏后仅显示地图，按 Esc 恢复。智能体面板三个区域以白色横线分隔；聊天记录隐藏滚动槽，并在可滚动时显示上下三角提示，支持滚轮、键盘与点击提示滚动。

滚轮按设备实际输入量逐帧线性平滑滚动，适用于参数、图层、对话、会话与弹窗；保留原生滚动条拖动、键盘滚动和地图滚轮缩放。聊天输入支持 Enter 发送、Shift+Enter 换行与自动增高，中文输入法确认候选词不发送；用户消息沿用助手消息的毛玻璃样式，底色略深。


### 第三方资源与应急制图

“默认 / 用户 / 第三方”分组区分项目基础数据、用户成果和机构 API 接入资源。默认人口栅格只读使用本机 LandScan Mosaic 2025 ambient，按视图读取；旧非默认数据已从 data 清理，见[默认数据说明](default-data.md)。

新增事件动态、实况与新闻、受灾区域分析。新闻接入真实来源，每分钟更新、每批 10 条连续下滑，支持来源跳转和地图聚合信息窗。实况支持三种分类、手动及智能体录入；模拟内容均注明。影像筛查输出候选受灾面、椭球面积和人口估计并自动保存用户图层，地震筛查必须有灾前影像。API、方法、数据精度和接入示例见[外部资源与分析说明](external-intelligence.md)。

地图新增距离/面积/三维刻度尺测量、矩形/圆形/自定义范围及应急指示符号。面积测量不生成图层；三维尺为可按 XYZ 轴拖动的目视刻度尺。采集加入静默心跳、任务时限、进程组取消和本地保存取消；人口获取优先流式裁剪本地源，减少重复下载。

### 本轮交互与模型持久化

名称、截图制图、符号编辑、范围预览优化、三维尺原点交互及模型用户库的实现和实测见[前端 15 验收](frontend15-checklist.md)。数据库备份应同时保留 `geofetchdata/users/model-key.bin`，否则无法解密已有模型密钥。

### 范围统计与可复现种子构建

本版底部文字的制图者、日期、数据来源、底部说明可独立显隐，隐藏或清空会收缩相应行。范围按“圆形范围N / 自定义范围N / 矩形范围N”分别编号，已移除名称可释放编号。

默认种子发布于 [default-seed-v1](https://github.com/Flo-Ari/GeoInsight-Agent/releases/tag/default-seed-v1)，由 `backend/seed-manifest.json` 固定 SHA256。`deploy/build.py` 从已登录的 `gh` 读取授权，通过 BuildKit secret 供构建过程读取；凭据不写入镜像和仓库。也可直接使用 `GITHUB_TOKEN` 环境变量构建。启动容器无需再次登录或下载，行政边界与人口栅格不再依赖开发机绝对路径。

Docker Desktop 若未设为当前 context，可在构建与启动命令前加 `DOCKER_CONTEXT=desktop-linux`。离线时可使用已构建镜像；种子镜像可用 `SEED_URL` 指定，但校验值必须相同。修改种子应发布新版本及新 manifest，避免覆盖既有 v1 附件。数据来源见[种子来源](seed-sources.md)，功能与实测见[前端 16 验收](frontend16-checklist.md)。

范围统计读取原始数据，包含相交边界，另列完全包含数；多个面先合并再算椭球面积，人口按像元覆盖比例估算。超过精算像元上限的区域会保留要素/面积结果并提示缩小人口统计范围，不将失败伪装为零人口。
