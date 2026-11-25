# 第三方工具与跨平台部署边界

## 第三方工具

业务入口 `backend/app/api/fetch.py` → `app.integrations.get_tool('geofetch')` → `GeofetchAdapter` → `backend/geofetch` 引擎与 worker。

登记表只接受已知工具名，不接受用户输入模块路径。新增工具时，在 `app/integrations/` 提供适配器并显式登记名称、许可证、执行方式；引擎实现保留在后端，服务层不依赖开发脚本或外部 Projects 路径。适配器负责桥接目录、任务管理与数据目录；任务 API 继续保留原授权、参数校验、超时、进度及 DB 归档逻辑。provider 仍运行隔离子进程，没有因目录调整改变执行协议。

`data/geofetch_download` 是本地可选输入（旧 sources/geofetch），默认不入库其真实 ZIP。生成缓存、下载中间文件、成果由持久卷管理，用户浏览器下载位置不变。部署初始化创建必需子目录，不覆盖自定义来源目录。

## 安装包构建

```sh
python3 files_for_dev/scripts/package-installers.py all
# 也可以单独：windows / deb / rpm / macos / payload
```

输出：`files_for_dev/artifacts/installers/`，忽略入库。临时构建文件也在此目录，脚本退出后清理。版本取 frontend/package.json，可用 `--version 1.2.3` 覆盖。

- Windows：NSIS。主机无 makensis 时在 Debian 容器中编译。容器使用 UTF-8 locale 处理中文文件名。
- deb：dpkg-deb，主机没有时使用 Debian 容器。
- rpm：主机需安装 rpm-build；不安装或启动服务，不自动修改 docker 用户组。
- macOS：可跨平台生成 .app.zip，保留可执行权限；在装有 pkgbuild 的 Mac 上额外生成 .pkg。签名、公证凭据不属于项目源码，发行方在目标平台完成。

打包使用明确的产品文件白名单。禁止包含真实 `.env`、Git 凭据、输入 ZIP、下载成果、node_modules、dist、开发文件、跨目录软链接。生成 deploy/installed 标记使管理程序选择平台用户目录；源码检出无该标记，仍使用既有项目根 .env 与历史数据卷。

生产启动器、NSIS 安装/卸载描述及桌面入口在 deploy 下，它们属于交付内容。测试、打包器和生成物在本目录；删除本目录不影响运行或从产品源码构建 Docker 镜像。

验证命令：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s files_for_dev/tests -v
docker compose --env-file .env -f files_for_dev/docker-compose.test.yml run --build --rm test
docker compose --env-file .env -f files_for_dev/docker-compose.test.yml down
python3 files_for_dev/scripts/verify-product-boundary.py
```

官方文档：[Docker Windows](https://docs.docker.com/desktop/setup/install/windows-install/)、[Docker macOS](https://docs.docker.com/desktop/setup/install/mac-install/)、[NSIS](https://nsis.sourceforge.io/Docs/Chapter4.html)、[RPM spec](https://rpm.org/docs/4.20.x/manual/spec.html)、[Apple 公证](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)。
