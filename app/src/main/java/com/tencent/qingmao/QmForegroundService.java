package com.tencent.qingmao;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

/**
 * 蛊仙传 · D 档 / 6b 前台保活服务
 *
 * 目的：把 v0.1.2 的「断线 2 分钟宽限」升级成「进程级保活」——玩家切后台、
 * 锁屏、回微信时，WebView 与 WebSocket 不被系统优先回收，回来直接接着玩。
 *
 * 边界（写死在注释里，别被后续改动无意破坏）：
 *  ① 服务只保活进程 + 显示常驻通知，**不持有 WebView / 不碰游戏状态**，
 *     避免 Activity 泄漏；真正维持连接与裁决的仍是 WebView 里的前端 + 服务端。
 *  ② 宽限机制（grace）保留作兜底：服务被系统杀掉后，服务端 2 分钟内
 *     仍保留现场，玩家重连可静默接管，不丢档。
 *  ③ 不申请 RECEIVE_BOOT_COMPLETED，不做开机自启；只随 Activity 生命周期启停。
 *  ④ foregroundServiceType 用 dataSync（Manifest 声明 + 权限齐全）。
 *     若目标商店对长驻 dataSync 有限制，改 specialUse + property 即可，
 *     见 文档/D档_6b说明.md 的「条件式备选」。
 */
public class QmForegroundService extends Service {

    public static final String CHANNEL_ID = "qm_keepalive";
    public static final int NOTIF_ID = 1701;
    /** 保留常量名供版本契约校验；实际 action 由 stopAction() 按当前包名动态生成，
     *  离线 debug 包加 .offline 后缀也能正确停服务，不再硬编码包名。 */
    public static final String ACTION_STOP = "STOP_KEEPALIVE";
    public static String stopAction(Context c) { return c.getPackageName() + "." + ACTION_STOP; }

    @Override
    public void onCreate() {
        super.onCreate();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID,
                    getString(R.string.keepalive_channel_name),
                    NotificationManager.IMPORTANCE_LOW);
            ch.setDescription(getString(R.string.keepalive_channel_desc));
            ch.setShowBadge(false);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && stopAction(this).equals(intent.getAction())) {
            stopForeground(true);
            stopSelf();
            return START_NOT_STICKY;
        }
        Notification n = buildNotification();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            // API 34+ 会校验 type 与 Manifest 声明一致；显式带上最稳
            startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } else {
            startForeground(NOTIF_ID, n);
        }
        // 被系统回收后尽量重建，配合服务端 grace 兜底
        return START_STICKY;
    }

    private Notification buildNotification() {
        Intent open = new Intent(this, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int pf = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) pf |= PendingIntent.FLAG_IMMUTABLE;
        PendingIntent pi = PendingIntent.getActivity(this, 0, open, pf);

        Notification.Builder b = (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        b.setSmallIcon(R.mipmap.ic_launcher)
         .setContentTitle(getString(R.string.keepalive_title))
         .setContentText(getString(R.string.keepalive_text))
         .setContentIntent(pi)
         .setOngoing(true)
         .setOnlyAlertOnce(true)
         .setShowWhen(false);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            b.setCategory(Notification.CATEGORY_SERVICE);
            b.setVisibility(Notification.VISIBILITY_PUBLIC);
        }
        return b.build();
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override
    public void onDestroy() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) {
            stopForeground(STOP_FOREGROUND_REMOVE);
        } else {
            stopForeground(true);
        }
        super.onDestroy();
    }

    /** Activity 侧调用：启动保活 */
    public static void start(Context c) {
        Intent i = new Intent(c, QmForegroundService.class);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) c.startForegroundService(i);
        else c.startService(i);
    }

    /** Activity 侧调用：退出时停保活 */
    public static void stop(Context c) {
        Intent i = new Intent(c, QmForegroundService.class);
        i.setAction(stopAction(c));
        try { c.startService(i); } catch (Exception ignored) { }
    }
}
