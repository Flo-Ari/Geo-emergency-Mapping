# GeoTools 改造与性能实测（2026-12-08）

## 范围与实现

按 GeoToolsGuide 的数据位置、精度和计算规模分工核查：即时交互继续使用 Turf；全库矢量分析继续使用 PostGIS；本次改造集中于实际瓶颈——Rasterio/NumPy/Shapely 人口统计链路。没有新增指南中标为未来扩展的路线规划、缓冲或候选评分功能。

- 人口统计由逐像元 Python 求交改为 Shapely 2 批量求交。
- 范围及边界只转 GeoJSON 一次，并准备空间谓词；完整内部块直接汇总，不相交块跳过读取。
- 对边界块先裁剪几何，再批量计算实际像元覆盖比例，保留 256×256 块和 600 万像元预算。
- 旋转像元使用仿射变换后的四角构面，修复原先轴对齐矩形造成的面积误差。
- 显式声明 NumPy 和 PyProj 直接依赖，现有锁文件已含对应版本，没有升级锁定版本。

## 性能结果

| 场景 | 改造前中位数 | 改造后中位数 | 耗时减少 | 速度倍数 |
|---|---:|---:|---:|---:|
| 矩形，1024×1024 像元 | 107.52 ms | 15.29 ms | 85.78% | 7.03× |
| 128 顶点凹多边形，512×512 像元 | 682.03 ms | 345.99 ms | 49.27% | 1.97× |
| 25 个离散面，1024×1024 像元 | 450.69 ms | 162.32 ms | 63.98% | 2.78× |
| 真实 LandScan 武汉窗口 | 44.07 ms | 19.62 ms | 55.48% | 2.25× |

耗时减少 = (改造前 − 改造后) / 改造前 × 100%；速度倍数 = 改造前 / 改造后。

## 测量条件和限制

- 同一个 Docker 镜像、同一进程、相同输入；每版预热一次，然后七轮交替顺序运行，取中位数。基准阶段没有同时运行本次构建或测试。主机其他服务未停用，因此这是本机实测，不是独占硬件性能承诺。
- 测量包括打开文件、范围转换、窗口读取和人口统计；不含 HTTP、网络下载、PostGIS 范围融合和前端渲染。使用预热后的文件系统缓存，不能外推为冷启动或端到端延迟。
- 三个合成样本采用固定随机种子 20261208，含 NoData；真实样本读取本机 LandScan ambient 文件，经纬度范围 [114.2, 30.5, 114.4, 30.7]，不是武汉全市行政范围。
- 四组改造前后人口值及覆盖率一致；真实窗口人口估算均为 3,626,520.47，覆盖率均为 1.0。该值沿用人数/像元及均匀分布假设，不是实时灾情人口。
- 没有测量浏览器 FPS、内存峰值或全平台吞吐，不能将上表当作这些指标的提升。
- 运行版本：Python 3.12.16，NumPy 2.5.4，Shapely 2.2.0，Rasterio 1.5.2。
- 基线源码 SHA256：`c1ab0975bc76a58e28b28b83295152d961f9cb597997abfb6fa06bf395b3ba25`。
- 优化源码 SHA256：`aa37503c6fe1da991e93de9b4832cedc9810a186fc3eec02d6db4cd56a64a11f`。

## 验证

- 22 项部署测试通过。
- 99 项后端测试通过，含新增 5 项精确逐像元参考测试：旋转/未旋转、地理/投影坐标系、孔洞、NaN、Inf、负值、NoData、跨块范围和无重叠。
- 94 项前端测试、TypeScript 检查、前端构建、Cesium/MapLibre 资源检查通过。
- 不含 files_for_dev 的干净产品副本：API/Web 构建、OpenAPI 对比、两个 CLI 入口、真实 API 启动及 nginx 配置验证通过。
- 未启动生产服务或迁移现有用户数据。

## 复现与证据

- 基准脚本：[benchmark-geotools.py](../scripts/benchmark-geotools.py)。
- 优化前源码快照：[population_before.py](../benchmarks/population_before.py)。
- [七轮原始数据和环境信息](../benchmarks/results/2026-12-08/latency.json)。
- [完整回归日志](../verification/geotools-performance/regression.log)。
- [独立产品验证日志](../verification/geotools-performance/product-boundary.log)。

在项目根目录执行（先通过测试脚本构建测试镜像）：

```bash
docker run --rm --user "$(id -u):$(id -g)" \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/source \
  -v "$PWD/backend:/source:ro,z" \
  -v "$PWD/files_for_dev:/verification:z" \
  -v /home/casm/GeoData/LandScan_Mosaic_2025_China:/population:ro \
  geoemergency-dev-checks-test python /verification/scripts/benchmark-geotools.py
```

真实栅格挂载不存在时脚本仅运行合成样本；以输出中实际存在的案例为准。所有基准与日志均在 files_for_dev，产品不导入这些文件。
