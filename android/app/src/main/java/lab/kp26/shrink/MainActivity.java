// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
// Conducted independently; not an official Brunel University London project.
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.shrink;

import android.app.Activity;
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
import java.util.HashMap;
import java.util.Map;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import android.webkit.WebResourceRequest;
import android.database.Cursor;
import android.provider.OpenableColumns;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private WebView webView;
    private ValueCallback<Uri[]> fileCallback;
    private static final int FILE_CHOOSER = 26;
    /** The app is this one page, packed into the APK. */
    private static final String APP_PAGE = "file:///android_asset/index.html";
    /** A file handed over by another app is passed to the page in one piece. */
    private static final long MAX_HANDOVER_BYTES = 64L * 1024 * 1024;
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
                fileCallback = callback;
                Intent intent = params.createIntent();
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                startActivityForResult(intent, FILE_CHOOSER);
                return true;
            }
        });
        webView.addJavascriptInterface(new Bridge(this, webView), "KP26Android");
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
        Uri uri = null;
        try {
            if (Intent.ACTION_VIEW.equals(intent.getAction())) uri = intent.getData();
            else if (Intent.ACTION_SEND.equals(intent.getAction())) {
                // Any app can send an intent here; what it carries is checked, not trusted.
                Object stream = intent.getParcelableExtra(Intent.EXTRA_STREAM);
                if (stream instanceof Uri) uri = (Uri) stream;
            }
        } catch (RuntimeException e) { return; }
        if (uri == null) return;
        final Uri fileUri = uri;
        new Thread(() -> {
            try (InputStream in = getContentResolver().openInputStream(fileUri)) {
                ByteArrayOutputStream buf = new ByteArrayOutputStream();
                byte[] chunk = new byte[65536]; int n; long total = 0;
                while ((n = in.read(chunk)) > 0) {
                    total += n;
                    if (total > MAX_HANDOVER_BYTES) {
                        runOnUiThread(() -> Toast.makeText(MainActivity.this,
                            "KP26: that file is too large to hand over. Open it "
                            + "from inside the app with Add to library or Open .kp26.",
                            Toast.LENGTH_LONG).show());
                        return;
                    }
                    buf.write(chunk, 0, n);
                }
                String b64 = Base64.encodeToString(buf.toByteArray(), Base64.NO_WRAP);
                String name = "opened.kp26";
                try (Cursor c = getContentResolver().query(fileUri,
                        new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                    if (c != null && c.moveToFirst()) name = c.getString(0);
                } catch (Exception ignored) {}
                // b64 is letters, digits, + / = only; the name is any text at all.
                final String js = "window.openKp26FromNative&&openKp26FromNative('"
                    + b64 + "'," + jsString(name) + ")";
                runOnUiThread(() -> webView.evaluateJavascript(js, null));
            } catch (Exception | OutOfMemoryError e) {
                runOnUiThread(() -> Toast.makeText(MainActivity.this,
                    "KP26: could not open file", Toast.LENGTH_LONG).show());
            }
        }).start();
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
        private final Map<String, File> shrinkIn = new HashMap<>();
        private final Map<String, File> shrinkOut = new HashMap<>();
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
                    .put("download", Build.VERSION.SDK_INT >= 29)
                    .put("android", Build.VERSION.SDK_INT).toString();
            } catch (Exception e) { return "{}"; }
        }
        @JavascriptInterface
        public String echo(String s) { return "echo-ok:" + s + ":" + s.length(); }
        @JavascriptInterface
        public boolean saveFile(String name, String mime, String base64) {
            // The shared Downloads collection exists from Android 10 (API 29).
            // On Android 8 and 9 this says so (false) instead of failing in a
            // way the page cannot report.
            if (Build.VERSION.SDK_INT < 29) return false;
            try {
                byte[] data = Base64.decode(base64, Base64.DEFAULT);
                ContentValues values = new ContentValues();
                values.put(MediaStore.Downloads.DISPLAY_NAME, name);
                values.put(MediaStore.Downloads.MIME_TYPE, mime);
                values.put(MediaStore.Downloads.RELATIVE_PATH,
                        Environment.DIRECTORY_DOWNLOADS + "/KP26");
                Uri uri = act.getContentResolver().insert(
                        MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                if (uri == null) return false;
                try (OutputStream out =
                             act.getContentResolver().openOutputStream(uri)) {
                    out.write(data);
                }
                act.runOnUiThread(() -> Toast.makeText(act,
                        "Saved to Downloads/KP26: " + name,
                        Toast.LENGTH_LONG).show());
                return true;
            } catch (Exception e) { return false; }
        }
        @JavascriptInterface
        public boolean shareFile(String name, String mime, String base64) {
            if (Build.VERSION.SDK_INT < 29) return false;
            try {
                byte[] data = Base64.decode(base64, Base64.DEFAULT);
                ContentValues values = new ContentValues();
                values.put(MediaStore.Downloads.DISPLAY_NAME, name);
                values.put(MediaStore.Downloads.MIME_TYPE, mime);
                values.put(MediaStore.Downloads.RELATIVE_PATH,
                        Environment.DIRECTORY_DOWNLOADS + "/KP26");
                Uri uri = act.getContentResolver().insert(
                        MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                if (uri == null) return false;
                try (OutputStream out =
                             act.getContentResolver().openOutputStream(uri)) {
                    out.write(data);
                }
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType(mime);
                send.putExtra(Intent.EXTRA_STREAM, uri);
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                act.runOnUiThread(() -> act.startActivity(
                        Intent.createChooser(send, "Share " + name)));
                return true;
            } catch (Exception e) { return false; }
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
        public String readResultChunk(String id, long offset, int length) {
            try {
                File f = shrinkOut.get(id);
                if (f == null || offset >= f.length()) return "";
                int len = (int) Math.min(length, f.length() - offset);
                byte[] data = new byte[len];
                try (RandomAccessFile raf = new RandomAccessFile(f, "r")) {
                    raf.seek(offset); raf.readFully(data);
                }
                return Base64.encodeToString(data, Base64.NO_WRAP);
            } catch (Exception e) { return ""; }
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
