package com.tencent.qingmao;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.OutputStream;

/**
 * 蛊仙传 · 离线自测包本地存档（仅 offline/selftest 分支持有）。
 *
 * 存档分两层，互不耦合，回流主工程时整个文件不搬：
 *   ① 前端 WebView 的 localStorage 照旧可用（登录记忆 / UI 折叠态等）；
 *   ② 本类把「本地假世界状态 + 每轮反馈」落到 SharedPreferences 的 JSON 字符串，
 *      同时提供系统文件选择器（SAF）导出 / 导入，零存储权限、零第三方依赖。
 *
 * 导出物是单个 .json 文件，内含 state / feedback / meta 三段，
 * 供自测复盘与「数值结论」回流使用，不包含任何账号凭证与网络地址。
 */
public final class OfflineStore {

    private static final String PREF = "qm_offline_save";
    private static final String K_STATE = "state_v1";
    private static final String K_FEEDBACK = "feedback_v1";

    private OfflineStore() { }

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(PREF, Context.MODE_PRIVATE);
    }

    public static String load(Context c, String key) {
        if (key == null || key.isEmpty()) return "";
        return prefs(c).getString(key, "");
    }

    public static boolean save(Context c, String key, String json) {
        if (key == null || key.isEmpty() || json == null) return false;
        // 单条上限留足余量：自测存档不会超过 1MB，超了直接拒，避免把 SharedPreferences 撑爆
        if (json.length() > 1024 * 1024) return false;
        prefs(c).edit().putString(key, json).apply();
        return true;
    }

    /** 追加一轮「最别扭的操作 / 最爽的一击 / 想改的数值」反馈。 */
    public static boolean appendFeedback(Context c, String entryJson) {
        if (entryJson == null || entryJson.length() > 16 * 1024) return false;
        try {
            JSONObject one = new JSONObject(entryJson);
            JSONArray arr = new JSONArray(prefs(c).getString(K_FEEDBACK, "[]"));
            arr.put(one);
            if (arr.length() > 200) {
                JSONArray trimmed = new JSONArray();
                for (int i = arr.length() - 200; i < arr.length(); i++) trimmed.put(arr.get(i));
                arr = trimmed;
            }
            prefs(c).edit().putString(K_FEEDBACK, arr.toString()).apply();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /** 整包导出内容：state / feedback / meta。 */
    public static String dump(Context c) {
        try {
            JSONObject o = new JSONObject();
            String state = prefs(c).getString(K_STATE, "");
            if (state.isEmpty()) o.put("state", new JSONObject());
            else o.put("state", new JSONObject(state));
            o.put("feedback", new JSONArray(prefs(c).getString(K_FEEDBACK, "[]")));
            JSONObject meta = new JSONObject();
            meta.put("edition", "offline-selftest");
            meta.put("version_name", BuildConfig.QM_APP_VERSION_NAME);
            meta.put("exported_at", System.currentTimeMillis());
            meta.put("note", "备案等待期内部自测存档；不含账号凭证 / 服务端地址 / 签名信息");
            o.put("meta", meta);
            return o.toString(2);
        } catch (Exception e) {
            return "{\"state\":{},\"feedback\":[],\"meta\":{\"edition\":\"offline-selftest\",\"error\":\"dump_failed\"}}";
        }
    }

    /** 导入：只认本包导出的结构，字段缺失时保留现有值，不半途覆盖。 */
    public static boolean replaceAll(Context c, String json) {
        try {
            JSONObject o = new JSONObject(json);
            SharedPreferences.Editor e = prefs(c).edit();
            if (o.has("state")) e.putString(K_STATE, o.getJSONObject("state").toString());
            if (o.has("feedback")) e.putString(K_FEEDBACK, o.getJSONArray("feedback").toString());
            e.apply();
            return true;
        } catch (Exception ex) {
            return false;
        }
    }

    public static void clear(Context c) {
        prefs(c).edit().remove(K_STATE).remove(K_FEEDBACK).apply();
    }

    /** 写到用户在系统文件选择器里选中的 URI。 */
    public static boolean writeToUri(Context c, Uri uri, String content) {
        if (uri == null || content == null) return false;
        OutputStream out = null;
        try {
            out = c.getContentResolver().openOutputStream(uri, "w");
            if (out == null) return false;
            out.write(content.getBytes("UTF-8"));
            out.flush();
            return true;
        } catch (Exception e) {
            return false;
        } finally {
            if (out != null) try { out.close(); } catch (Exception ignored) { }
        }
    }

    /** 从系统文件选择器读回整包 JSON。 */
    public static String readFromUri(Context c, Uri uri) {
        if (uri == null) return "";
        java.io.InputStream in = null;
        try {
            in = c.getContentResolver().openInputStream(uri);
            if (in == null) return "";
            java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
            byte[] b = new byte[8192];
            int n;
            while ((n = in.read(b)) > 0) o.write(b, 0, n);
            return new String(o.toByteArray(), "UTF-8");
        } catch (Exception e) {
            return "";
        } finally {
            if (in != null) try { in.close(); } catch (Exception ignored) { }
        }
    }
}
