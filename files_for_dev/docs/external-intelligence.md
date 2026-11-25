# 外部资源、新闻实况与受灾区域分析

第三方图层、实况和新闻使用新的 `external_resources` 表；几何/影像图层关联现有 `workspace_data`，来源分组写入元数据。普通操作员上传仍归“用户”，机构 API 导入归“第三方”。模型会话、POI 和原有范围数据保持兼容。数据库迁移为 `0005`。

事件动态显示第三方/明确标记的模拟资源，不包含用户自己导入的图层或信息胶囊任务提示。每条记录包括资源名、机构、类型概念图、发现时间和成功导入时间。支持卫星影像、GLB/自包含 glTF、点、线、面、文字六种资源。内置 6 类模拟接入和 3 类实况；灾前/后影像为固定种子生成的四波段合成反射率，不是真实遥感灾情。

## 第三方接口

接口复用现有管理员 Bearer 令牌，不向前端公开令牌。组织通过受控反向代理接入，原服务仍只绑定本机端口。

- `POST /api/external/resources`：JSON；文字或 WGS84 GeoJSON。字段 `name`、`importer`、`resource_type` 必填。矢量放入 `collection`，文字放入 `content`。可提供 `discovered_at`（含时区）、`category`（damage/rescue/command）、`longitude`、`latitude`、`location_name`、`source_url`。未传文字坐标时尝试原文坐标/地名；无法定位则拒绝第三方文字导入，不分配虚构位置。代表点在界面中明示。
- `POST /api/external/upload`：multipart，`metadata` 为上述字段的 JSON，`file` 为带 CRS 的 GeoTIFF 或自包含 GLB/glTF，最多 256 MiB。模型须提供经纬度锚点。拒绝缺少坐标系的影像、外链 glTF 文件及错误类型。
- `GET /api/external/resources?before=…`：资源动态，游标增量读取。
- `GET /api/external/live?bbox=西,南,东,北&before=…`：仅当前视图内的文字实况。
- `POST /api/external/live`：`content`、`bbox`、可选分类与精确经纬度，供手动录入。
- `POST /api/external/interpret`：识别“实况：”“新闻：”“救援：”“行动指令：”和明确现场陈述；问题/查询不作为事件写入。
- `GET /api/external/news?bbox=…&cursor=…`：最新地理新闻，单批最多 10 条，返回下一批游标。

示例（真实令牌由调用方在自己的环境中配置）：

```bash
curl http://localhost:8088/api/external/resources \
  -H "Authorization: Bearer $THIRD_PARTY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"现场救援通报","importer":"应急部门","resource_type":"text","content":"救援队已到达现场集结点。","category":"rescue","longitude":114.3,"latitude":30.58,"location_name":"武汉演示位置"}'
```

## 实况与新闻

实况使用黑灰破损、红色救援、军绿迷彩指令三种视觉语言。手动输入和智能体识别均落库并显示在实况页。配置模型后增加 `record_situation`、`nearby_news` 工具，录入只使用用户本轮原文，分类和位置保留来源；未配置模型也支持明确实况/新闻输入及打开当前视图新闻。未通过提问内容编造实况。

新闻源为 [GDELT DOC API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/)，失败后使用 Google News RSS。每分钟刷新，初始/下滑每批 10 条，不分页；后台按时间和 ID 保存游标，刷新不重置已加载的历史位置。保留标题/来源概要、时间、配图和详情链接；源无配图时明确显示类型概念图，不假造新闻照片。源故障显示状态与重试，不以模拟新闻顶替。

新闻位置优先原文显式经纬度，再使用文中地名的代表点；中国地名优先本地区县边界，境外使用有缓存和限速的 [Nominatim](https://nominatim.org/release-docs/latest/api/Reverse/)。所有代表点注明精度来源。点击条目生成地图点及概要窗；屏幕距离很近/重合的点聚合为数量图标，消息窗可滚动。二维和 Cesium 三维共用相同条目与坐标来源。

## 受灾区域分析

当前视图与所选遥感影像相交后，按原像元窗口读取，单次最多 600 万像元。水灾采用 NDWI 阈值，可扣除灾前水体；火灾采用 NBR 或灾前后 dNBR；地震必须有灾前影像，采用相对辐射变化筛查。支持设置波段和阈值，灾前影像自动投影至灾后网格；无有效波段或没有交集会明确拒绝，不返回虚构结果。

这是影像候选受灾区筛查，不能替代灾情核定或建筑震损鉴定。输出保存方法、阈值、模拟标志、像元数、WGS84 椭球面积、人口估计与人口有效覆盖率。非空结果自动生成用户面图层；零候选像元不创建空层。缺少人口数据时报告错误，不将未知人数伪装成零。

人口采用用户指定的 LandScan 2025 ambient 人数/像元，按受灾几何进行分块统计；边界像元按覆盖比例加权，假定像元内人口均匀分布，忽略 nodata/无效值。[ORNL 数据说明](https://www.ornl.gov/file/landscan-data-sets/display)解释了 ambient 人口的日夜活动空间含义。人口图层预览为半透明色阶，按当前视图生成有限尺寸图片，不向浏览器发送整幅全国栅格。

## 地图工具与采集

绘制范围支持矩形两对角点、圆心/半径点、自定义多边形；完成后保存用户范围图层。测距为两个 WGS84 点的大地距离，面积为椭球面积；仅测量不创建图层。长度单位包含米、千米、厘米、英尺、英里、海里；面积包含平方米、平方千米、公顷、英亩。三维目视尺在 Cesium 中绘制红 X/绿 Y/蓝 Z 轴和刻度，可按轴拖动、选择显示单位和刻度间距，不输出测量分析数据。初始刻度随视图比例选择易读间距；轴线由真实三维端点投影绘制，避免被地形遮住，端点与刻度重叠时仍可正确拾取。另提供行动/疏散箭头、救援点、指挥点、危险和封锁符号，二维三维共享标注。

获取范围弹窗覆盖完整 Agent 面板。任务监督器不再阻塞于静默子进程的 readline：有心跳/静默状态、5 分钟无输出及 1 小时总时限、进程组取消/终止；网络重试限制为 4 次并显示续传/中断细节，保留已有缓存。人口获取优先按范围流式裁剪已挂载的 LandScan，避免再次下载全国 WorldPop。前端本地写入可取消，有 5 分钟时限；全部写入成功后才进入数据库留存，失败仍可重试。
