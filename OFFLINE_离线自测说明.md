# 蛊仙传 · 纯离线单机公测说明（备案期间公测与收集 bug）

> 按项目方 2026-12-04 指示：红线已解除，本包用于备案期间的公测与收集 bug。
> 仍**不上传后台 / 不自动上报 / 不合并进联机正式工程**。
> 构建与安装步骤见 `部署说明.md`；删除了什么、保留了什么见 `改动清单.md`。
> 本包由联网正式版快照 `e61fa69` 起步，包内所有联网代码已删除。

## 一、这个包是什么、不是什么

| | |
|---|---|
| **是** | 一个能装真机、可反复改前端表现层与数值的自测台：UI / 地块 / 镜头 / 点击反馈 / 动效 / 立绘 / 攻击特性都能在真机上看效果 |
| **是** | 纯本地：Manifest 零权限、无 INTERNET、无 WebSocket、无热更、无第三方 SDK、无签名校验；`send()` 只写本地日志并刷新本地快照 |
| **不是** | 线上裁决的复刻。本地快照是占位桩，战斗结果 / 掉落 / 境界推进不按线上规则运算 |
| **不是** | 联机正式版。本包无账号、无实名、无平台 SDK、无版本契约；公测资料由项目方另行准备 |

因此：**表现层改动可以照自测结果定稿；数值结论必须以联机包复验后再回流，且只回结论、不搬本包代码。**

## 二、链路（全在进程内）

```
点「进入单机版」
   → QM_OFFLINE.start()
   → snapshotFrame()（本地 JSON，字段沿用起点快照）
   → window.QM_RENDER_FRAME(m)（client.html 主脚本，原消息回调的 UI 部分）
   → render() / renderMap() / 面板 / 动效 / 点击反馈

任意业务脚本调用 send({type:...})
   → QM_OFFLINE.intent(o)
   → 记一条操作日志 + 再送一帧 snapshot + 轻 toast + 存档
```

全程没有连接对象、没有请求、没有回包解析，也没有系统网络权限。

## 三、并存与标识

| 项 | 值 |
|---|---|
| applicationId | `com.tencent.qingmao.offline`（debug / release 一致） |
| versionName / versionCode | `offline-0.6` / `23` |
| 签名 | 默认 `androiddebugkey`；配 CI Secrets 后可出正式签名包 |
| 默认产物 | `app/build/outputs/apk/debug/app-debug.apk`；配 CI 签名 Secrets 后可出 `app-release.apk` |
| App 名 | `蛊仙传 · 单机公测` |

## 四、随便改什么、改哪里

| 想改的 | 改哪里 | 备注 |
|---|---|---|
| 战斗手感 / 点击反馈 / 镜头 | `assets/client.html` 的 CSS、`render()` 相关片段、`qm011Fx` / `qm013Feel`；`QM_OFFLINE_TUNING` 的 `hitFlashMs / cameraShakeMs / moveAnimMs` | 改完重新 Build APK 装真机 |
| 数值节奏 / 技能前摇 / 掉落曲线 | `offline-shim.js` 的 `QM_OFFLINE_TUNING`（`attackWindupMs / comboWindowMs / dropCurve`），或工具条「调数值」按钮 | **只作为结论来源**，不是线上裁决 |
| 地块与 UI 视觉 | `assets/client.html` 的 CSS / `renderMap()`，同源 `engine.js` 的 `WORLD` 常量 | 本地快照用 `ENGINE.viewportOf()` 出真实地块 |
| 立绘与攻击特性 | 立绘已铺量在 `assets/art/`（152 张 WebP + `gu_index.js`）；改图鉴卡片 / 详情布局就改 `client.html` 的 `qmGuArtCss` / `renderCodex()` / `openCxDetail()` | 路径统一相对 `art/`，回流目标工程可直接复用；加新蛊只需放图 + 在 `gu_index.js` 加一条 |

改 `client.html` 时注意：`engine.js` → `offline-shim.js` → 业务脚本的加载顺序不能动；
`send()` 必须继续指向 `QM_OFFLINE.intent()`。

## 五、存档与导出

- 存档落在 `SharedPreferences("qm_offline_save")` 的 JSON（本地快照状态 + 每轮反馈），
  前端原有 `localStorage` 照旧可用；无原生桥时自动降级到 `localStorage`。
- 工具条「导出存档」走系统文件选择器（SAF），零存储权限，产物
  `danji-offline-save-<时间戳>.json`，含 `state / feedback / log / tuning / meta`。
- 「导入存档」把 JSON 读回并重载页面；「重置存档」清现场；「操作日志」看最近 20 条意图。
- 导出的 JSON **不含账号密码、地址、凭证、签名信息**，可用于内部复盘。

## 六、每轮反馈三条（录屏辅助）

工具条里三个输入框，点「保存本轮反馈」即落进本地存档，导出时一起带出：

1. **最别扭的操作** —— 哪一步手别扭、卡在哪、期望是什么；
2. **最爽的一击** —— 哪一下最带感，对应的动效 / 镜头参数；
3. **想改的数值** —— 具体数值 + 期望曲线（如「前摇 260→180ms」「掉落第 3 档 0.50→0.62」）。

每条自动附上当时的 `QM_OFFLINE_TUNING` 快照与最近 10 条操作日志。
**建议同步录屏**：三条文字 + 一段 15~30s 屏幕录制，回流时最省沟通成本。

模板见 `回流清单.md` 第六节。

## 七、公测收集 Bug（零上报）

```
运行错误 / 立绘或脚本加载失败 / 未处理 Promise
  → 只写进本机缓冲（最多 200 条）
  → 测试者点「导出 Bug 报告」→ 系统文件选择器生成 danji-bugreport-<时间戳>.json
  → 测试者手动回传（群 / 邮箱 / 表单，由项目方指定）
```

报告含 `meta.device`（机型 / Android 版本 / ABI / 版本号）、`bugs`、`recent_log`、
`feedback`、`tuning`；**不含** IMEI / ANDROID_ID / MAC / 账号 / 位置等标识符。
工具条「隐私说明」可随时重看纯本地说明；「清空错误日志」可归零。
首次启动会先弹两按钮隐私门控，同意前不加载页面、不建 JS 桥、不写业务数据。

> 若以后要改成自动回传，属于新增联网能力，需另开一轮并重新确认口径，本包不做。

## 八、已知边界

- 本地快照不裁决战斗与掉落，界面上的数值是占位；**数值结论必须联机包复验**。
- `engine.js` 本体保持起点不动（只改了头部注释），`INTEGRITY.json` / `BUILD_ID.json`
  已删除，本包不做任何版本契约或完整性校验。
- 业务脚本（摆摊 / 图鉴 / 聊天 / 开窍等 UI）保留，但它们调用的 `send()` 已全部落本地；
  本地桩只发 `toast / notice / snapshot`，其余消息分支不会被触发。
- 首次 Gradle 同步可能需要一次 Maven 解析 AGP 插件（构建期）；
  **运行期零出网**，装机后可直接开飞行模式验收。
- `.github/workflows/offline-apk.yml` 是本轮新增的**单机版打包 CI**（仅构建期联网）；
  推到 `lindebumianye/danjiw` 后自动出 APK，详见 `部署说明.md`。
  **本分支仍是单机专用，不合并进联机正式工程。**

> **0.6 续修**：原战斗面板复用（A 类本地帧发生器）、字段契约与三份 Bug 报告，
> 详见 `修复说明_06_战斗面板复用与字段契约.md`；本文的加载链路 / 零联网结论仍成立。
