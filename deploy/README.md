# 跨平台部署

`deploy/` 是产品交付的一部分，负责配置初始化、容器构建及启动管理。GIS、PostGIS、前后端仍在 Linux 容器内运行；平台安装包安装启动入口和产品源码，不把 PostgreSQL、GDAL 等直接安装到宿主机，也不会自动安装 Docker 或 Python。

## 前置条件

- Python 3.10 或更新版本，命令行可执行 `python3`（Windows 为 `py -3` 或 `python`）。
- Windows、macOS 使用 [Docker Desktop](https://docs.docker.com/desktop/)，Linux 使用 [Docker Engine 和 Compose 插件](https://docs.docker.com/engine/install/)。启动 Docker，确认当前用户有权限访问 Linux 引擎。Compose 需要支持 `up --wait --wait-timeout`。
- 默认依赖固定为 `linux/amd64`。Apple Silicon 通过 Docker Desktop 的 amd64 仿真运行；这不是原生 ARM GIS 镜像。Windows 使用 Linux containers，不能使用 Windows containers。
- 第一次构建需要网络及私有种子访问权限：先 `gh auth login`，或在启动进程环境中设置 `GITHUB_TOKEN`，或在配置中指定 `SEED_URL`。镜像种子必须符合 `backend/seed-manifest.json` 中的校验值。GitHub token 仅作为 BuildKit secret 传入，不写入安装包、配置或镜像。
- 安装包没有应用签名。Windows/macOS 的系统验证和企业策略需要按本机管理要求处理；公开分发前应完成代码签名和 macOS 公证，不建议关闭系统安全机制。

## 各平台安装

| 平台 | 安装入口 | 启动与管理 |
| --- | --- | --- |
| Windows | `GeoEmergencyMapping-<version>-Setup.exe`，按当前用户安装 | 开始菜单 → Geo-emergency Mapping → Start / Stop / Status |
| Debian / Ubuntu | `sudo apt install ./geoemergency-mapping_<version>_all.deb` | 应用菜单或 `geoemergency-mapping start` |
| Fedora / RHEL 系 | `sudo dnf install ./geoemergency-mapping-<version>-1.noarch.rpm` | 应用菜单或 `geoemergency-mapping start` |
| macOS | 解压 `GeoEmergencyMapping-<version>-macOS.app.zip`，将 `.app` 拖到 Applications | 双击应用打开 Terminal，显示构建及启动进度；也可用下面的管理命令 |

macOS 构建机安装 Apple 命令行工具后，还可用开发打包脚本生成真正的 `.pkg`；Linux 上只能生成 `.app.zip`，不能运行 `pkgbuild` 或验证 macOS 安装。安装包源代码支持相应平台不代表已完成所有目标系统实机认证。

启动成功后打开浏览器工作台，默认端口 8088。退出浏览器或终端不会停止后台容器；使用 Stop / `stop` 命令停止。首次构建会下载依赖及约 405 MB 的默认种子，启动输出保留在终端便于诊断。

## 管理命令

源码目录运行（Windows 将 `python3` 换为 `py -3`）：

```sh
python3 deploy/manage.py init
python3 deploy/manage.py doctor
python3 deploy/manage.py start
python3 deploy/manage.py --no-build start
python3 deploy/manage.py status
python3 deploy/manage.py logs
python3 deploy/manage.py stop
```

Linux 安装包将 `python3 deploy/manage.py` 替换为 `geoemergency-mapping`。Windows/macOS 可对安装目录中的 `deploy/manage.py` 使用同样命令。兼容旧入口 `deploy/init-env.py`、`deploy/build.py`。参数置于命令前：`--no-browser` 不打开浏览器，`--state-dir PATH` 指定独立实例目录，`--no-build` 使用已经构建的镜像。

## 配置、升级与业务数据

| 运行方式 | 默认配置目录 |
| --- | --- |
| 源码检出 | 项目根目录，沿用既有 `.env` 与 `geoinsight` Compose 项目 |
| Windows 安装包 | `%LOCALAPPDATA%\GeoEmergencyMapping\state` |
| Linux 安装包 | `$XDG_DATA_HOME/geo-emergency-mapping`，默认 `~/.local/share/geo-emergency-mapping` |
| macOS 安装包 | `~/Library/Application Support/GeoEmergencyMapping` |

初始化只在 `.env` 不存在时生成密码，重复执行、升级不会覆盖配置。安装包使用配置目录计算稳定的 Compose 项目名，与源码实例隔离；同时运行需在各自 `.env` 中设置不同的 `WEB_PORT` 和 `API_PORT`。更新镜像时执行 `start`，会运行数据库迁移；升级前备份数据库卷、`data/geofetch/` 及 `.env`。

`stop` 只停止服务，不删除数据卷。卸载只移除应用文件，配置目录和 Docker 卷保留，不自动迁移或删除旧实例。不要用 `down -v` 作为日常停止命令。已有源码实例的数据不会自动复制到安装包实例；迁移需备份恢复数据库和运行数据目录，尤其应一起保留模型密钥加密文件。

## 数据获取工具的目录

- `data/geofetch_download/{boundaries,landcover,euluc}/`：可选的本地原始数据输入。原 `sources/geofetch/` 已迁到这里。它不是工具代码，也不是所有成果的下载目录；安装包在用户配置目录下建立同名 `data/geofetch_download` 目录。
- `GEOFETCH_SOURCES` 可以指定已有外部数据目录，自定义路径不会被初始化覆盖。容器只读挂载此目录。源码 `.env` 若仍使用旧默认值，应改成 `./data/geofetch_download`。
- 任务下载缓存、裁剪成果、归档统一存放于宿主机 `data/geofetch/`，容器内挂载为 `/data/geofetch`；浏览器保存的文件仍写入用户选择的位置，迁移输入目录不改变这两项。
- `backend/app/integrations/`：第三方工具登记与适配入口，当前登记 `geofetch`。`backend/geofetch/` 保留引擎、provider、隔离 worker 及原许可证；API 通过适配器访问，而非在部署目录调用临时工具。

构建安装包的辅助代码与验证材料在可删除的 `files_for_dev/`；已安装产品不读取该目录。

## 旧运行数据迁移

`backend/app/reference_data`（原 app/data）是只读的省市名称表、模拟模型和许可证，随 Python 包发布，不是下载目录。

新的运行数据目录默认位于源码项目的 `data/geofetch/`；安装包位于用户配置目录的 `data/geofetch/`。`RUNTIME_DATA_ROOT` 可覆盖位置，`APP_UID` / `APP_GID` 控制容器访问权限，初始化根据当前用户生成。旧配置只补充缺失的这几个字段，不替换原密码。SELinux 主机使用共享标记 `:z`。

```text
data/geofetch/
  cache/       下载缓存
  data/        处理成果
  .runtime/    任务记录、进度及中间文件
  users/       专题图文件、模型加密密钥
  external/    第三方影像文件
```

Docker 可用后执行：

```sh
python3 deploy/manage.py migrate-data
python3 deploy/manage.py start
```

迁移工具自动查找当前 Compose 项目的旧 `*_geofetchdata` 卷；若其他运行中的容器也以可写方式挂载此卷，会在停止 API 前拒绝迁移，需先协调停用这些写入服务。停止 API 后还会复查写入者；复查失败时恢复原 API。通过检查后，只读复制旧卷、逐文件 SHA256 校验、保留模型密钥与权限。既有目标数据不会被覆盖；失败时会尝试恢复原 API。成功后旧 API 保持停止，等待 `start` 构建新版本；旧卷不删除。新镜像将旧 `/var/lib/geoinsight/geofetch` 路径链接到 `/data/geofetch`，保持历史任务中保存的绝对路径可用。`sources` 是单独的原始输入挂载，不重复迁移。

检测到尚未迁移的旧卷时，`start` 会阻止使用空运行目录启动。升级请使用管理入口，不要绕过迁移直接执行 `docker compose up`。源码版本的 PostgreSQL 数据库仍使用 `pgdata` 卷；本次迁移不搬迁或清空数据库。
