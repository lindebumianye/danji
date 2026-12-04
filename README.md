# 蛊仙传 · 纯离线单机自测包（offline/selftest）

> 备案等待期内部使用，**不对外分发 / 不提审 / 不上传后台 / 不进任何正式产物**。
> 本分支永不推回上游仓库，永不合并进正式工程。

## 这是什么

从联网正式版快照 `e61fa69` 起步，把**包里所有联网有关的代码删除**后得到的
真机自测壳：用来随便改战斗手感、数值节奏、镜头 / 点击反馈、地块与 UI 视觉、
立绘与攻击特性，边改边录屏记反馈。

- `AndroidManifest.xml` **不申请任何权限**（连 `INTERNET` 都没有）；
- 没有热更底座、WebSocket、TapSDK、前台保活、隐私门控、完整性 / 签名校验；
- WebView 只从 `file:///android_asset/` 取资源，非 `file` 请求一律 404；
- 业务脚本里的 `send()` 改指向 `offline-shim.js` 的本地意图分发，全链路不出进程。

## 快速开始

```bash
# 取到分支（不推任何远端）
git checkout -b offline/selftest
git pull /绝对路径/danji-offline-selftest.bundle offline/selftest
```

Android Studio → **Build → Build Bundle(s) / APK(s) → Build APK(s) → debug**
→ `adb install -r app/build/outputs/apk/debug/app-debug.apk`。

| 项 | 值 |
|---|---|
| applicationId | `com.tencent.qingmao.offline` |
| versionName | `offline-0.1` |
| 签名 | Android 默认 `androiddebugkey` |
| 产物 | `app-debug.apk`（**绝不叫 `app-release.apk`**） |

## 立绘已接入（本轮）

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
| `部署说明.md` | 本机构建、安装、验收、零联网自检、目录结构、常见失败；含 GitHub 打包与 Tap 公测的边界说明 |
| `改动清单.md` | 删除 / 重写 / 保留 / 新增逐文件清单，红线自检，回流边界 |
| `立绘来源与处理说明.md` | 源仓库核对、选取/排除清单、转码方法、加载链路 |
| `OFFLINE_离线自测说明.md` | 改哪里、存档导出、每轮三条反馈、已知边界 |
| `回流清单.md` | 备案后只回表现层与数值结论，不整体合并 |
| `app/src/main/assets/art/README.md` | 立绘规范与 152 张成品清单 |

> ⚠️ 本地快照是**自测桩**，不是线上裁决复刻。掉落曲线、技能前摇等只回「结论」，
> 且必须联机包复验；不搬本包的任何代码。
