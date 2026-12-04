package com.tencent.qingmao;

/**
 * 蛊仙传 · 非联网单机自测旁路总开关（仅 offline/selftest 分支持有）。
 *
 * 设计边界（回流主工程时整个文件不搬）：
 *   · 一处开关，三处旁路：热更检查 / ws 连接 / TapSDK 初始化 + 隐私门控。
 *   · OFFLINE_MODE=false 时本文件所有常量自动退回联机正式版行为，
 *     便于在同一份工程里 A/B 对比，不需要删代码。
 *   · PrivacyGate.java 原样保留，只是离线时不去调用它；
 *     把 BYPASS_PRIVACY_GATE 改成 false 即可回归「两按钮」验收。
 *   · 备案结束后本文件不要回主工程，回流的只有表现层与数值结论。
 */
public final class OfflineConfig {

    /** 编译期注入：gradle.properties 的 QM_OFFLINE_MODE。 */
    public static final boolean OFFLINE_MODE = BuildConfig.QM_OFFLINE_MODE;

    /** 首次隐私弹窗旁路：代码保留但不弹；设 false 可回归门控自测。 */
    public static final boolean BYPASS_PRIVACY_GATE = OFFLINE_MODE;

    /**
     * 页面基址：离线包直接读 APK 内置 assets（file:///android_asset/），
     * 既不走 http://qm.local/ 拦截，也不读 filesDir/web/current 热更目录。
     */
    public static final String BASE_URL = OFFLINE_MODE
            ? "file:///android_asset/"
            : "http://qm.local/";

    private OfflineConfig() { }
}
