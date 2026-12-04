# 蛊仙传 · 非联网单机自测旁路（备案等待期内部使用）

> **不对外分发 / 不提审 / 不上传后台 / 不进 Actions 正式产物。**
> 起点：`lindebumianye/danji` 的 `main` 快照 `e61fa69`；所有改动只在
> 本分支 `offline/selftest` 上 commit，永不 merge / PR 回上游。

## 一、这个包是什么、不是什么

| | |
|---|---|
| **是** | 一个能装真机、可反复改前端表现层与数值的自测台：UI / 地块 / 镜头 / 点击反馈 / 动效 / 立绘 / 攻击特性都能在真机上看效果 |
| **是** | 零出网：不连 8787、不拉热更、不初始化 TapSDK、不读 `filesDir/web/current` |
| **不是** | 服务端裁决的复刻。本地假服务端只回「已记录 + 刷新快照」，战斗结果 / 掉落 / 境界推进不按线上规则运算 |
| **不是** | 可提审、可分发的版本。隐私门控被旁路、完整性校验被旁路、TapSDK 未初始化 |

因此：**表现层改动可以照着自测结果定稿；数值结论必须以联机包复验后再回流，且只回「结论」不搬这套桩代码。**

## 二、OFFLINE_MODE 一处开关，四处旁路

总开关在 `gradle.properties` 的 `QM_OFFLINE_MODE=true`，编译期注入
`BuildConfig.QM_OFFLINE_MODE`，由 `OfflineConfig.java` 统一读取。
把它改成 `false`，整包行为退回联机正式版（便于 A/B 对比，不用删代码）。

| 旁路点 | 位置 | 行为 |
|---|---|---|
| 页面入口 | `MainActivity.loadGame()` | 直接 `web.loadUrl("file:///android_asset/client.html")`；不做热更自检、不起 `checkHotfix` 线程 |
| 资源 | `LocalClient.shouldInterceptRequest()` | 只认 `file:///android_asset/*`，从 APK 内置 assets 供资源；**非 file 请求一律 404**，热更目录完全不读 |
| WebSocket | `offline-shim.js` | `window.WebSocket` 换成本地替身 `OfflineSocket`；原有 `send / wrapMsg / snapshot 渲染`链路照常跑，回包来自本机 |
| TapSDK / 隐私门控 | `MainActivity.runPrivacyGate()` | `PrivacyGate.java` **一行未删**，离线时只是不调用；`TapBridge.initOnce` / `QmForegroundService.start` 均跳过，前端 `tapConfigured()` 返回 false |
| 完整性校验 | `MainActivity.verifyIntegrity()` | debug + androiddebugkey，且 `engine.js` 会被反复改数值，指纹与基线都不适用，直接旁路 |

`PrivacyGate.show(...)` 与两按钮逻辑原样保留在文件里；把
`OfflineConfig.BYPASS_PRIVACY_GATE` 改成 `false` 即可回归门控验收。

## 三、并存与标识

| 项 | 值 |
|---|---|
| applicationId | `com.tencent.qingmao.offline`（debug 构建加 `.offline` 后缀） |
| versionName | `offline-0.1`（前端 `build_id` 仍 `v0.1.5`，版本契约不漂移） |
| versionCode | 18（沿用起点） |
| App 名 | `蛊仙传 · 离线自测` |
| 签名 | Android 默认 `androiddebugkey`，**不碰 .jks / Secrets / 后台签名 MD5** |
| 产物 | `app/build/outputs/apk/debug/app-debug.apk`，**绝不叫 `app-release.apk`** |

硬编码包名处已同步：`QmForegroundService` 新增 `stopAction(Context)`，按
`getPackageName()` 动态生成 action，`ACTION_STOP` 常量名保留（不破坏版本契约校验），
值不再写死包名（这一项属于可回流的无害修正）。

## 四、本机构建（不用 Actions）

1. 取到分支（见 `回流清单.md` 的 `git pull` 命令），用 Android Studio 打开本仓库；
2. 确认 `gradle.properties` 里 `QM_OFFLINE_MODE=true`、`QM_APP_VERSION_NAME=offline-0.1`；
3. 菜单 **Build → Build Bundle(s) / APK(s) → Build APK(s)**，选 **debug**；
4. 产物 `app/build/outputs/apk/debug/app-debug.apk`，`adb install -r` 装真机；
5. 与正式包图标并存，名字带「离线自测」，不会互相覆盖。

构建期 Gradle 仍会解析 TapSDK 依赖（代码保留、只是不初始化）；这是构建期 Maven 拉取，
不是运行期出网。若本机无网且无缓存，可临时注释 `app/build.gradle` 的两行
`implementation 'com.taptap.sdk:...'` 后再 Build（仅本机自测，不提交）。

## 五、装完后先做这四条验收

1. **关 WiFi / 开飞行模式**，打开 App：不弹隐私弹窗，直接出登录页；
2. 服务器地址框显示 `offline://local` 且不可编辑，「恢复内置地址」隐藏；
3. 登录表单已预填 `offline / 自测蛊师`（可直接改），点「进入离线自测」→ 出地图、
   状态栏显示「离线自测」、右上角出现工具条；
4. 随便点地块 / 按钮：有 toast「[离线桩] xxx 已记录」，`adb logcat` 无任何 `8.138.91.66` / `8787` / `hotfix` 请求。

## 六、随便改什么、改哪里

| 想改的 | 改哪里 | 备注 |
|---|---|---|
| 战斗手感 / 点击反馈 / 镜头 | `assets/client.html` 里的动效、CSS、`render()` 相关片段；`QM_OFFLINE_TUNING` 的 `hitFlashMs / cameraShakeMs / moveAnimMs` | 真机即时可见，改完重新 Build APK |
| 数值节奏 / 技能前摇 / 掉落曲线 | `offline-shim.js` 的 `QM_OFFLINE_TUNING`（`attackWindupMs / comboWindowMs / dropCurve`），或工具条「调数值」按钮 | **只作为结论来源**，不是线上裁决 |
| 地块与 UI 视觉 | `assets/client.html` 的 CSS / `renderMap()`，同源 `engine.js` 的 `WORLD` 常量 | 离线快照用 `ENGINE.viewportOf()` 出真实地块 |
| 立绘与攻击特性 | 先按 `assets/art/README.md` 的规范命名 / 尺寸 / 路径，再铺量 | 路径统一 `art/`，正式版与热更 v0.1.6+ 共用，**不绑死单机版** |

## 七、存档与导出

- 存档落在 `SharedPreferences("qm_offline_save")` 的 JSON（本机假世界状态 + 每轮反馈），
  前端原有 `localStorage` 照旧可用；无原生桥时自动降级到 `localStorage`。
- 工具条「导出存档」走系统文件选择器（SAF），零存储权限，产物
  `danji-offline-save-<时间戳>.json`，含 `state / feedback / meta` 三段。
- 「导入存档」把 JSON 读回并重载页面；「重置存档」清现场；「操作日志」看最近 20 条意图。
- 导出的 JSON **不含账号密码、邀请码、服务端地址、签名信息**，可放心用于内部复盘。

## 八、每轮反馈三条（录屏辅助）

工具条里三个输入框，点「保存本轮反馈」即落进本地存档，导出时一起带出：

1. **最别扭的操作** —— 哪一步手别扭、卡在哪、期望是什么；
2. **最爽的一击** —— 哪一下最带感，对应的动效 / 音效 / 镜头参数；
3. **想改的数值** —— 具体数值 + 期望曲线（如「前摇 260→180ms」「掉落第 3 档 0.50→0.62」）。

每条自动附上当时的 `QM_OFFLINE_TUNING` 快照与最近 10 条操作日志。
**建议同步录屏**：三条文字 + 一段 15~30s 屏幕录制，回流时最省沟通成本。

## 九、已知边界

- 本地假服务端不裁决战斗与掉落，界面上的数值是占位；**数值结论必须联机包复验**。
- `engine.js` / `自创蛊_算法.js` 保持起点不动，所以 `INTEGRITY.json` 基线无需改；
  若以后给离线包配了签名指纹，记得同步基线或继续旁路完整性校验。
- `BUILD_ID.json` 的 `build_id / base / patch` 保持 `v0.1.5` 不动，只把默认地址字段
  指向本地页面；离线包不会读它去发起连接。
- `.github/workflows/build-apk.yml` 原样保留（其 push 触发仅 `main/master`）。
  **本分支不得设为任何启用该 workflow 仓库的 main/master**；离线包只在本机
  AS Build，不依赖 Actions。本仓库的 `origin` push 地址已被禁用。
