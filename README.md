# 蛊仙传 · 纯离线单机公测包（offline/selftest）

> 按项目方 2026-12-04 指示：解除此前「不推上游 / 不进 CI 产物 / 不提审 / 不对外分发」红线，
> 备案期间用**纯单机包做公测并收集 bug**，目标仓库 `lindebumianye/danjiw`。
>
> **零联网底线不变**：APK 内零权限、零联网代码、零第三方 SDK、零热更、零埋点上报；
> 所有数据只存本机，只有用户主动导出才生成文件。
> 备案状态：未办妥；按项目方判断纯离线单机公测无需备案（以平台审核要求为准）。

## 这是什么

从联网正式版快照 `e61fa69` 起步，把**包里所有联网有关的代码删除**后得到的纯离线单机包。

- `AndroidManifest.xml` **不申请任何权限**（连 `INTERNET` 都没有）；
- 无热更底座、无长连接、无第三方登录、无前台保活、无完整性校验、无埋点上报；
- 新增**纯本地**隐私门控（两按钮，同意前不加载页面 / 不建 JS 桥 / 不写业务数据）；
- WebView 只从 `file:///android_asset/` 取资源，非 `file` 请求一律 404；
- `send()` 指向 `offline-shim.js` 的本地意图分发，全链路不出进程；
- 公测 Bug 收集只写本机缓冲，点「导出 Bug 报告」才生成 JSON，手动回传，绝不自动发送。

## 快速开始

```bash
# 取到分支
git checkout -b offline/selftest
git pull /绝对路径/danji-offline-selftest.bundle offline/selftest

# 推到单机版专用仓库（推 main 即触发 Actions 打包）
git remote remove origin
git remote add origin https://github.com/lindebumianye/danjiw.git
git push -u origin HEAD:refs/heads/main
```

本机构建：Android Studio → **Build → Build Bundle(s) / APK(s) → Build APK(s) → debug**
→ `adb install -r app/build/outputs/apk/debug/app-debug.apk`。

| 项 | 值 |
|---|---|
| applicationId | `com.tencent.qingmao.offline`（debug / release 一致） |
| versionName / versionCode | `offline-0.6` / `23` |
| App 名 | `蛊仙传 · 单机公测` |
| 默认签名 | Android 默认 `androiddebugkey`；配仓库 Secrets 后可出正式签名 release |
| 默认产物 | `app-debug.apk`（CI artifact 同款） |

## 0.6 修复（本轮 · 与「数值不对」合并一张单）

- **圈定 A 类**：原战斗容器 / 渲染函数全在，只是没有帧序列喂进去；第 6 项 B 类不执行。
- **原面板复用**：删临时简版 modal，补 `QM_OFFLINE.emitBattleFrame()`，回合结算拆成
  6 类事件（回合开始 / 出手 / 伤害 / 对手血量 / 技能可用态 / 结算），以联机版同形
  `snapshot` 帧逐帧喂回 `renderFight / renderBattleStage / actPanelBuild / btFloat`；
  220ms rAF 窗口内跑、空闲停帧、不污染移动 `animHistory`。
- **字段契约**：`FIELD_CONTRACT` / `playerBase` / `playerNow` / `lastSettlement`
  （补 `battleRounds` 与每帧摘要 `frameSummary`）同一份来源。
- **三份报告**：登录态 / 主界面态 / **战斗态（进入战斗跑完 ≥2 回合后导出）**；
  验收补「联机版战斗面板截图 vs 单机修复后截图」对照。
- 附带修正：真机两份报告都显示工具条展开 `330×259 @x462 y49` 压住地图，现所有状态强制贴右下。

详见 `修复说明_06_战斗面板复用与字段契约.md`。

## 0.5 修复（上一轮）

- **玩法内容接上**：NPC / 怪格交互、8 张本地悬赏任务（描述 / 目标 / 奖励 / 完成态）、
  本地战斗回合结算写存档、开窍大典复用 `#kai` 容器可见流程；全部走 `QM_OFFLINE.intent()`，零服务端帧。
- **视图与遮挡**：登录态只显示登录卡（`qm-phase-login` 终于被 JS 打上）、删重复「注 册 / 登 录」横幅、
  人物面板三按钮 sticky 可见可点、工具条冷启动强制折叠贴边、大地图画布显示时重算尺寸。
- **屏中日志**：移动不再弹 toast / 写可见日志 / 状态条；`window.onerror`、资源失败、
  `animHistory`、`tuningConsumed` 采集一字未关。
- **两份报告**：登录态与主界面态各可导出，meta 带 `viewState / phase / localContent`。

详见 `修复说明_05_玩法内容与视图.md`。

## 0.4 修复（更早基线）

- **瞬移 → 逐格移动**：`move_path` 先按 Bresenham 展开逐格路径，再在 `moveAnimMs=220` 窗口内用
  `requestAnimationFrame` 做 ease 插值，**每帧调 `render()`**；实测 220ms 画 13 帧，空闲停帧。
- **不再常驻耗电**：只在动画窗口跑 rAF；页面隐藏 / 隐私未同意一律不启动；空闲零帧。
- **调参真正生效**：`hitFlashMs` / `cameraShakeMs` / `attackWindupMs` 各自的窗口内被消费。
- **布局**：反馈面板**强制默认折叠**成贴右下小胶囊（旧存档的展开状态不再生效），可展开、
  可拖动、位置记忆；`mapGrid` 铺满可用宽度；`bmCanvas` 显示时按容器重算尺寸。
- **图鉴**：卡片兜底 CSS 保证立绘与蛊名可见，去掉 lazy，统计文案改「离线图鉴 · 共 152 条」。
- **诊断**：Bug 报告新增 `animFrames` / `posFrom` / `posTo` / `frameIntervalMs` /
  `frameIntervalsMs` / `animHistory` / `tuningConsumed` / `diagnostics.anim`。

详见 `修复说明_04_逐格动画与布局.md`。

## 0.3 修复（更早基线）

- **界面乱 / 什么都操作不了**：根因是 `guRefine:{}` 空对象误触发 `z-index:13200` 的假炼化浮层，已根除；
- **地图很空**：出生点从全草地的 `(30,30)` 改到青茅山寨 `(80,120)`（7 种地形），并补已探索位图 / 标记 / 委托；
- **点格子不移动**：`move_path` 现在真正改本地快照并重发帧；
- **反馈面板**：默认收缩成小胶囊，可展开、可随意拖动、位置记忆，不再压住小地图；
- **诊断**：早期错误监听提到 head 最前，Bug 报告新增帧计数 / readyState / 容器宽高 / canvas 尺寸 / 资源失败清单。

详见 `排查结论与修复说明.md`。

## 立绘与图鉴

从 `lindebumianye/shiny-garbanzo` 的 `立绘/` 取 **152 张蛊虫立绘**（一转 48 / 二转 104），
转码为 `360×360` WebP 放进 `app/src/main/assets/art/`，配 `gu_index.js` 中文蛊名索引。

- 图鉴蛊虫页：**立绘在上、蛊名在下**，点立绘或整张卡进详情；
- 蛊虫详情：**左文右图**，右侧显示该蛊立绘；背包「蛊虫介绍」同样右图；
- 工具条「立绘自检」抽检 4 张并回报索引总数；缺图自动占位，不白屏；
- 路径统一相对 `art/`，正式工程可整体复用，不绑死单机版。

详见 `立绘来源与处理说明.md` 与 `app/src/main/assets/art/README.md`。

## 文档索引

| 文件 | 内容 |
|---|---|
| `修复说明_06_战斗面板复用与字段契约.md` | **本轮主说明**：A/B 圈定 / 两份真机报告判读 / 原面板帧驱动 / 字段契约 / 三份报告 / 验收对照 |
| `战斗面板字段与布局对照_示意图.png` | 联机版 vs 修复后字段/布局**示意图**（非真机截图） |
| `Bug报告样例_06_登录态/主界面态/战斗态_沙盒模拟.json` | 三份**沙盒模拟**报告（非真机），战斗态含 6 类事件帧摘要 |
| `修复说明_05_玩法内容与视图.md` | 0.5 基线：9 项结论 / 玩法闭环 / 视图切换 / 附件与远端 CI 说明 |
| `视图切换与玩法闭环_示意图.png` | 示意图（非真机截图 / 非录屏） |
| `Bug报告样例_05_登录态_沙盒模拟.json` / `Bug报告样例_05_主界面态_沙盒模拟.json` | 两份沙盒模拟报告（非真机），含 `viewState / localContent / containers` |
| `修复说明_04_逐格动画与布局.md` | 0.4 基线：逐格动画 / 布局 / 诊断三项 |
| `逐格动画帧序列_示意图.png` | 220ms 帧序列示意图（非录屏 / 非真机截图） |
| `排查结论与修复说明.md` | 0.3 基线逐条排查结论与改动清单 |
| `部署说明.md` | **主文档**：推送 danjiw → CI 打包 → 安装 → 验收 → 公测收 bug → 零联网自检 → 红线状态 |
| `改动清单.md` | 逐文件删除 / 重写 / 保留 / 新增清单，本轮公测改造，回流边界 |
| `立绘来源与处理说明.md` | 源仓库核对、选取/排除清单、转码方法、加载链路 |
| `OFFLINE_离线自测说明.md` | 改哪里、存档导出、三条反馈、Bug 报告、已知边界 |
| `回流清单.md` | 备案后只回表现层与数值结论，不整体合并 |
| `app/src/main/assets/art/README.md` | 立绘规范与 152 张成品清单 |

> ⚠️ 本地快照是**自测桩**，不是线上裁决复刻。掉落曲线、技能前摇等只回「结论」，
> 且必须在正式工程复验；不搬本包的任何代码。
