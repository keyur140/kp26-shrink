// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
// Conducted independently; not an official Brunel University London project.
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.shrink;

import android.graphics.SurfaceTexture;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLExt;
import android.opengl.EGLSurface;
import android.opengl.GLES11Ext;
import android.opengl.GLES20;
import android.os.Handler;
import android.os.HandlerThread;
import android.view.Surface;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/**
 * Draws every picture of the decoder, whole and at the new size, into the
 * encoder. A decoder that writes straight into an encoder of a smaller size
 * is not scaled on every phone: some cut out the top left part instead.
 * All calls except the constructor's callback come from one thread.
 */
final class FrameScaler {
    private static final String VERTEX =
        "attribute vec2 at; varying vec2 seen;"
        + "void main() { gl_Position = vec4(at, 0.0, 1.0); seen = at * 0.5 + 0.5; }";
    /** Four samples for each new pixel, so that fine lines do not flicker. */
    private static final String FRAGMENT =
        "#extension GL_OES_EGL_image_external : require\n"
        + "precision highp float; varying vec2 seen; uniform vec2 quarter;"
        + "uniform mat4 turn; uniform samplerExternalOES picture;"
        + "vec4 part(float x, float y) { return texture2D(picture,"
        + " (turn * vec4(seen + quarter * vec2(x, y), 0.0, 1.0)).xy); }"
        + "void main() { gl_FragColor = 0.25 * (part(-1.0, -1.0) + part(1.0, -1.0)"
        + " + part(-1.0, 1.0) + part(1.0, 1.0)); }";

    private final int width, height;
    private EGLDisplay display = EGL14.EGL_NO_DISPLAY;
    private EGLContext context = EGL14.EGL_NO_CONTEXT;
    private EGLSurface target = EGL14.EGL_NO_SURFACE;
    private SurfaceTexture texture;
    private Surface input;
    private HandlerThread thread;
    private int program;
    private final Object lock = new Object();
    private boolean arrived;

    FrameScaler(Surface encoderInput, int width, int height) throws Exception {
        this.width = width; this.height = height;
        try { open(encoderInput); }
        catch (Exception e) { release(); throw e; }
    }

    private void open(Surface encoderInput) throws Exception {
        display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        int[] v = new int[2];
        if (!EGL14.eglInitialize(display, v, 0, v, 1)) throw new Exception("no EGL");
        int[] wanted = {EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
            EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT,
            EGLExt.EGL_RECORDABLE_ANDROID, 1, EGL14.EGL_NONE};
        EGLConfig[] configs = new EGLConfig[1];
        if (!EGL14.eglChooseConfig(display, wanted, 0, configs, 0, 1, v, 0) || v[0] < 1)
            throw new Exception("no EGL configuration for recording");
        context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT,
            new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE}, 0);
        target = EGL14.eglCreateWindowSurface(display, configs[0], encoderInput,
            new int[]{EGL14.EGL_NONE}, 0);
        if (!EGL14.eglMakeCurrent(display, target, target, context))
            throw new Exception("EGL error " + EGL14.eglGetError());

        program = GLES20.glCreateProgram();
        attach(GLES20.GL_VERTEX_SHADER, VERTEX);
        attach(GLES20.GL_FRAGMENT_SHADER, FRAGMENT);
        GLES20.glLinkProgram(program);
        GLES20.glGetProgramiv(program, GLES20.GL_LINK_STATUS, v, 0);
        if (v[0] == 0) throw new Exception("GL link: " + GLES20.glGetProgramInfoLog(program));

        GLES20.glGenTextures(1, v, 0);
        int kind = GLES11Ext.GL_TEXTURE_EXTERNAL_OES;
        GLES20.glBindTexture(kind, v[0]);
        GLES20.glTexParameteri(kind, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
        GLES20.glTexParameteri(kind, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
        GLES20.glTexParameteri(kind, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(kind, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        texture = new SurfaceTexture(v[0]);
        thread = new HandlerThread("kp26-frames");
        thread.start();
        texture.setOnFrameAvailableListener(t -> {
            synchronized (lock) { arrived = true; lock.notifyAll(); }
        }, new Handler(thread.getLooper()));
        input = new Surface(texture);
    }

    private void attach(int kind, String source) throws Exception {
        int shader = GLES20.glCreateShader(kind);
        GLES20.glShaderSource(shader, source);
        GLES20.glCompileShader(shader);
        int[] ok = new int[1];
        GLES20.glGetShaderiv(shader, GLES20.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) throw new Exception("GL shader: " + GLES20.glGetShaderInfoLog(shader));
        GLES20.glAttachShader(program, shader);
    }

    /** The decoder writes its pictures here. */
    Surface input() { return input; }

    /** Waits for the picture the decoder has just given out, and hands it on. */
    void pass(long timeUs) throws Exception {
        synchronized (lock) {
            long end = System.currentTimeMillis() + 10000;
            while (!arrived) {
                long left = end - System.currentTimeMillis();
                if (left <= 0) throw new Exception("a picture of the video did not arrive");
                lock.wait(left);
            }
            arrived = false;
        }
        texture.updateTexImage();
        float[] turn = new float[16];
        texture.getTransformMatrix(turn);
        FloatBuffer corners = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
        corners.put(new float[]{-1, -1, 1, -1, -1, 1, 1, 1}).position(0);
        GLES20.glViewport(0, 0, width, height);
        GLES20.glUseProgram(program);
        int at = GLES20.glGetAttribLocation(program, "at");
        GLES20.glEnableVertexAttribArray(at);
        GLES20.glVertexAttribPointer(at, 2, GLES20.GL_FLOAT, false, 0, corners);
        GLES20.glUniformMatrix4fv(GLES20.glGetUniformLocation(program, "turn"), 1, false, turn, 0);
        GLES20.glUniform2f(GLES20.glGetUniformLocation(program, "quarter"), 0.25f / width, 0.25f / height);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
        if (timeUs < 20000) {   // PROBE, to be removed
            StringBuilder s = new StringBuilder("PROBE dataspace " + (android.os.Build.VERSION.SDK_INT >= 33 ? texture.getDataSpace() : -1));
            for (int i = 1; i < 12; i++) {
                ByteBuffer px = ByteBuffer.allocateDirect(4);
                GLES20.glReadPixels(i * width / 12, height / 2, 1, 1, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, px);
                s.append(" ").append(px.get(0) & 255).append(",").append(px.get(1) & 255).append(",").append(px.get(2) & 255);
            }
            android.util.Log.w("kp26", s + " renderer " + GLES20.glGetString(GLES20.GL_RENDERER));
        }
        int error = GLES20.glGetError();
        if (error != GLES20.GL_NO_ERROR) throw new Exception("GL error " + error);
        EGLExt.eglPresentationTimeANDROID(display, target, timeUs * 1000);
        if (!EGL14.eglSwapBuffers(display, target))
            throw new Exception("the encoder did not take a picture");
    }

    void release() {
        if (input != null) input.release();
        if (texture != null) texture.release();
        if (thread != null) thread.quitSafely();
        if (display != EGL14.EGL_NO_DISPLAY) {
            EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
            if (target != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(display, target);
            if (context != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(display, context);
            EGL14.eglReleaseThread();
        }
        display = EGL14.EGL_NO_DISPLAY;
    }
}
