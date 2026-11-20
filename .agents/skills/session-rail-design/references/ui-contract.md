# UI 接入契约

分离会话 store、会话条和聊天执行器。切换路由、二维/三维或工作区标签不创建新 store。参考模型可独立接入 Vue、React 等框架：

```js
const store = createSessionStore({
  key: `chat.sessions.v1:${accountId}`,
  storage: localStorage,
});
const stop = store.subscribe(({ state, error }) => render(state, error));
async function send(text) {
  const id = store.snapshot().activeId; // await 之前捕获
  store.appendMessage(id, { role: 'user', text });
  const response = await existingChatAPI(text);
  store.appendMessage(id, { role: 'assistant', text: response });
  // 已删除时返回 false，不复活会话
}
```

默认只在内存运行，持久化需显式传 storage 和用户隔离 key。API 返回副本；订阅回调为 `{state, error}`。`orderedSessions` 返回排序副本，不改变持久化数组顺序。

无效存储不会被自动覆盖；只有 `allowOverwriteInvalidStorage()` 明确确认后才保存替换。保存失败保留内存状态，`retrySave()` 可重试。退出账号清理实例；服务端同步、多标签页冲突由宿主实现。

## 布局骨架

```html
<section class="session-chat-layout">
  <nav class="session-rail" aria-label="会话管理">
    <button class="session-new" aria-label="新建会话">+</button>
    <button class="session-scroll" aria-label="向上滚动会话" hidden>▴</button>
    <div class="session-list"><!-- session-row 列表 --></div>
    <button class="session-scroll" aria-label="向下滚动会话" hidden>▾</button>
  </nav>
  <div class="session-log"><!-- 当前消息 --></div>
  <form class="session-composer"><!-- 输入、附件 --></form>
</section>
```

每行用两个并列按钮，不能嵌套。圆形按钮切换会话，三个点只开菜单。tooltip 包含组名、会话名和置顶说明，悬浮及聚焦均可读，仅 title 不能覆盖全部键盘体验。当前头像使用 aria-current，置顶有可见标记。

菜单优先采用宿主成熟组件；自写时支持打开后移焦、方向键、Enter、Esc、外部点击关闭和关闭后恢复焦点。aria-expanded 与实际状态一致。portal/teleport 防止裁剪，菜单位置限制在视口内；滚动或 resize 后重算位置或关闭。

父级必须给侧栏有限高度，可收缩的 flex/grid 容器设置 min-height: 0。CSS 中三角按钮始终预留行高，hidden 只隐藏外观。上溢为 scrollTop > 1，下溢为 scrollTop + clientHeight < scrollHeight - 1。滚动、尺寸变化和会话增删排序后更新，可用 ResizeObserver 和框架 DOM 完成回调；卸载清理。按钮可以 scrollBy 平滑移动，滚轮不劫持为定长步进；减少动态效果时按钮即时滚动。

选中不可见会话时只滚动侧栏，不带动整页。消息列表可按会话记忆滚动位置；仅用户原本接近底部时跟随新消息，避免打断阅读。

## 验收

1. 28 个会话显示 A–Z、1、2；删 B 后新增为 3，已有标识不变。
2. A、C 同组，置顶 C 后两者仍相邻；组名修改后两个 tooltip 同步。
3. 调整分组、删当前和最后一条后，activeId 始终有效。
4. 刷新恢复消息、组、置顶、思考强度；错误 JSON/版本或存储配额失败可见，旧数据不自动覆盖。
5. 溢出提示准确，无滚动条，提示显隐不挤压输入框。
6. A 请求期间切换 B，回复仍归 A；删除 A 则丢弃或取消；视图切换不追加同一消息。
