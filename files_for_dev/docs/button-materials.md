# 按钮材质

## Flow Glass / 流光玻璃

参考：https://x.com/nitishkmrk/status/2118623968630620318/video/1

`frontend/src/flow-glass.css` 定义乳白半透明底、柔和边缘高光、内沿和扩散阴影。保留 `.flow-glass` 的应用范围及主题色。`--flow-glass-blur` 为 12px，降低原先 17.5px 的模糊强度；不模拟昂贵的实时折射。

- `--flow-glass-surface`、`--flow-glass-sheen`、`--flow-glass-border`：底色、表面反光、边缘。
- `--flow-glass-shadow`、`--flow-glass-hover-shadow`、`--flow-glass-pressed-shadow`：常态、悬停、按下。
- `--flow-network-opacity`、`--flow-network-mask`：原有路网状光晕的透明度和纹理。
- `--flow-field-x/y` 与 `--surface-x/y`：继续由地图拖动及 panField 指令维护，不引入逐帧光效或自动播放。

光晕 SVG 从重复内联数据提取到 `frontend/src/assets/flow-network.svg`，路径和模糊参数保持原样。普通玻璃面板的 `--normal-glass-*` 参数保持独立。

## Paper Relief / 纸感浮雕

参考：https://x.com/ameliascomputer/status/2111515301594419598/video/1

`frontend/src/button-material.css` 定义普通按钮。浅灰纸面、左上高光和右下阴影形成轻微浮雕；悬停仍凸起，实际按下才改为内阴影并轻微下沉。

- `--paper-button-surface`、`--paper-button-hover`：纸面颜色。
- `--paper-button-shadow`、`--paper-button-pressed-shadow`：浮起和按下深度。
- 主要操作使用主题色浅染，紧凑图标操作使用较轻阴影。

通过宿主 UI 容器内的普通按钮选择器接入，也可给独立按钮添加 `.paper-button`。排除 `.flow-glass`、地图引擎自身控件、地图符号和专题图缩放手柄。保持原有可访问焦点轮廓和禁用逻辑；两类按钮均尊重减少动态效果偏好。
