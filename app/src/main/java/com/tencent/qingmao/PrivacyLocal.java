package com.tencent.qingmao;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;

/**
 * 纯本地隐私门控（公测合规用，零联网 / 零 SDK / 零权限 / 零设备标识）。
 *
 * 与上一版被删除的联机合规门控区别：那一版负责「同意前不初始化第三方登录 / 不采集」；
 * 本版只做两件本机的事：
 *   ① 首次启动弹两按钮说明，同意前**不加载页面、不建 JS 桥、不写任何业务数据**；
 *   ② 随时可从工具条重新查看说明。
 * 唯一持久化的数据是 SharedPreferences 里一个 boolean（是否同意），
 * 不含 IMEI / ANDROID_ID / MAC / 账号 / 位置等任何标识。
 *
 * 平台后台若要求「可访问的隐私政策链接」，由项目方在提审资料中提供真实链接，
 * 本类不内置、不编造任何 URL，也不发起任何请求。
 */
public final class PrivacyLocal {

    private static final String PREF = "qm_privacy_local";
    private static final String KEY_AGREED = "agreed_v1";

    private PrivacyLocal() { }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    public static boolean isAgreed(Context c) {
        try { return prefs(c).getBoolean(KEY_AGREED, false); }
        catch (Exception e) { return false; }
    }

    /** 只在用户点「同意并进入」时写入；不同意不落任何数据。 */
    public static void agree(Context c) {
        try { prefs(c).edit().putBoolean(KEY_AGREED, true).apply(); }
        catch (Exception ignored) { }
    }

    /** 首次启动门控：同意 → onAgree；不同意 → onDeny（退出，不创建本地数据）。 */
    public static void showGate(final Activity a, final Runnable onAgree, final Runnable onDeny) {
        try {
            new AlertDialog.Builder(a)
                    .setTitle(R.string.privacy_title)
                    .setMessage(a.getString(R.string.privacy_body))
                    .setCancelable(false)
                    .setPositiveButton(R.string.privacy_agree, (d, w) -> {
                        agree(a);
                        d.dismiss();
                        if (onAgree != null) onAgree.run();
                    })
                    .setNegativeButton(R.string.privacy_deny, (d, w) -> {
                        d.dismiss();
                        if (onDeny != null) onDeny.run();
                    })
                    .show();
        } catch (Exception e) {
            // 弹窗异常时不阻塞用户进入，但也不写 agreed
            if (onAgree != null) onAgree.run();
        }
    }

    /** 工具条「隐私说明」：只展示，不改变同意状态。 */
    public static void showInfo(final Activity a) {
        try {
            new AlertDialog.Builder(a)
                    .setTitle(R.string.privacy_title)
                    .setMessage(a.getString(R.string.privacy_body))
                    .setCancelable(true)
                    .setPositiveButton(R.string.privacy_ok, (d, w) -> d.dismiss())
                    .show();
        } catch (Exception ignored) { }
    }
}
