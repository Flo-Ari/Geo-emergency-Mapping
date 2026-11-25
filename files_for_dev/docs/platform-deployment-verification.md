# 2026-11-24 目录与跨平台部署验证

本次将 sources/geofetch 移到 data/geofetch_download，保留外部自定义源目录与成果数据卷。第三方引擎通过 app.integrations 登记、适配，未改变公开 API 或任务协议。

实际执行结果：

- 后端隔离数据库测试：94 passed，3 条既有依赖/测试栅格警告；测试数据库已停止移除。
- 部署管理和产品边界单元测试：12 passed。
- 不包含 files_for_dev 的临时产品副本：API/web 镜像构建成功、API OpenAPI 与迁移前完全一致、两个 CLI 入口可用、真实 uvicorn 启动成功、nginx 配置检查通过。为避免重复获取大种子，此项 DOWNLOAD_SEED=false。
- Docker doctor 检查通过，未重启或改动生产服务数据。
- Windows NSIS Setup、Debian deb、RPM 与 macOS .app.zip 已实际生成；NSIS 无编译警告。最初的 NSIS 中文路径崩溃通过 UTF-8 locale 修复。RPM 仅有缺少 changelog 时间的构建警告。
- Debian 容器中真实安装 deb、执行初始化、卸载；配置字节保持不变，启动命令正确移除。
- RPM digests OK；macOS Info.plist、应用入口和 command 可执行权限、产品源码一致性检查通过；包不含 .env、开发目录和 node_modules。
- git diff --check、部署及适配器 Python 语法检查通过。

未执行：Windows/macOS 实机运行、Fedora/RHEL 上实际安装 RPM、macOS pkgbuild、代码签名与公证。Linux 容器中的安装验证不能替代这些目标平台验证。当前主机生成的是 macOS .app.zip；在有 pkgbuild 的 Mac 上，同一打包器会额外生成 .pkg。

安装包及 SHA256SUMS 在 files_for_dev/artifacts/installers，日志在 files_for_dev/verification。产物、日志均忽略入 Git。产品代码和源码安装说明不依赖这些文件。实际使用仍需要 Docker、Python 3.10+，首次构建需具备种子访问权限。
