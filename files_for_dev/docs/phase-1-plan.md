# 第一阶段详细计划与验收

目标：不配置任何模型，也能导入点位并用真实 PostGIS 完成查询。改动范围：backend、frontend、data、scripts、docs、Compose 与环境模板。后续分析和 Agent 只作设计。

| 顺序 | 工作 | 文件范围 | 完成判定 |
|---|---|---|---|
| 1 | 检查目录与运行环境，设计模块边界 | docs/architecture.md | 记录已有内容；说明默认方案与后置功能 |
| 2 | FastAPI、环境变量、PostGIS 与迁移 | backend/app/core、models、alembic；Compose | alembic upgrade head 成功；health 返回实际 PostGIS 版本；GiST 索引存在 |
| 3 | 数据输入模型与导入事务 | schemas、services/importer、admin API | GeoJSON/CSV 导入；拒绝非法坐标和非 WGS84；重复文件不增加记录；失败不产生半批数据 |
| 4 | POI 与范围查询 | gis/queries、api/routes | 名称/类别/数据集筛选正确；稳定分页；边界点包含；孔洞内排除；空结果不报错 |
| 5 | WebGIS UI | frontend/src | 加载真实点位；过滤、开关、弹窗、绘制范围；表格图表同步；错误反馈；重置 |
| 6 | 后端/API/PostGIS 测试 | files_for_dev/backend/tests | 独立测试数据库；合法/非法/空结果/超时覆盖；测试命令可复现 |
| 7 | 前端验证与联调 | files_for_dev/frontend/tests | 类型检查、生产构建、单元测试；真实 API 浏览器端到端测试 |
| 8 | 启动和学习材料 | README、docs、scripts、data | 新开发者能生成配置、启动、导入并复现演示；记录已验证/未验证范围 |

为实现第一阶段而提前完成的工程基础：Alembic、Compose、请求 ID、部分测试、参数化 SQL、管理员导入鉴权。第四阶段仍需生产账户权限、数据备份恢复、CI、镜像治理、性能评估与完整部署手册。

验收场景：

1. `python3 files_for_dev/scripts/import-demo.py` 导入 12 个合成点，再运行同命令，duplicate=true，数量仍为 12。
2. 查询医院，结果为 4。查询不存在的名称，返回 0。
3. POST 矩形 `[114.28,30.55]` 至 `[114.33,30.61]`，返回医院 A/B、学校 A、公园 A，共 4 个。
4. 绘制范围，浏览器 POST `/api/analysis/within` 成功，地图与结果同步；重置返回 12 个。
5. 无令牌上传返回 401；非法坐标/自相交区域/错误 SRID 返回 422；超大文件返回 413；数据库 statement_timeout 返回 504 与 request_id。

实测状态见 verification.md，不能仅凭有测试文件就判定通过。
