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

## 文档索引

| 文件 | 内容 |
|---|---|
| `部署说明.md` | 本机构建、安装、验收、零联网自检、目录结构、常见失败 |
| `改动清单.md` | 删除 / 重写 / 保留 / 新增逐文件清单，红线自检，回流边界 |
| `OFFLINE_离线自测说明.md` | 改哪里、存档导出、每轮三条反馈、已知边界 |
| `回流清单.md` | 备案后只回表现层与数值结论，不整体合并 |
| `app/src/main/assets/art/README.md` | 立绘尺寸 / 命名 / 加载路径规范 |

> ⚠️ 本地快照是**自测桩**，不是线上裁决复刻。掉落曲线、技能前摇等只回「结论」，
> 且必须联机包复验；不搬本包的任何代码。
