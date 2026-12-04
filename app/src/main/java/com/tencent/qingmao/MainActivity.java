package com.tencent.qingmao;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Choreographer;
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
import android.widget.Toast;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * 蛊仙传 · 纯离线单机自测壳（备案等待期内部使用，不对外分发）。
 *
 * 【与上一版「旁路」方案的区别】
 *   上一版是「保留联机代码 + if (OFFLINE_MODE) 跳过」；本版是把联网代码**删除**：
 *     ✗ 热更底座（manifest / RSA / zip / 双目录原子切换 / 启动自检回滚）
 *     ✗ 长连接客户端与本地资源代理（含地址 / 邀请码下发）
 *     ✗ 第三方登录初始化、登录桥与合规门控
 *     ✗ 前台保活服务、通知权限、签名指纹 / assets 完整性校验
 *     ✗ 一切系统网络权限
 *   现在只剩：WebView + file:///android_asset/ + 本地存档桥 + VSYNC 观测。
 *
 * 页面渲染链路仍在 assets/client.html 里：业务脚本照旧调用 send()，
 * 但 send() 已改指向 offline-shim.js 的 QM_OFFLINE.intent()，全链路不出进程。
 */
public class MainActivity extends Activity {

    /** 允许从 assets 提供的资源后缀；art/ 为立绘规范目录（与正式版 / 热更共用相对路径）。 */
    private static final Set<String> ALLOW_EXT = new HashSet<>(Arrays.asList(
            ".html", ".js", ".json", ".css", ".png", ".jpg", ".jpeg",
            ".gif", ".ico", ".woff2", ".webp", ".md"));

    private WebView web;
    private Choreographer choreographer;
    private Choreographer.FrameCallback frameCb;
    private long frameCount = 0, slowFrames = 0, lastFrameNs = 0, windowStartNs = 0;

    /** 系统文件选择器（SAF）导出 / 导入存档，零存储权限 */
    private static final int REQ_EXPORT_SAVE = 7701;
    private static final int REQ_IMPORT_SAVE = 7702;
    private String pendingExportJson = null;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#0e1114"));
        setContentView(web);
        hideSystemUI();
        web.setOnSystemUiVisibilityChangeListener(v -> { if (v == 0) hideSystemUI(); });

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // localStorage：登录记忆 / UI 折叠态
        s.setDatabaseEnabled(true);
        s.setAllowContentAccess(false);
        s.setAllowFileAccess(true);            // 只为本机 assets 页面放行
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setUserAgentString(s.getUserAgentString() + " QingMaoOffline/" + BuildConfig.QM_APP_VERSION_NAME);

        web.addJavascriptInterface(new QmBridge(), "QMApp");
        web.setWebViewClient(new LocalClient());
        web.setWebChromeClient(new WebChromeClient());

        setupVsync();
        // 没有隐私弹窗、没有热更自检、没有网络探测：直接加载内置页面
        web.loadUrl(OfflineConfig.BASE_URL + "client.html");
    }

    /** 从 APK 内置 assets 供资源；非 file 请求一律 404（系统层也没有网络权限）。 */
    private final class LocalClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (u == null || !"file".equals(u.getScheme())) return empty(404);
            String path = u.getPath();
            String prefix = "/android_asset/";
            if (path == null || !path.startsWith(prefix)) return empty(404);
            String name = path.substring(prefix.length());
            if (name.isEmpty()) name = "client.html";
            if (!safeAssetPath(name)) return empty(404);
            try {
                return new WebResourceResponse(mime(name), "utf-8", 200, "OK",
                        noStore(), getAssets().open(name));
            } catch (IOException e) { return empty(404); }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (u == null) return true;
            String sc = u.getScheme();
            // 只允许本机页面与内联内容；任何 http/https/ws/wss 都拦下
            return !("file".equals(sc) || "about".equals(sc) || "data".equals(sc));
        }
    }

    /** 允许 assets 根级文件 + art/ 及其多级子目录（后续铺量可按类别分目录），
     *  仍拒绝目录穿越、空路径段与非白名单后缀。 */
    private static boolean safeAssetPath(String n) {
        if (n == null || n.isEmpty() || n.contains("..") || n.contains("\\")
                || n.startsWith("/") || n.startsWith("private")) return false;
        if (safeName(n)) return true;
        if (!n.startsWith("art/")) return false;
        for (String seg : n.split("/")) {
            if (seg.isEmpty() || seg.equals(".")) return false;
        }
        return endsAllowed(n);
    }
    private static boolean safeName(String n) {
        return n != null && !n.contains("/") && !n.contains("\\")
                && !n.contains("..") && endsAllowed(n);
    }
    private static boolean endsAllowed(String n) {
        String l = n.toLowerCase();
        for (String e : ALLOW_EXT) if (l.endsWith(e)) return true;
        return false;
    }
    private static Map<String, String> noStore() {
        Map<String, String> h = new HashMap<>(); h.put("Cache-Control", "no-store"); return h;
    }
    private static String mime(String n) {
        // 显式带 charset：art/gu_index.js 里是中文蛊名，避免 WebView 按默认编码解成乱码
        if (n.endsWith(".html")) return "text/html; charset=utf-8";
        if (n.endsWith(".js")) return "application/javascript; charset=utf-8";
        if (n.endsWith(".json")) return "application/json; charset=utf-8";
        if (n.endsWith(".css")) return "text/css; charset=utf-8";
        if (n.endsWith(".png")) return "image/png";
        if (n.endsWith(".webp")) return "image/webp";
        if (n.endsWith(".md")) return "text/markdown";
        return "application/octet-stream";
    }
    private static WebResourceResponse empty(int code) {
        return new WebResourceResponse("text/plain", "utf-8", code,
                code == 200 ? "OK" : "Not Found",
                Collections.<String, String>emptyMap(),
                new ByteArrayInputStream(new byte[0]));
    }

    // ======================= VSYNC 观测（表现层自测用，无网络） =======================

    /** Choreographer 每秒汇总一次帧节拍推给 window.QM_VSYNC，供动效 / 镜头调参参考。 */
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

    // ======================= 本地 JS 桥（无任何网络方法） =======================

    private final class QmBridge {
        @JavascriptInterface public boolean isOffline() { return true; }
        @JavascriptInterface public String getVersionName() { return BuildConfig.QM_APP_VERSION_NAME; }
        @JavascriptInterface public String getNativeEdition() { return "offline-selftest"; }
        @JavascriptInterface public long monotonicNow() { return android.os.SystemClock.elapsedRealtime(); }

        // 本地存档 / 反馈
        @JavascriptInterface public String loadLocal(String key) { return OfflineStore.load(MainActivity.this, key); }
        @JavascriptInterface public boolean saveLocal(String key, String json) {
            return OfflineStore.save(MainActivity.this, key, json);
        }
        @JavascriptInterface public boolean appendFeedback(String json) {
            return OfflineStore.appendFeedback(MainActivity.this, json);
        }
        @JavascriptInterface public void resetSave() {
            OfflineStore.clear(MainActivity.this);
            toast("本地存档已清空");
        }
        /** 系统文件选择器导出：单个 .json，零存储权限。 */
        @JavascriptInterface public void exportSave() {
            pendingExportJson = OfflineStore.dump(MainActivity.this);
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/json");
                i.putExtra(Intent.EXTRA_TITLE,
                        "danji-offline-save-" + System.currentTimeMillis() + ".json");
                try { startActivityForResult(i, REQ_EXPORT_SAVE); }
                catch (Exception e) { pendingExportJson = null; toast("导出存档：文件选择器不可用"); }
            });
        }
        @JavascriptInterface public void importSave() {
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("application/json");
                try { startActivityForResult(i, REQ_IMPORT_SAVE); }
                catch (Exception e) { toast("导入存档：文件选择器不可用"); }
            });
        }
    }

    @Override protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        try {
            getContentResolver().takePersistableUriPermission(uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        } catch (Exception ignored) { }
        if (req == REQ_EXPORT_SAVE) {
            String content = pendingExportJson;
            pendingExportJson = null;
            toast(content != null && OfflineStore.writeToUri(this, uri, content)
                    ? "存档已导出：" + uri.getLastPathSegment() : "存档导出失败");
        } else if (req == REQ_IMPORT_SAVE) {
            String content = OfflineStore.readFromUri(this, uri);
            if (!content.isEmpty() && OfflineStore.replaceAll(this, content)) {
                toast("存档已导入，正在重载页面");
                reload();
            } else toast("存档导入失败：不是本包导出的 JSON");
        }
    }

    private void toast(String s) {
        runOnUiThread(() -> Toast.makeText(MainActivity.this, s, Toast.LENGTH_SHORT).show());
    }
    private void reload() { runOnUiThread(() -> { web.clearCache(true); web.reload(); }); }

    /** 沉浸式全屏 */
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
        if (web != null) web.destroy();
        super.onDestroy();
    }
}
