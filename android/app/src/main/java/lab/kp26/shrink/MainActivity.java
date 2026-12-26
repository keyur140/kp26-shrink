// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
// Conducted independently; not an official Brunel University London project.
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.shrink;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.JavascriptInterface;
import android.content.ContentValues;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.widget.Toast;
import java.io.OutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.io.InputStream;
import android.webkit.WebResourceRequest;
import android.database.Cursor;
import android.provider.OpenableColumns;
import org.json.JSONArray;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private WebView webView;
    private ValueCallback<Uri[]> fileCallback;
    private static final int FILE_CHOOSER = 26;
    /** The app is this one page, packed into the APK. */
    private static final String APP_PAGE = "file:///android_asset/index.html";
    /** The largest file that is taken from another app, and how many at once. */
    private static final long MAX_HANDOVER_BYTES = 512L * 1024 * 1024;
    private static final int MAX_HANDOVER_FILES = 100;
    private static final int SAVE_AS = 27;
    private Bridge bridge;
    private boolean pageReady = false;
    private Intent handledIntent;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        s.setSupportZoom(true);
        s.setBuiltInZoomControls(true);
        s.setDisplayZoomControls(false);
        if (android.os.Build.VERSION.SDK_INT >= 26) s.setSafeBrowsingEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view,
                    ValueCallback<Uri[]> callback,
                    FileChooserParams params) {
                if (fileCallback != null) fileCallback.onReceiveValue(null);
                fileCallback = callback;
                // Every file can be picked: Android knows no type for .kp26,
                // and a filter by type would hide those files.
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.setType("*/*");
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,
                    params.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                try {
                    startActivityForResult(intent, FILE_CHOOSER);
                } catch (ActivityNotFoundException e) {
                    fileCallback = null;
                    callback.onReceiveValue(null);
                    Toast.makeText(MainActivity.this,
                        "KP26: this phone has no app to pick files with",
                        Toast.LENGTH_LONG).show();
                }
                return true;
            }
        });
        bridge = new Bridge(this, webView);
        bridge.clearTemporaryFiles();
        webView.addJavascriptInterface(bridge, "KP26Android");
        setContentView(webView);
        webView.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView view, String url) {
                pageReady = true;
                handleIntent(getIntent());
            }
            /** Only the app's own page is ever shown here. Any other address
             *  (a link in About, for one) is handed to the phone's browser, so
             *  no other page can reach the bridge to this app. */
            @Override public boolean shouldOverrideUrlLoading(WebView view,
                    WebResourceRequest request) {
                Uri target = request.getUrl();
                if (isAppPage(target)) return false;
                openOutside(target);
                return true;
            }
        });
        webView.loadUrl(APP_PAGE);
    }

    static boolean isAppPage(Uri uri) {
        return uri != null && "file".equals(uri.getScheme())
            && "/android_asset/index.html".equals(uri.getPath());
    }

    private void openOutside(Uri uri) {
        String scheme = uri == null ? null : uri.getScheme();
        if (!"https".equals(scheme) && !"http".equals(scheme)
                && !"mailto".equals(scheme)) return;
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (Exception e) {
            Toast.makeText(this, "KP26: no app on this phone can open that link",
                Toast.LENGTH_LONG).show();
        }
    }

    /** Text as a JavaScript string, quotes included. Nothing in it can end
     *  the string early, whatever the text is. */
    static String jsString(String text) {
        return JSONObject.quote(text == null ? "" : text)
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029");
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent); setIntent(intent); handleIntent(intent);
    }

    private void handleIntent(Intent intent) {
        // Each intent is handled once, and only when the page can take it.
        if (intent == null || !pageReady || intent == handledIntent) return;
        handledIntent = intent;
        // Opened again from the list of recent apps: that file was taken before.
        if ((intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
        // Any app can send an intent here; what it carries is checked, not trusted.
        final List<Uri> uris = new ArrayList<>();
        try {
            if (Intent.ACTION_VIEW.equals(intent.getAction())) {
                if (intent.getData() != null) uris.add(intent.getData());
            } else if (Intent.ACTION_SEND.equals(intent.getAction())) {
                Object stream = intent.getParcelableExtra(Intent.EXTRA_STREAM);
                if (stream instanceof Uri) uris.add((Uri) stream);
            } else if (Intent.ACTION_SEND_MULTIPLE.equals(intent.getAction())) {
                List<?> streams = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
                if (streams != null) for (Object stream : streams)
                    if (stream instanceof Uri) uris.add((Uri) stream);
            }
        } catch (RuntimeException e) { return; }
        if (uris.isEmpty()) return;
        new Thread(() -> takeOver(uris)).start();
    }

    private void say(String text) {
        runOnUiThread(() -> Toast.makeText(this, "KP26: " + text, Toast.LENGTH_LONG).show());
    }

    /** Copies files from other apps to temporary files and tells the page. */
    private void takeOver(List<Uri> uris) {
        JSONArray list = new JSONArray();
        if (uris.size() > MAX_HANDOVER_FILES)
            say("only the first " + MAX_HANDOVER_FILES + " files are taken");
        for (Uri uri : uris.subList(0, Math.min(uris.size(), MAX_HANDOVER_FILES))) {
            File copy = null;
            try {
                if (!mayRead(uri)) throw new Exception("not a file of another app");
                String name = "opened.kp26";
                try (Cursor c = getContentResolver().query(uri,
                        new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                    if (c != null && c.moveToFirst() && c.getString(0) != null)
                        name = c.getString(0);
                } catch (Exception ignored) {}
                if ("file".equals(uri.getScheme()) && uri.getLastPathSegment() != null)
                    name = uri.getLastPathSegment();
                String type = getContentResolver().getType(uri);
                String id = bridge.newHandover();
                copy = bridge.handover(id);
                long total = 0;
                try (InputStream in = getContentResolver().openInputStream(uri);
                     OutputStream out = new FileOutputStream(copy)) {
                    byte[] chunk = new byte[65536]; int n;
                    while ((n = in.read(chunk)) > 0) {
                        total += n;
                        if (total > MAX_HANDOVER_BYTES) break;
                        out.write(chunk, 0, n);
                    }
                }
                if (total > MAX_HANDOVER_BYTES) {
                    copy.delete();
                    say("that file is too large to hand over. Open it from inside "
                        + "the app with Add to library or Open .kp26.");
                    continue;
                }
                list.put(new JSONObject().put("id", id).put("name", name)
                    .put("size", total).put("type", type == null ? "" : type));
            } catch (Exception e) {
                if (copy != null) copy.delete();
                say("could not open file");
            }
        }
        if (list.length() == 0) return;
        final String js = "window.openFromNative&&openFromNative("
            + "JSON.parse(" + jsString(list.toString()) + "))";
        runOnUiThread(() -> webView.evaluateJavascript(js, null));
    }

    /** Files of other apps only: an address that points into this app's own
     *  storage is refused. */
    private boolean mayRead(Uri uri) throws Exception {
        if ("content".equals(uri.getScheme())) return true;
        if (!"file".equals(uri.getScheme()) || uri.getPath() == null) return false;
        String path = new File(uri.getPath()).getCanonicalPath();
        return !path.startsWith(getDataDir().getCanonicalPath() + "/")
            && !path.startsWith("/proc/");
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == FILE_CHOOSER && fileCallback != null) {
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null) {
                if (data.getClipData() != null) {
                    int n = data.getClipData().getItemCount();
                    results = new Uri[n];
                    for (int i = 0; i < n; i++) {
                        results[i] = data.getClipData().getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    results = new Uri[]{data.getData()};
                }
            }
            fileCallback.onReceiveValue(results);
            fileCallback = null;
        }
        if (requestCode == SAVE_AS)
            bridge.placeChosen(resultCode == RESULT_OK && data != null
                ? data.getData() : null);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    /** Public bridge class: anonymous/non-public bridge objects have their
     *  @JavascriptInterface methods hidden by WebView reflection on some
     *  Android versions (root cause of silent native-shrink failure). */
    public static class Bridge {
        private final MainActivity act;
        private final WebView webView;
        private final Map<String, File> shrinkIn = new ConcurrentHashMap<>();
        private final Map<String, File> shrinkOut = new ConcurrentHashMap<>();
        private final java.util.Map<String, String> shrinkMeta = new java.util.concurrent.ConcurrentHashMap<>();
        public Bridge(MainActivity act, WebView webView) {
            this.act = act; this.webView = webView;
        }
        /** An id names a temporary file, so it is letters and digits only. */
        private static boolean plainId(String id) {
            return id != null && id.matches("[A-Za-z0-9]{1,32}");
        }
        private File shrinkDir() {
            File d = new File(act.getCacheDir(), "kp26shrink");
            if (!d.exists()) d.mkdirs();
            return d;
        }
        @JavascriptInterface
        public String bridgeInfo() {
            String enc = "none";
            try {
                android.media.MediaCodecList list =
                    new android.media.MediaCodecList(
                        android.media.MediaCodecList.REGULAR_CODECS);
                for (android.media.MediaCodecInfo info : list.getCodecInfos()) {
                    if (!info.isEncoder()) continue;
                    for (String t : info.getSupportedTypes())
                        if (t.equalsIgnoreCase("video/avc")) enc = info.getName();
                }
            } catch (Exception e) { enc = "error:" + e.getMessage(); }
            String version = "unknown";
            try {
                version = act.getPackageManager()
                    .getPackageInfo(act.getPackageName(), 0).versionName;
            } catch (Exception e) { /* stays "unknown" */ }
            try {
                return new JSONObject().put("version", version).put("bridge", true)
                    .put("nativeShrink", true).put("avcEncoder", enc)
                    .put("download", Build.VERSION.SDK_INT >= 29
                        ? "Downloads/KP26" : "a place you pick")
                    .put("android", Build.VERSION.SDK_INT).toString();
            } catch (Exception e) { return "{}"; }
        }
        @JavascriptInterface
        public String echo(String s) { return "echo-ok:" + s + ":" + s.length(); }
        /** One file on its way out of the app. From Android 10 it is written
         *  straight to Downloads/KP26 and stays hidden until it is complete.
         *  Android 8 and 9 have no such place, so there it is a temporary
         *  file first, and the person picks where it goes. */
        private static class Save {
            String name, mime; Uri uri; File file; OutputStream out; boolean share;
        }
        private final Map<String, Save> saves = new ConcurrentHashMap<>();
        private final AtomicInteger counter = new AtomicInteger();
        private volatile String waitingForPlace;

        /** What an earlier run left behind is of no use any more. */
        void clearTemporaryFiles() {
            File[] left = shrinkDir().listFiles();
            if (left != null) for (File f : left) f.delete();
        }
        String newHandover() { return "h" + counter.incrementAndGet(); }
        File handover(String id) { return new File(shrinkDir(), id + ".open"); }

        @JavascriptInterface
        public String readHandover(String id, long offset, int length) {
            return plainId(id) ? readPart(handover(id), offset, length) : "";
        }
        @JavascriptInterface
        public void dropHandover(String id) {
            if (plainId(id)) handover(id).delete();
        }
        @JavascriptInterface
        public String beginSave(String name, String mime) {
            Save s = new Save();
            s.name = name; s.mime = mime;
            try {
                if (Build.VERSION.SDK_INT >= 29) {
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.Downloads.DISPLAY_NAME, name);
                    values.put(MediaStore.Downloads.MIME_TYPE, mime);
                    values.put(MediaStore.Downloads.RELATIVE_PATH,
                            Environment.DIRECTORY_DOWNLOADS + "/KP26");
                    values.put(MediaStore.Downloads.IS_PENDING, 1);
                    s.uri = act.getContentResolver().insert(
                            MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                    if (s.uri == null) return "";
                    s.out = act.getContentResolver().openOutputStream(s.uri);
                } else {
                    s.file = File.createTempFile("save", ".tmp", shrinkDir());
                    s.out = new FileOutputStream(s.file);
                }
                String id = "s" + counter.incrementAndGet();
                saves.put(id, s);
                return id;
            } catch (Exception e) { discard(s); return ""; }
        }
        @JavascriptInterface
        public boolean appendSave(String id, String base64) {
            Save s = id == null ? null : saves.get(id);
            if (s == null) return false;
            try {
                s.out.write(Base64.decode(base64, Base64.DEFAULT));
                return true;
            } catch (Exception e) { return false; }
        }
        @JavascriptInterface
        public void abortSave(String id) {
            Save s = id == null ? null : saves.remove(id);
            if (s != null) discard(s);
        }
        private void discard(Save s) {
            try { if (s.out != null) s.out.close(); } catch (Exception ignored) {}
            if (s.file != null) s.file.delete();
            else if (s.uri != null) try {
                act.getContentResolver().delete(s.uri, null, null);
            } catch (Exception ignored) {}
        }
        @JavascriptInterface
        public void finishSave(String id, boolean share) {
            Save s = id == null ? null : saves.get(id);
            if (s == null) return;
            s.share = share;
            try {
                s.out.close();
                if (s.file == null) {
                    ContentValues done = new ContentValues();
                    done.put(MediaStore.Downloads.IS_PENDING, 0);
                    act.getContentResolver().update(s.uri, done, null, null);
                    saved(id, s);
                    return;
                }
                if (waitingForPlace != null) {
                    failed(id, "another file is being saved");
                    return;
                }
                waitingForPlace = id;
                Intent where = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                where.addCategory(Intent.CATEGORY_OPENABLE);
                where.setType(s.mime);
                where.putExtra(Intent.EXTRA_TITLE, s.name);
                act.runOnUiThread(() -> {
                    try { act.startActivityForResult(where, SAVE_AS); }
                    catch (ActivityNotFoundException e) {
                        waitingForPlace = null;
                        failed(id, "this phone has no app to pick a place with");
                    }
                });
            } catch (Exception e) { failed(id, String.valueOf(e.getMessage())); }
        }
        /** Android 8 and 9: the person picked a place, or none. */
        void placeChosen(Uri place) {
            final String id = waitingForPlace;
            waitingForPlace = null;
            final Save s = id == null ? null : saves.get(id);
            if (s == null) return;
            if (place == null) { failed(id, "cancelled"); return; }
            new Thread(() -> {
                try (InputStream in = new FileInputStream(s.file);
                     OutputStream out = act.getContentResolver().openOutputStream(place)) {
                    byte[] chunk = new byte[65536]; int n;
                    while ((n = in.read(chunk)) > 0) out.write(chunk, 0, n);
                } catch (Exception e) {
                    failed(id, String.valueOf(e.getMessage()));
                    return;
                }
                s.file.delete();
                s.uri = place;
                saved(id, s);
            }).start();
        }
        private void failed(String id, String why) {
            abortSave(id);
            tellSaved(id, why);
        }
        private void saved(String id, Save s) {
            saves.remove(id);
            if (s.share) act.runOnUiThread(() -> {
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType(s.mime);
                send.putExtra(Intent.EXTRA_STREAM, s.uri);
                send.setClipData(ClipData.newRawUri(s.name, s.uri));
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                act.startActivity(Intent.createChooser(send, "Share " + s.name));
            });
            tellSaved(id, "saved");
        }
        private void tellSaved(String id, String how) {
            act.runOnUiThread(() -> webView.evaluateJavascript(
                "window.onNativeSaved&&onNativeSaved('" + id + "',"
                + jsString(how) + ")", null));
        }
        /** A part of a temporary file as base64; "" when there is none. */
        private static String readPart(File f, long offset, int length) {
            try {
                if (f == null || offset < 0 || length < 0 || offset >= f.length()) return "";
                byte[] data = new byte[(int) Math.min(
                    Math.min(length, 1 << 20), f.length() - offset)];
                try (RandomAccessFile raf = new RandomAccessFile(f, "r")) {
                    raf.seek(offset); raf.readFully(data);
                }
                return Base64.encodeToString(data, Base64.NO_WRAP);
            } catch (Exception e) { return ""; }
        }
        @JavascriptInterface
        public boolean beginShrink(String id) {
            if (!plainId(id)) return false;
            try {
                File f = new File(shrinkDir(), id + ".in");
                if (f.exists()) f.delete();
                f.createNewFile();
                shrinkIn.put(id, f);
                return true;
            } catch (Exception e) { return false; }
        }
        @JavascriptInterface
        public boolean appendChunk(String id, String base64) {
            try {
                File f = shrinkIn.get(id);
                if (f == null) return false;
                try (FileOutputStream out = new FileOutputStream(f, true)) {
                    out.write(Base64.decode(base64, Base64.DEFAULT));
                }
                return true;
            } catch (Exception e) { return false; }
        }
        @JavascriptInterface
        public void finishShrink(final String id, int ratioPercent) {
            if (!plainId(id)) return;
            new Thread(() -> {
                try {
                    File in = shrinkIn.get(id);
                    if (in == null) throw new Exception("no input file");
                    if (in.length() == 0) throw new Exception("empty input");
                    File out = new File(shrinkDir(), id + ".out.mp4");
                    if (out.exists()) out.delete();
                    VideoTranscoder.transcode(in, out,
                            Math.max(5, Math.min(90, ratioPercent)) / 100.0,
                            pct -> act.runOnUiThread(() ->
                                webView.evaluateJavascript(
                                    "window.onNativeShrinkProgress&&"
                                    + "onNativeShrinkProgress('" + id + "',"
                                    + pct + ")", null)));
                    if (!out.exists() || out.length() == 0)
                        throw new Exception("transcoder produced no output");
                    shrinkOut.put(id, out);
                    final long size = out.length();
                    act.runOnUiThread(() -> webView.evaluateJavascript(
                            "window.onNativeShrink&&onNativeShrink('"
                            + id + "',true," + size + ",'')", null));
                } catch (Throwable e) {
                    String msg = e.getClass().getSimpleName() + ": "
                            + String.valueOf(e.getMessage());
                    act.runOnUiThread(() -> webView.evaluateJavascript(
                            "window.onNativeShrink&&onNativeShrink('"
                            + id + "',false,0," + jsString(msg) + ")", null));
                }
            }).start();
        }
                @JavascriptInterface
        public void finishAudioShrink(String id, String mode) {
            File in = shrinkIn.get(id); if (in == null) return;
            File out = new File(in.getParentFile(), id + ".out.m4a"); shrinkOut.put(id, out);
            new Thread(() -> { try {
                AudioTranscoder.Result r = AudioTranscoder.transcode(in, out, mode, pct -> {
                    final int p2 = pct;
                    act.runOnUiThread(() -> webView.evaluateJavascript(
                        "window.onNativeShrinkProgress&&onNativeShrinkProgress(\"" + id + "\"," + p2 + ")", null));
                });
                shrinkMeta.put(id, "{\"codec\":\"aac\",\"bitrate\":" + r.bitrate + ",\"sampleRate\":" + r.sampleRate + ",\"channels\":" + r.channels + ",\"durationUs\":" + r.durationUs + "}");
                act.runOnUiThread(() -> webView.evaluateJavascript(
                    "window.onNativeShrink&&onNativeShrink(\"" + id + "\",true," + out.length() + ",null)", null));
            } catch (Exception e) {
                String msg = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage());
                act.runOnUiThread(() -> webView.evaluateJavascript(
                    "window.onNativeShrink&&onNativeShrink(\"" + id + "\",false,0," + jsString(msg) + ")", null));
            } }).start();
        }
        @JavascriptInterface
        public String shrinkMeta(String id) { return shrinkMeta.getOrDefault(id, "{}"); }
@JavascriptInterface
        public String readResultChunk(String id, long offset, int length) {
            return readPart(shrinkOut.get(id), offset, length);
        }
        @JavascriptInterface
        public void cleanupShrink(String id) {
            File in = shrinkIn.remove(id);
            File out = shrinkOut.remove(id);
            if (in != null) in.delete();
            if (out != null) out.delete();
        }
    }
}
