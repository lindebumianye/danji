# 立绘 / 视觉资源规范（先定规范，再铺量）

> 本目录是**资源占位与规范说明**，当前不铺量、不放任何成品图。
> 路径在离线自测包与联机正式版（含热更 v0.1.6+）中**完全一致**，
> 不出现 `offline`、`file://`、公网 IP 等只在单机版能跑的字样。

## 1. 目录与加载路径

| 环境 | 资源根 | 页面引用写法 |
|---|---|---|
| 离线自测 APK | `app/src/main/assets/art/` | `art/char_xxx_idle_01.webp` |
| 联机正式版 APK 内置 | `app/src/main/assets/art/` | `art/char_xxx_idle_01.webp` |
| 联机热更包 v0.1.6+ | 热更目录 `art/`（与 `client.html` 同级） | `art/char_xxx_idle_01.webp` |
| 服务端页面 | `server/art/`（与 `server/client.html` 同级） | `art/char_xxx_idle_01.webp` |

统一常量：`QM_ART.base = 'art/'`（见 `offline-shim.js` 的 `window.QM_ART`）。
前端一律用 `QM_ART.url(name)` / `QM_ART.get(name, cb)` 取图，禁止在业务代码里
写死 `file:///android_asset/...`、`http://8.138...`、`/offline/...`。
缺图时 `get()` 回调 `null`，UI 静默回退到 CSS 色块，不抛异常、不白屏。

## 2. 命名

```
char_<角色id>_<pose>[_<skin>]_<帧号>.webp
fx_<技能id>_<帧号>.webp
tile_<地块id>.webp
ui_<控件名>.webp
```

- 角色 id：小写字母 + 下划线，如 `gu_yue_1`、`hua_nu`。
- pose：`idle` / `attack` / `hurt` / `win` / `dead`。
- skin：可选，默认皮肤省略。
- 帧号：两位数字 `01`–`NN`，从 01 连续编号。
- 示例：`char_gu_yue_1_attack_03.webp`、`fx_qingsuo_01.webp`、`tile_qingmao.webp`。

## 3. 尺寸与格式

| 类别 | 基准尺寸 | 说明 |
|---|---|---|
| 角色立绘 | `512 × 768` | 透明底，人物居中偏下，左右各留 48px 安全边 |
| 攻击 / 技能特效 | `256 × 256` | 透明底，逐帧 sprite，圆心对齐 |
| 地块贴图 | `128 × 128` | 无缝拼接，四边不画描边 |
| UI 图标 | `96 × 96` | 透明底，单色可染色优先 |

- 统一 **WebP**（有损 q=85，透明通道保留）/ sRGB；确需兼容时同名提供 `.png`。
- 只出一套基准图，前端按 CSS 逻辑像素缩放，**不做 hdpi/xxhdpi 多套密度**。
- 单文件 ≤ 300 KB；首屏只预载 `idle` 首帧，其余按姿态懒加载。
- 原生 `ALLOW_EXT` 已补 `.webp`（见 `MainActivity.java`），联机热更目录同样可下发。

## 4. 铺量前的验收

1. 把一张 `char_gu_yue_1_idle_01.webp` 放进本目录，离线包真机进游戏，
   用 `QM_ART.get('char_gu_yue_1_idle_01.webp', cb)` 能拿到图；
2. 删掉该文件，UI 不报错、不白屏（缺图回退生效）；
3. 同一张图复制到联机工程 `server/art/` 与热更 `art/`，浏览器打开线上页也能显示。

三条都过，再按命名规范批量铺量。
