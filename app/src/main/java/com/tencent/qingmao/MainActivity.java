package com.tencent.qingmao;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Base64;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.SigningInfo;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.view.Choreographer;
import java.util.Locale;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * 蛊仙传 · 联机版安卓壳（v0.1.0 热更新底座）
 *
 * 页面资源优先取 filesDir/web/current/（热更新），没有则回退 APK 内置 assets/。
 * 热更新清单走 RSA 签名 + 逐文件 sha256 + 双目录原子切换 + 启动自检回滚，
 * 私钥永不打包；原生层（本文件 / Manifest / 签名）不变时前端可无限次热更。
 *
 * ===== D 档 / 6b 新增（原生层，需重编译重签重审）=====
 *  · 前台保活 QmForegroundService：切后台不再只靠服务端 2 分钟宽限
 *  · 完整性校验：APK 签名证书 SHA-256 指纹 + 内置 assets 确定性规则基线
 *  · 单调时钟 / VSYNC 帧节拍桥：QMApp.monotonicNow() / window.QM_VSYNC
 *  · 服务器地址 / 邀请码下发：manifest payload 的 server_url、invite_code
 *    （已在 RSA 签名覆盖范围内，换机不用重发 APK）
 *  · 热更版本防降级：下发版本 <= 内置版本时不覆盖 APK 内置前端
 *
 * ===== Tap 登录接入（在 6b 之上叠加）=====
 *  · 首次启动 PrivacyGate：只有「确认」「拒绝」两个按钮，决策落盘前
 *    **不加载 WebView / 不初始化 TapSDK / 不拉热更 / 不申请权限**。
 *    WebView 一旦加载，client.html 的 qm014 埋点就会上报 telemetry → 同意前已采集。
 *  · 「拒绝」不清自建入口：不初始化 TapSDK，游戏照常加载，双轨兜底。
 *  · 通知权限在同意之后另弹一个同样只有两按钮的原因说明，才向系统申请。
 */
public class MainActivity extends Activity {

    private static final String HOST = "qm.local";
    /** 离线自测包直接读 file:///android_asset/；联机正式版仍走 http://qm.local/ 拦截 */
    private static final String BASE = OfflineConfig.BASE_URL;
    /** 允许从 current/assets 提供的资源后缀（禁止目录穿越与私钥/脚本外泄）
     *  .webp：立绘规范新增，属表现层回流项，联机热更目录同样可下发 */
    private static final Set<String> ALLOW_EXT = new HashSet<>(Arrays.asList(
            ".html", ".js", ".json", ".css", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff2", ".webp"));

    /** 热更新公钥（X.509 SubjectPublicKeyInfo / DER / base64）；私钥只在出包机 tools/hotfix_keys/ */
    private static final String HOTFIX_PUB =
        ""
        + "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAxru3Wk3vLpS7lR0LQrCl"
        + "dNpFx+XHz0It4NNoQNdqttNthStvOhIQ1ehR8JKvRLrwPVMYqXMON917PYFJzbQ+"
        + "5UhiHCgl9HZB+imBR5xQ5PICe+inaMdo43dah11Fii9uKULooZgAC2UUeNxIqVn2"
        + "AYps2yioULNjx1nyL/JvsKCCM4h3sra+DDukMvOTWNc1ZGaZ3EngAHd3sbStaViR"
        + "Yc9cUbYMg6oxkrQ5SUJgA72YoaGYkRf3gZ9ADn2bjNsda0Q1aDXjfrYRNYZ1CK91"
        + "INP9S8ptjO3wLSGXMSJKZBsBf4K0Q7ea3qih5IRelcB4Cu7wa/uSZaZZJ0bUCLAt"
        + "7QIDAQAB";

    private static final String PREF = "qm_hotfix";
    private static final String K_APPLIED = "applied";
    private static final String K_PENDING = "pending_verify";
    private static final String K_STATUS = "status";
    /** Tap v4 闭环：记录上次运行过的 versionCode，原生升级后强制回退内置前端 */
    private static final String K_NATIVE_CODE = "native_code";
    /** D 档：服务端下发（RSA 签名清单内）覆盖编译期默认值 */
    private static final String K_SERVER_URL = "qm_server_url";
    private static final String K_INVITE_CODE = "qm_invite_code";

    private WebView web;
    private SharedPreferences prefs;
    private volatile String hotfixStatus = "内置版本";
    private volatile String hotfixVersion = BuildConfig.QM_APP_VERSION;
    /** D 档：完整性校验结果 / VSYNC 帧节拍观测 */
    private volatile boolean privacyAccepted = false;
    private volatile boolean integrityOk = true;
    private volatile String integrityStatus = "未校验";
    private Choreographer choreographer;
    private Choreographer.FrameCallback frameCb;
    private long frameCount = 0, slowFrames = 0, lastFrameNs = 0, windowStartNs = 0;
    /** 离线自测：系统文件选择器（SAF）导出 / 导入存档，零存储权限 */
    private static final int REQ_EXPORT_SAVE = 7701;
    private static final int REQ_IMPORT_SAVE = 7702;
    private String pendingExportJson = null;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREF, MODE_PRIVATE);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0e1114"));
        setContentView(web);
        hideSystemUI();
        web.setOnSystemUiVisibilityChangeListener(v -> { if (v == 0) hideSystemUI(); });

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        // 离线自测：页面与 engine.js / offline-shim.js / art/ 全部来自 file:///android_asset/。
        // 只放行本地 file 读取，不打开任何网络通道（shouldInterceptRequest 里非 file 一律 404）。
        if (OfflineConfig.OFFLINE_MODE) {
            s.setAllowFileAccess(true);
            s.setAllowFileAccessFromFileURLs(true);
            s.setAllowUniversalAccessFromFileURLs(true);
        }
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        // 明文 WebSocket 与 TLS WebSocket 都放行，避免不同服务器地址下出现连接错误
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        s.setUserAgentString(s.getUserAgentString() + " QingMao/" + BuildConfig.QM_APP_VERSION);

        web.addJavascriptInterface(new QmBridge(), "QMApp");
        web.setWebViewClient(new LocalClient());
        web.setWebChromeClient(new WebChromeClient());

        // ===== 首次隐私门控 =====
        // 同意前：不加载 WebView（否则 qm014 埋点会开始上报 telemetry）、
        // 不初始化 TapSDK、不拉热更、不申请任何权限、不启动前台服务。
        verifyIntegrity();
        runPrivacyGate();
    }

    private void runPrivacyGate() {
        if (!integrityOk) { showIntegrityErrorPage(); return; }
        /* 离线自测旁路：PrivacyGate.java 一行未删，只是不调用它。
           · 不弹合规弹窗（内部自测包，不对外分发、不提审）
           · privacyAccepted 保持 false → 不伪造「已同意」，前端据此隐藏 Tap 入口、丢 telemetry
           · 不初始化 TapSDK、不启前台保活（保活是为长连接服务的）
           把 OfflineConfig.BYPASS_PRIVACY_GATE 改成 false 即可回归两按钮门控验收。 */
        if (OfflineConfig.OFFLINE_MODE && OfflineConfig.BYPASS_PRIVACY_GATE) {
            privacyAccepted = false;
            TapBridge.setPrivacyAccepted(false);
            setupVsync();
            loadGame();
            return;
        }
        PrivacyGate.show(this, accepted -> {
            privacyAccepted = accepted;
            TapBridge.setPrivacyAccepted(accepted);
            if (accepted) TapBridge.initOnce(this);   // 同意后 / 主线程 / 只一次
            setupVsync();
            QmForegroundService.start(this);
            loadGame();
            // 通知权限：先说明原因（同样只有「确认」「拒绝」两按钮），同意才向系统申请
            if (accepted && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                    && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) {
                web.post(() -> PrivacyGate.showPermissionReason(MainActivity.this, ok -> {
                    if (ok) requestNotificationPermission();
                }));
            }
        });
    }

    private void loadGame() {
        /* 离线自测唯一入口：直接加载 APK 内置页面。
           不读 filesDir/web/current、不做启动自检、不起 checkHotfix 线程、不碰 8787。 */
        if (OfflineConfig.OFFLINE_MODE) {
            hotfixVersion = BuildConfig.QM_APP_VERSION;
            hotfixStatus = "离线自测 · 热更已跳过";
            web.loadUrl("file:///android_asset/client.html");
            return;
        }
        // —— 启动自检：上一版热更加载后若没走到 hotfixHealthy()，说明崩了，立即回退 ——
        if (prefs.getBoolean(K_PENDING, false)) {
            deleteDir(currentDir());
            prefs.edit().remove(K_APPLIED).putBoolean(K_PENDING, false)
                    .putString(K_STATUS, "上一版热更异常，已回退内置版本").apply();
            hotfixStatus = "已回退内置版本（上版异常）";
        }
        // ===== Tap v4 闭环：原生升级后强制回退 APK 内置前端 =====
        // 本轮按发布边界不 bump 热更（线上仍 v0.1.5），但 APK 内置 client.html 已换成
        // 「整包 Access Token」新前端。若手机里还留着旧 v0.1.5 热更缓存，
        // checkHotfix 会因 ver.equals(applied0) 直接 return，WebView 会一直加载旧前端，
        // 点 Tap 登录仍会看到 pending 降级。这里只在 versionCode 变大时清一次：
        //  · 老包 code 17 没有这段逻辑，照常用它自己的热更（验收判据 7）
        //  · 新包回退内置后，checkHotfix 的「ver <= 内置版本」分支会跳过下载
        //  · 线上 hotfix/、manifest.json、v0.1.5.zip 一行都不用动
        int lastNative = prefs.getInt(K_NATIVE_CODE, 0);
        if (lastNative < BuildConfig.VERSION_CODE) {
            deleteDir(currentDir());
            prefs.edit().remove(K_APPLIED)
                    .putBoolean(K_PENDING, false)
                    .putInt(K_NATIVE_CODE, BuildConfig.VERSION_CODE)
                    .putString(K_STATUS, "原生升级后回退内置版本").apply();
            hotfixStatus = "内置版本（原生升级后重置）";
        }
        String applied = prefs.getString(K_APPLIED, "");
        if (!applied.isEmpty()) { hotfixVersion = applied; hotfixStatus = "热更 " + applied; }
        else hotfixVersion = BuildConfig.QM_APP_VERSION;

        web.loadUrl(BASE + "client.html");
        new Thread(this::checkHotfix, "qm-hotfix").start();
    }

    private void showIntegrityErrorPage() {
        // 校验失败：绝不加载游戏，也不拉热更（避免用热更掩盖被改的包）
        String why = integrityStatus.replace("<", "&lt;").replace("'", "&#39;");
        String page = "<!doctype html><html><head><meta charset='utf-8'></head>"
            + "<body style='background:#0e1114;color:#e7edf0;font:16px/1.8 sans-serif;padding:28px'>"
            + "<h2 style='color:#ff6b6b'>蛊仙传 · 已停止加载</h2>"
            + "<p>内核完整性校验未通过，本包可能被二次签名或改动。</p>"
            + "<p style='color:#8b969d'>" + why + "</p>"
            + "<p style='color:#8b969d'>请从官方渠道重新下载安装。</p>"
            + "</body></html>";
        web.loadDataWithBaseURL(BASE, page, "text/html", "utf-8", null);
        setStatus(integrityStatus);
    }

    private File webRoot() { return new File(getFilesDir(), "web"); }
    private File currentDir() { return new File(webRoot(), "current"); }
    private File pendingDir() { return new File(webRoot(), "pending"); }

    /** 从内置 ws:// 地址推导热更源；换机只改 QM_SERVER_URL 即可，不用改原生代码 */
    private String hotfixBase() {
        try {
            Uri u = Uri.parse(BuildConfig.QM_SERVER_URL);
            String h = u.getHost();
            int p = u.getPort();
            if (h == null || h.isEmpty()) return null;
            return "http://" + h + (p > 0 ? ":" + p : "") + "/hotfix/";
        } catch (Exception e) { return null; }
    }

    private static byte[] readAll(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[8192]; int n;
        while ((n = in.read(b)) > 0) o.write(b, 0, n);
        return o.toByteArray();
    }
    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format("%02x", x & 0xff));
        return s.toString();
    }
    private static String sha256(byte[] b) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(b));
    }
    private static void deleteDir(File d) {
        if (d == null || !d.exists()) return;
        File[] fs = d.listFiles();
        if (fs != null) for (File f : fs) { if (f.isDirectory()) deleteDir(f); else f.delete(); }
        d.delete();
    }
    private static boolean endsAllowed(String n) {
        String l = n.toLowerCase();
        for (String e : ALLOW_EXT) if (l.endsWith(e)) return true;
        return false;
    }
    private static boolean safeName(String n) {
        return n != null && !n.isEmpty() && !n.contains("/") && !n.contains("\\")
                && !n.contains("..") && endsAllowed(n) && !n.startsWith("private");
    }

    /** 离线自测：允许 assets 根级文件 + art/ 一级资源，仍拒绝目录穿越。
     *  art/xxx.webp 这条路径在离线包、联机 APK 内置与热更 v0.1.6+ 中完全一致。 */
    private static boolean safeAssetPath(String n) {
        if (n == null || n.isEmpty() || n.contains("..") || n.contains("\\")
                || n.startsWith("/") || n.startsWith("private")) return false;
        if (safeName(n)) return true;
        return n.startsWith("art/") && n.indexOf('/') == 3
                && n.lastIndexOf('/') == 3 && endsAllowed(n);
    }

    private PublicKey publicKey() throws Exception {
        byte[] der = Base64.decode(HOTFIX_PUB, Base64.DEFAULT);
        return KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(der));
    }

    /** 后台拉清单 → 验签 → 下载 → 校验 → 原子切换 → reload */
    private void checkHotfix() {
        String base = hotfixBase();
        if (base == null) { setStatus("热更源不可用，使用内置版本"); return; }
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(base + "manifest.json").openConnection();
            c.setConnectTimeout(6000); c.setReadTimeout(8000);
            c.setRequestProperty("Cache-Control", "no-cache");
            if (c.getResponseCode() != 200) { setStatus("热更清单不可达，使用内置版本"); return; }
            byte[] raw = readAll(c.getInputStream());
            JSONObject man = new JSONObject(new String(raw, "UTF-8"));
            String payload = man.getString("payload");
            String sig = man.getString("sig");
            Signature vf = Signature.getInstance("SHA256withRSA");
            vf.initVerify(publicKey());
            vf.update(payload.getBytes("UTF-8"));
            if (!vf.verify(Base64.decode(sig, Base64.DEFAULT))) {
                setStatus("热更签名校验失败，已拒绝"); return;
            }
            JSONObject o = new JSONObject(payload);
            // D 档 / 6b：地址与邀请码下发（在 RSA 签名覆盖内，换机不用重发 APK）。
            // 优先级：玩家手动解锁 > 这里下发 > 编译期 gradle.properties。
            String su = o.optString("server_url", "");
            if (su.startsWith("ws://") && su.length() < 200 && !su.contains(" ")
                    && !su.contains("..")) {
                prefs.edit().putString(K_SERVER_URL, su).apply();
            }
            String ic = o.optString("invite_code", "");
            if (!ic.isEmpty() && ic.length() < 80 && !ic.contains("<")) {
                prefs.edit().putString(K_INVITE_CODE, ic).apply();
            }
            if (o.optBoolean("disabled", false)) {
                deleteDir(currentDir());
                prefs.edit().remove(K_APPLIED).putBoolean(K_PENDING, false).apply();
                hotfixVersion = BuildConfig.QM_APP_VERSION;
                setStatus("热更已停用，回退内置版本");
                reload(); return;
            }
            int minNative = o.optInt("min_native", 1);
            if (minNative > BuildConfig.VERSION_CODE) { setStatus("本壳版本过旧，跳过热更"); return; }
            String ver = o.getString("version");
            String applied0 = prefs.getString(K_APPLIED, "");
            if (ver.equals(applied0)) { setStatus("已是最新 " + ver); return; }
            // D 档：热更不得把 APK 内置的新前端降级成旧版
            //（例：内置 v0.1.5、服务端仍挂 v0.1.4 清单时，直接跳过下载）
            if (applied0.isEmpty() && patchNum(ver) <= patchNum(BuildConfig.QM_APP_VERSION)) {
                setStatus("内置版本已最新 " + BuildConfig.QM_APP_VERSION); return;
            }
            String zipName = o.optString("zip", "");
            if (zipName.isEmpty() || !zipName.endsWith(".zip") || zipName.contains("/") || zipName.contains("..")) {
                setStatus("基线 " + ver + "（无热更包）"); return;
            }
            String zipSha = o.optString("zip_sha256", "");
            HttpURLConnection z = (HttpURLConnection) new URL(base + zipName).openConnection();
            z.setConnectTimeout(8000); z.setReadTimeout(20000);
            if (z.getResponseCode() != 200) { setStatus("热更包下载失败，使用内置版本"); return; }
            byte[] zb = readAll(z.getInputStream());
            if (!sha256(zb).equals(zipSha)) { setStatus("热更包 sha256 不符，已拒绝"); return; }

            // 解压到 pending，逐文件校验
            File pd = pendingDir(); deleteDir(pd); pd.mkdirs();
            Map<String, String> want = new HashMap<>();
            org.json.JSONArray fs = o.optJSONArray("files");
            if (fs != null) for (int i = 0; i < fs.length(); i++) {
                JSONObject f = fs.getJSONObject(i);
                want.put(f.getString("path"), f.getString("sha256"));
            }
            ZipInputStream zin = new ZipInputStream(new ByteArrayInputStream(zb));
            ZipEntry e; int count = 0;
            while ((e = zin.getNextEntry()) != null) {
                String n = e.getName();
                if (!safeName(n) || !want.containsKey(n)) { zin.closeEntry(); continue; }
                byte[] data = readAll(zin);
                if (!sha256(data).equals(want.get(n))) {
                    zin.close(); deleteDir(pd); setStatus("热更文件校验失败，已拒绝"); return;
                }
                FileOutputStream out = new FileOutputStream(new File(pd, n));
                out.write(data); out.close(); count++; zin.closeEntry();
            }
            zin.close();
            if (count == 0 || count != want.size()) {
                deleteDir(pd); setStatus("热更文件不全，已拒绝"); return;
            }
            // 原子切换：current → backup，pending → current，失败回退
            File cd = currentDir(), bak = new File(webRoot(), "backup");
            deleteDir(bak);
            if (cd.exists() && !cd.renameTo(bak)) { deleteDir(pd); setStatus("切换失败，使用内置版本"); return; }
            if (!pd.renameTo(cd)) {
                if (bak.exists()) bak.renameTo(cd);
                deleteDir(pd); setStatus("切换失败，使用内置版本"); return;
            }
            deleteDir(bak);
            prefs.edit().putString(K_APPLIED, ver).putBoolean(K_PENDING, true).apply();
            hotfixVersion = ver;
            setStatus("已热更 " + ver);
            reload();
        } catch (Exception ex) {
            setStatus("热更检查异常，使用内置版本");
        } finally { if (c != null) c.disconnect(); }
    }

    // ======================= D 档 / 6b：完整性校验 =======================

    private static String normalizeSig(String s) {
        return (s == null ? "" : s.replace(":", "").replace(" ", "").trim().toLowerCase(Locale.US));
    }
    private static int patchNum(String v) {
        try { return Integer.parseInt(v.substring(v.lastIndexOf('.') + 1)); }
        catch (Exception e) { return 0; }
    }

    /** 主防线：APK 签名证书 SHA-256 指纹，防二次签名 / 改包重签。留空则不启用。 */
    private void verifyIntegrity() {
        // 离线自测包是 androiddebugkey 签的 debug 包，且 engine.js / client.html 会被反复改数值，
        // 签名指纹与内置基线都不适用；直接旁路，别把自测包卡死。
        if (OfflineConfig.OFFLINE_MODE) {
            integrityOk = true;
            integrityStatus = "离线自测包 · 完整性校验已旁路（debug + androiddebugkey）";
            return;
        }
        try {
            String expect = normalizeSig(BuildConfig.QM_EXPECTED_SIGNATURE_SHA256);
            if (expect.isEmpty()) { integrityStatus = "未启用（未配置签名指纹）"; return; }
            String actual = apkSignatureSha256();
            if (actual == null) {
                integrityOk = false; integrityStatus = "签名证书读取失败，已拒绝加载";
            } else if (!expect.equals(actual)) {
                integrityOk = false; integrityStatus = "签名指纹不匹配（可能被重签/改包），已拒绝加载";
            } else {
                integrityStatus = "签名校验通过";
                verifyAssetBaseline();   // 纵深防御：内置确定性规则文件
            }
        } catch (Exception e) {
            integrityOk = false; integrityStatus = "完整性校验异常，已拒绝加载";
        }
    }

    private String apkSignatureSha256() throws Exception {
        PackageManager pm = getPackageManager();
        android.content.pm.Signature[] sigs;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            SigningInfo si = pm.getPackageInfo(getPackageName(),
                    PackageManager.GET_SIGNING_CERTIFICATES).signingInfo;
            if (si == null) return null;
            sigs = si.getApkContentsSigners();
        } else {
            sigs = pm.getPackageInfo(getPackageName(),
                    PackageManager.GET_SIGNATURES).signatures;
        }
        if (sigs == null || sigs.length == 0) return null;
        return hex(MessageDigest.getInstance("SHA-256").digest(sigs[0].toByteArray()));
    }

    /** 纵深防御：校验 APK 内置 assets 里的确定性规则文件（热更文件另由 RSA 链保证）。 */
    private void verifyAssetBaseline() {
        try {
            byte[] man = readAll(getAssets().open("INTEGRITY.json"));
            JSONObject o = new JSONObject(new String(man, "UTF-8"));
            org.json.JSONArray fs = o.optJSONArray("files");
            if (fs == null) { integrityOk = false; integrityStatus = "内置基线清单缺失"; return; }
            for (int i = 0; i < fs.length(); i++) {
                JSONObject f = fs.getJSONObject(i);
                String n = f.getString("path"), want = f.getString("sha256");
                byte[] b = readAll(getAssets().open(n));
                if (!sha256(b).equals(want)) {
                    integrityOk = false;
                    integrityStatus = "内置规则文件被修改：" + n + "，已拒绝加载";
                    return;
                }
            }
        } catch (Exception e) {
            integrityOk = false; integrityStatus = "内置基线不可读，已拒绝加载";
        }
    }

    // ======================= D 档 / 6b：通知 / VSYNC / 网络 =======================

    private void requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            try {
                if (checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) {
                    requestPermissions(
                            new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 1701);
                }
            } catch (Exception ignored) { }
        }
    }

    /**
     * VSYNC 桥：Choreographer 观测真实帧节拍，每秒汇总一次推给 window.QM_VSYNC。
     * 不做每帧 evaluateJavascript（跨 JNI 太贵）；也不把原生时间戳强灌进 rAF，
     * 避免双时间轴混用引入漂移——A 档的 Math.min(60,dt) 已是防跳保护。
     * 真正解决「切后台 WebView 被冻结」的是前台服务，不是帧时间戳。
     */
    private void setupVsync() {
        try {
            choreographer = Choreographer.getInstance();
            windowStartNs = System.nanoTime();
            frameCb = new Choreographer.FrameCallback() {
                @Override public void doFrame(long frameTimeNanos) {
                    long now = System.nanoTime();
                    if (lastFrameNs > 0 && now - lastFrameNs > 33_000_000L) slowFrames++;
                    lastFrameNs = now;
                    frameCount++;
                    if (now - windowStartNs >= 1_000_000_000L) {
                        double fps = frameCount * 1e9 / (double) (now - windowStartNs);
                        final double f = Math.round(fps * 10) / 10.0;
                        final long slow = slowFrames;
                        final long ts = android.os.SystemClock.elapsedRealtime();
                        frameCount = 0; slowFrames = 0; windowStartNs = now;
                        runOnUiThread(() -> {
                            if (web == null) return;
                            try {
                                web.evaluateJavascript(
                                    "window.QM_VSYNC&&window.QM_VSYNC({fps:" + f
                                    + ",slow:" + slow + ",ts:" + ts + "})", null);
                            } catch (Exception ignored) { }
                        });
                    }
                    if (choreographer != null) choreographer.postFrameCallback(this);
                }
            };
            choreographer.postFrameCallback(frameCb);
        } catch (Exception ignored) { }
    }

    private void stopVsync() {
        try { if (choreographer != null && frameCb != null) choreographer.removeFrameCallback(frameCb); }
        catch (Exception ignored) { }
        frameCb = null; choreographer = null;
    }

    /** 单调时钟：含深睡眠、不受系统时间被改影响，供埋点与前后台对齐使用 */
    private long monotonicNow() { return android.os.SystemClock.elapsedRealtime(); }

    private boolean networkAvailable() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return true;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                android.net.Network n = cm.getActiveNetwork();
                if (n == null) return false;
                NetworkCapabilities nc = cm.getNetworkCapabilities(n);
                return nc != null && nc.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
            }
            android.net.NetworkInfo ni = cm.getActiveNetworkInfo();
            return ni != null && ni.isConnected();
        } catch (Exception e) { return true; }   // 判不了就别误报离线
    }

    /** JS 字符串字面量转义，避免回调里 msg/token 含引号导致语法错误 */
    private static String jsonStr(String s) {
        if (s == null) return "null";
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"")
                .replace("\n", "\\n").replace("\r", "\\r") + "\"";
    }

    private void setStatus(String s) {
        hotfixStatus = s;
        prefs.edit().putString(K_STATUS, s).apply();
    }
    private void reload() {
        runOnUiThread(() -> { web.clearCache(true); web.reload(); });
    }

    /** 沉浸式全屏，状态栏与导航栏自动收缩 */
    private void hideSystemUI() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION |
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
                    View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) { if (hasFocus) hideSystemUI(); super.onWindowFocusChanged(hasFocus); }
    @Override public void onBackPressed() { if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed(); }
    @Override protected void onPause() { if (web != null) web.onPause(); super.onPause(); }
    @Override protected void onResume() { super.onResume(); if (web != null) web.onResume(); }
    @Override protected void onDestroy() {
        stopVsync();
        if (!OfflineConfig.OFFLINE_MODE) QmForegroundService.stop(this);
        if (web != null) web.destroy();
        super.onDestroy();
    }

    /** 离线自测：SAF 导出 / 导入结果落盘；不用 FileProvider、不申请存储权限。 */
    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (!OfflineConfig.OFFLINE_MODE || res != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        try {
            getContentResolver().takePersistableUriPermission(uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        } catch (Exception ignored) { }
        if (req == REQ_EXPORT_SAVE) {
            String content = pendingExportJson;
            pendingExportJson = null;
            if (content != null && OfflineStore.writeToUri(this, uri, content)) {
                setStatus("存档已导出：" + uri.getLastPathSegment());
            } else setStatus("存档导出失败");
        } else if (req == REQ_IMPORT_SAVE) {
            String content = OfflineStore.readFromUri(this, uri);
            if (!content.isEmpty() && OfflineStore.replaceAll(this, content)) {
                setStatus("存档已导入，正在重载页面");
                reload();
            } else setStatus("存档导入失败：不是本包导出的 JSON");
        }
    }

    /** 页面同步调用：默认地址 / 版本 / 热更状态 / 手动检查 / 健康上报 */
    private final class QmBridge {
        /** 优先级：服务端下发 > 编译期默认；玩家在登录页手动解锁的值由前端优先保留 */
        @JavascriptInterface public String getServerUrl() {
            if (OfflineConfig.OFFLINE_MODE) return "";   // 离线包不下发任何服务器地址
            String s = prefs.getString(K_SERVER_URL, "");
            if (s == null || !s.startsWith("ws://") || s.length() > 200) return BuildConfig.QM_SERVER_URL;
            return s;
        }
        @JavascriptInterface public String getInviteCode() {
            String s = prefs.getString(K_INVITE_CODE, "");
            return (s == null || s.isEmpty()) ? BuildConfig.QM_DEFAULT_INVITE_CODE : s;
        }
        /** D 档：单调毫秒（elapsedRealtime），不受系统时间跳变影响 */
        @JavascriptInterface public long monotonicNow() { return MainActivity.this.monotonicNow(); }
        @JavascriptInterface public boolean isNetworkAvailable() { return networkAvailable(); }
        @JavascriptInterface public boolean isIntegrityOk() { return integrityOk; }
        @JavascriptInterface public String getIntegrityStatus() { return integrityStatus; }
        @JavascriptInterface public String getNativeEdition() { return "6b"; }

        // ===== Tap 登录 / 隐私门控桥（全部 try/catch 优雅降级，旧壳静默跳过）=====
        @JavascriptInterface public boolean privacyAccepted() { return privacyAccepted; }
        @JavascriptInterface public String privacyDecision() { return PrivacyGate.decision(MainActivity.this); }
        @JavascriptInterface public boolean tapConfigured() {
            return !OfflineConfig.OFFLINE_MODE && TapBridge.configured();  // 离线包永不显示 Tap 入口
        }
        @JavascriptInterface public String tapState() { return TapBridge.state(); }
        @JavascriptInterface public int tapInitErrorCode() { return TapBridge.initErrorCode(); }
        @JavascriptInterface public String tapInitErrorMsg() { return TapBridge.initErrorMsg(); }
        @JavascriptInterface public boolean tapSilentReady() { return TapBridge.silentReady(MainActivity.this); }
        @JavascriptInterface public String tapCachedScopes() { return TapBridge.cachedScopes(MainActivity.this); }
        @JavascriptInterface public void tapClearSession() { TapBridge.clearSilent(MainActivity.this); }
        @JavascriptInterface public String getTapPrivacyUrl() {
            String u = getString(R.string.tap_privacy_url);
            return (u == null) ? "" : u.trim();
        }
        /** 只由 qm017Tap 的登录按钮点击触发；不自动拉起、不循环弹窗 */
        @JavascriptInterface public void tapLogin(final String scope) {
            if (OfflineConfig.OFFLINE_MODE) {
                // 不碰 TapBridge：直接给前端降级结果，落到自建入口
                String js = "window.QM_TAP_RESULT&&window.QM_TAP_RESULT("
                        + jsonStr("OFFLINE_DISABLED") + ",0,"
                        + jsonStr("离线自测包不初始化 TapSDK") + ",null,null,null,null)";
                runOnUiThread(() -> { if (web != null) web.evaluateJavascript(js, null); });
                return;
            }
            runOnUiThread(() -> TapBridge.login(MainActivity.this, scope,
                (state, code, msg, token, scopes, openid, unionid) -> {
                    // 只透传，不解释平台码；不在这里把 openid 当 accountId 用
                    runOnUiThread(() -> {
                        if (web == null) return;
                        String js = "window.QM_TAP_RESULT&&window.QM_TAP_RESULT("
                            + jsonStr(state) + "," + code + "," + jsonStr(msg) + ","
                            + jsonStr(token) + "," + jsonStr(scopes) + ","
                            + jsonStr(openid) + "," + jsonStr(unionid) + ")";
                        try { web.evaluateJavascript(js, null); } catch (Exception ignored) { }
                    });
                }));
        }
        @JavascriptInterface public String getAppVersion() { return BuildConfig.QM_APP_VERSION; }
        @JavascriptInterface public String getHotfixVersion() { return hotfixVersion; }
        @JavascriptInterface public String getHotfixStatus() { return hotfixStatus; }
        @JavascriptInterface public String getHotfixBase() {
            if (OfflineConfig.OFFLINE_MODE) return "";
            String b = hotfixBase(); return b == null ? "" : b;
        }
        @JavascriptInterface public void checkHotfix() {
            if (OfflineConfig.OFFLINE_MODE) { setStatus("离线自测 · 无热更通道"); return; }
            new Thread(MainActivity.this::checkHotfix, "qm-hotfix-manual").start();
        }
        /** 页面收到 hello_ack / snapshot 后调用，清掉「上版可能崩了」标记 */
        @JavascriptInterface public void hotfixHealthy() {
            if (prefs.getBoolean(K_PENDING, false)) prefs.edit().putBoolean(K_PENDING, false).apply();
        }

        // ===== 离线自测：本地存档 / 导出导入 / 每轮反馈（仅离线分支，不回主工程）=====
        @JavascriptInterface public boolean isOffline() { return OfflineConfig.OFFLINE_MODE; }
        @JavascriptInterface public String loadLocal(String key) { return OfflineStore.load(MainActivity.this, key); }
        @JavascriptInterface public boolean saveLocal(String key, String json) {
            return OfflineStore.save(MainActivity.this, key, json);
        }
        @JavascriptInterface public boolean appendFeedback(String json) {
            return OfflineStore.appendFeedback(MainActivity.this, json);
        }
        @JavascriptInterface public void resetSave() {
            OfflineStore.clear(MainActivity.this);
            setStatus("离线自测 · 本地存档已清空");
        }
        /** 系统文件选择器导出：零存储权限，产物是单个 .json，绝不叫 app-release.apk */
        @JavascriptInterface public void exportSave() {
            pendingExportJson = OfflineStore.dump(MainActivity.this);
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/json");
                i.putExtra(Intent.EXTRA_TITLE,
                        "danji-offline-save-" + System.currentTimeMillis() + ".json");
                try { startActivityForResult(i, REQ_EXPORT_SAVE); }
                catch (Exception e) { pendingExportJson = null; setStatus("导出存档：文件选择器不可用"); }
            });
        }
        @JavascriptInterface public void importSave() {
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/json");
                try { startActivityForResult(i, REQ_IMPORT_SAVE); }
                catch (Exception e) { setStatus("导入存档：文件选择器不可用"); }
            });
        }
    }

    private final class LocalClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            /* 离线自测：只从 APK 内置 assets 供资源，非 file 请求一律 404（零出网）。
               热更目录 filesDir/web/current 完全不读，避免旧热更缓存盖掉自测改动。 */
            if (OfflineConfig.OFFLINE_MODE) {
                if (u == null || !"file".equals(u.getScheme())) return empty(404);
                String path = u.getPath();
                String prefix = "/android_asset/";
                if (path == null || !path.startsWith(prefix)) return empty(404);
                String name = path.substring(prefix.length());
                if (!safeAssetPath(name)) return empty(404);
                try {
                    return new WebResourceResponse(mime(name), "utf-8", 200, "OK",
                            noStore(), getAssets().open(name));
                } catch (IOException e) { return empty(404); }
            }
            if (u == null || !HOST.equals(u.getHost())) return empty(404);
            String p = u.getPath();
            if (p == null || p.isEmpty() || "/".equals(p)) p = "/client.html";
            String name = p.startsWith("/") ? p.substring(1) : p;
            if (!safeName(name)) return empty(404);
            // 1) 热更新目录优先
            File f = new File(currentDir(), name);
            if (f.isFile()) {
                try {
                    return new WebResourceResponse(mime(name), "utf-8", 200, "OK",
                            noStore(), new FileInputStream(f));
                } catch (IOException ignored) { }
            }
            // 2) 回退 APK 内置 assets
            try {
                InputStream in = getAssets().open(name);
                return new WebResourceResponse(mime(name), "utf-8", 200, "OK", noStore(), in);
            } catch (IOException e) { return empty(404); }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (u == null) return true;
            if (OfflineConfig.OFFLINE_MODE) {
                String sc = u.getScheme();
                return !("file".equals(sc) || "about".equals(sc) || "data".equals(sc));
            }
            return !HOST.equals(u.getHost());
        }
    }

    private static Map<String, String> noStore() {
        Map<String, String> h = new HashMap<>(); h.put("Cache-Control", "no-store"); return h;
    }
    private static String mime(String n) {
        if (n.endsWith(".html")) return "text/html";
        if (n.endsWith(".js")) return "application/javascript";
        if (n.endsWith(".json")) return "application/json";
        if (n.endsWith(".css")) return "text/css";
        if (n.endsWith(".png")) return "image/png";
        if (n.endsWith(".webp")) return "image/webp";
        return "application/octet-stream";
    }
    /** 空 404 响应：避免未命中 assets 的请求落到真实网络 */
    private static WebResourceResponse empty(int code) {
        return new WebResourceResponse("text/plain", "utf-8", code,
                code == 200 ? "OK" : "Not Found",
                Collections.<String, String>emptyMap(),
                new ByteArrayInputStream(new byte[0]));
    }
}
