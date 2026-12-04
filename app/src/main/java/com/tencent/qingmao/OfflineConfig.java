package com.tencent.qingmao;

/**
 * 蛊仙传 · 纯离线单机自测包常量（仅 offline/selftest 分支持有）。
 *
 * 【方案变更后】包内所有联网代码已删除，不再有 OFFLINE_MODE 的 if/else 双分支：
 *   · AndroidManifest 不申请任何权限；
 *   · 无热更底座、无长连接、无第三方登录、无前台保活、无完整性校验；
 *   · WebView 只从 file:///android_asset/ 取资源，非 file 请求一律 404。
 * 本文件只留构建标记与页面基址，供 JS 桥读取，不含任何网络地址。
 */
public final class OfflineConfig {

    /** 恒 true：本壳只可能是离线自测壳（保留为 BuildConfig 标记，便于 APK 内自检）。 */
    public static final boolean OFFLINE_MODE = BuildConfig.QM_OFFLINE_MODE;

    /** 页面与资源统一从 APK 内置 assets 读取；没有 http(s) 基址、没有 host。 */
    public static final String BASE_URL = "file:///android_asset/";

    private OfflineConfig() { }
}
