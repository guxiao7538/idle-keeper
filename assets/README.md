# assets 占位规范

当前没有图片，README 中以 HTML 注释占位。图片做好后放到本目录，取消 README 里对应注释即可。

| 文件 | 用途 | 推荐规格 |
| :--- | :--- | :--- |
| `hero-banner.png` | README 顶部主视觉横幅 | 1200x420 宽屏 |
| `demo.gif` | 保活流程录屏动图（cron 触发 → 站点在线状态变化） | 1280x720 |

## hero-banner 生图提示词

```text
flat minimal technical banner, dark background (#0d1117), a small Linux server
sending periodic heartbeat packets to a browser game server, subtle green
online-status glow, monospace data accents, wide 1200x420, no text
```

## 注意

- 两个占位图都不做也不影响 README 排版，HTML 注释占位保证图存在前后布局一致。
- demo.gif 优先级高于 banner：它演示的是真实保活流程，比静态图有说服力。
