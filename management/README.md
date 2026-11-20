# Geo-emergency Mapping · Spring Boot 管理服务

Java 21 + Spring Boot 3.5，复用现有 PostgreSQL 和用户数据卷。数据库结构仍由 Alembic 唯一管理，Java 不自动建表、不重置数据。

## 已迁移接口

- 用户：注册、登录、登出。兼容既有 PBKDF2 密码、会话 Cookie 和 `user_accounts/user_logins`，匿名用户的模型配置可在注册后保留。
- 资源目录：第三方资源列表、按可视范围筛选的实况列表、时间游标分页。空间文件解析、资源导入、地名识别、新闻采集仍由 Python 专业服务执行并登记到同一资源表。
- 平台任务：创建、待办列表、查询、原子领取、完成/失败、专题图成果保存和访问鉴权。任务表复用 `platform_tasks`；浏览器和 Python 智能体仍负责实际执行。

模型密钥加密和模型调用仍在 Python。数据获取任务的下载进度与遥感分析执行状态仍由 Python 工作进程管理，尚未迁入 Java。

## 调用路径

浏览器 / CLI → Nginx → Python API 兼容入口 → Spring Boot → PostgreSQL。

Python 保留 OpenAPI 定义供 CLI 工具发现；设置 `MANAGEMENT_URL=http://management:8080` 后，迁移接口在进入原 Python 处理函数之前转交 Java。Java 不可用时返回 503，不回退执行写操作。原始 Cookie、独立 Set-Cookie 和响应状态被保留，前端不需要换接口。未设置该变量时可独立运行原 Python 后端，用于兼容测试和回退部署。

资源目录首次访问仍会由 Python 幂等初始化 GIS 演示资源，随后由 Java 查询目录。Java 不直接执行遥感算法。

## 构建与运行

```sh
mvn -f management/pom.xml verify
docker compose up -d --build
```

Docker 构建包含 Java 单元测试。管理服务不向宿主机公开端口；通过现有 API 的 `/api/external/management-health` 检查数据库连接。需在 API 完成数据库迁移后启动。

测试使用专用数据库，不使用或清空生产用户数据。

## 跨语言联调

```sh
docker compose --profile test build test management
docker compose -f docker-compose.yml -f docker-compose.management-test.yml --profile test up -d management-test
docker compose -f docker-compose.yml -f docker-compose.management-test.yml --profile test run --rm --no-deps test python scripts/verify_management.py
docker compose -f docker-compose.yml -f docker-compose.management-test.yml --profile test stop management-test api-management-test test-db
```

联调覆盖 Python 创建用户/模型后 Java 注册登录、旧密码兼容、任务所有权与并发领取、完成状态限制、专题图落盘与鉴权、Python 导入与 Java 资源分页、跨日界线范围筛选。测试账号与资源只写入 `geoinsight_test`。
