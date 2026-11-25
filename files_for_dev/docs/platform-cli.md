# 平台 CLI 与智能体循环

## 安装与会话

后端安装后提供 `geoemergency`，也可执行 `python -m app.cli`。Docker 中默认 API 为 `http://127.0.0.1:8000`；宿主运行时传 `--server http://localhost:8008`。命令统一输出 JSON，失败返回非零退出码。

```sh
docker compose exec api geoemergency catalog
docker compose exec api geoemergency schema <operation-id>
docker compose exec api geoemergency call <operation-id> --json @request.json
```

`catalog` 自动枚举实际 OpenAPI 的全部端点，不维护容易遗漏的手工 HTTP 功能副本。业务、数据获取任务、取消/归档、实况/新闻、测量、受灾分析、行政范围、导入下载、账号模型配置等端点均可调用。`schema` 返回参数和请求结构。普通 HTTP 操作参数为 `{ "path":{}, "query":{}, "body":{} }`；上传使用额外的 `files` 字段（表单字段名到本地文件路径）。下载提供 `--output /path/file.geojson`；不指定时仅返回二进制结果类型与大小，不把二进制写进终端。

账号登录/注册、模型列表与模型配置也在 API 目录中。先调用 `/api/agent/models` 对应 operation-id 建立匿名会话，或调用登录接口。CLI 将服务端设置的会话 Cookie 存入用户目录 `~/.config/geoemergency/session.json`，权限为 0600。可用 `--session-file` 隔离用户，或从环境变量 `GEOEMERGENCY_COOKIE` 提供当前浏览器 Cookie；管理员导入令牌从 `GEOEMERGENCY_TOKEN` 读取。不要把凭据放入 argv、聊天内容或仓库。

模型配置继续保存在 PostgreSQL `user_models`，通过 `user_id` 关联 `user_accounts`；API Key 加密，解密密钥保存在持久化用户数据卷 `users/model-key.bin`。重启与切换视图不会重置配置，退出后重新登录同一账号可恢复。

## 浏览器功能

需要真实镜头、图层样式、文件选择或 DOM 的功能经同一 CLI 的浏览器动作调用。需要保持对应用户已登录的平台页面打开；多标签页通过原子领取任务防止重复执行。无需启动另一个地图渲染器。

```sh
geoemergency call workspace.inspect
geoemergency call map.basemap --json '{"basemap":"satellite"}'
geoemergency call map.view --json '{"mode":"3d"}'
geoemergency call map.fit --json '{"bounds":[114.2,30.5,114.4,30.7]}'
geoemergency call layer.update --json '{"id":-10001,"visible":true,"style":{"stroke":"#ff0000","strokeWidth":4}}'
geoemergency call thematic.template --json '{"template":"fire-isolation"}'
geoemergency call thematic.template --json '{"template":"fire-positions"}'
geoemergency call thematic.render --json '{"title":"我的专题图"}'
```

浏览器动作包含地图切换/缩放/定位/重置、绘制/指示/测量/三维尺、图层编辑/排序/选择/标注/下载/样式复制粘贴、面板/导入/全屏/界面显示、会话分组等管理以及专题图配置/渲染/模板。完整动作与参数以 `catalog.browser` 为准，`workspace.inspect` 可读取当前实际样式和版面。`thematic.configure` 的 options 使用现有 `ThematicOptions`/`PrintElement`；图片使用已解码的 data:image 数据。绘制提供 geometry 时可直接创建，缺少坐标则进入交互绘制并返回 `awaiting_user:true`。

CLI 等待结果，默认 150 秒，`--wait 0` 只排队。没有在线浏览器或超时只会返回 pending/running 与任务 ID，不能视为成功。可用目录中 `/api/agent/platform/commands/{id}` 的 GET 操作查询。系统文件夹选择、浏览器定位和全屏继续遵循浏览器权限与用户手势要求；被拒绝时会返回错误或实际状态，不伪造保存路径。CLI 的二进制 `--output` 则直接保存到运行 CLI 的机器。

## 智能体

模型获得整个业务目录，以及 `platform_schema`、`platform_tool` 两个通用工具。后者用固定 argv `python -m app.cli ... agent-execute` 调用 CLI；操作参数和用户 Cookie 从私有 stdin 传入，无 shell、无任意命令执行。账号/密钥管理、管理员文件导入、持久化绘制接口、任意服务器文件读取与递归 chat 不向模型开放，但用户仍可手动使用 CLI。智能体对现有持久图层的样式替换、样式粘贴、派生文字图层操作也被 CLI 拒绝，须改用 map.draw 新建临时要素；手动 CLI 与界面编辑仍可使用。原有 POI、实况和新闻快捷工具保持兼容。

循环按“调用模型→执行工具→回传真实结果→继续”运行，最多 12 轮/32 次调用，限制总耗时；同一参数连续失败两次后要求调整，不能无界重试。响应返回真实步骤和成果 artifact，未完成的浏览器任务不作为成果。

## 火灾模板与成果

`fire-isolation`、`fire-positions` 分别按两张用户参考图手工提炼相对位置，通过当前镜头的屏幕拾取投影到地图，重新绘制临时地图图层（只存在浏览器内存，不调用图层保存 API，也不写入 localStorage），刷新页面或下一次模板制图时清除旧临时图层，原有图层样式保持不变；使用平台图标、线面、文字引线及图例；不是对真实灾害的分析。版面含标题、边框、指北针、图例、统计表（机位模板）和模板示意说明。不会复制参考照片中的机构标志或把部署示意当作真实行动指令。

生成的 PNG 按用户存储于持久卷 `users/<user-id>/thematics/<task-id>.png`，访问端点核对当前用户。对话显示缩略图及链接，点击打开成果弹窗，选择“另存为”后选择保存文件夹。浏览器端仍使用现有二维或三维地图截图，保留当时镜头；无地图页面时不能凭空生成截图。

## 图层批量操作与叠放

数据图层支持勾选当前分类全部或部分图层后使用“显示”；二维模式下地形仍不可启用。每行可拖动排序，列表上方层叠在下方层之上。相邻同类图层保留收放栏，收放栏跟随行顺序排列，不用固定类型顺序覆盖拖拽结果。二维使用独立 pane 的 z-index，三维贴地面/线使用 Cesium zIndex，同点图标使用微小深度偏移。三维立体模型仍遵循真实空间的深度遮挡。
