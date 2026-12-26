// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
// Conducted independently; not an official Brunel University London project.
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.shrink;

import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;
import java.io.File;
import java.nio.ByteBuffer;

/**
 * Native video transcoder: MediaExtractor -> MediaCodec decoder
 * -> FrameScaler (the whole picture at the new size) -> MediaCodec AVC encoder (720p max long edge 1280, ~35% of original
 * bitrate capped at 1.5 Mbps) -> MediaMuxer MP4. Audio track is copied
 * compressed (passthrough) in a second muxing pass. Rotation metadata is
 * preserved via the muxer orientation hint.
 */
public class VideoTranscoder {
    public interface Progress { void onProgress(int percent); }

    public static void transcode(File in, File out, double ratio, Progress cb)
            throws Exception {
        File videoOnly = new File(out.getParent(), out.getName() + ".v.mp4");
        try {
            transcodeVideo(in, videoOnly, ratio, cb);
            remuxWithAudio(in, videoOnly, out);
        } finally {
            if (videoOnly.exists()) videoOnly.delete();
        }
    }

    private static void transcodeVideo(File in, File out, double ratio,
                                       Progress cb) throws Exception {
        MediaExtractor ex = new MediaExtractor();
        ex.setDataSource(in.getAbsolutePath());
        int vTrack = -1; MediaFormat vFmt = null;
        for (int i = 0; i < ex.getTrackCount(); i++) {
            MediaFormat f = ex.getTrackFormat(i);
            String mime = f.getString(MediaFormat.KEY_MIME);
            if (mime != null && mime.startsWith("video/")) { vTrack = i; vFmt = f; break; }
        }
        if (vTrack < 0) { ex.release(); throw new Exception("no video track"); }
        ex.selectTrack(vTrack);
        int w = vFmt.getInteger(MediaFormat.KEY_WIDTH);
        int h = vFmt.getInteger(MediaFormat.KEY_HEIGHT);
        int rotation = vFmt.containsKey(MediaFormat.KEY_ROTATION)
                ? vFmt.getInteger(MediaFormat.KEY_ROTATION) : 0;
        long durationUs = vFmt.containsKey(MediaFormat.KEY_DURATION)
                ? vFmt.getLong(MediaFormat.KEY_DURATION) : 0;
        double scale = Math.min(1.0, 1280.0 / Math.max(w, h));
        int ow = Math.max(2, (int) Math.round(w * scale / 2) * 2);
        int oh = Math.max(2, (int) Math.round(h * scale / 2) * 2);
        long origBps = durationUs > 0
                ? (long) (in.length() * 8.0 * 1000000.0 / durationUs) : 4000000;
        int bitrate = (int) Math.max(250000,
                Math.min(1500000, origBps * ratio));

        MediaFormat encFmt = MediaFormat.createVideoFormat(
                MediaFormat.MIMETYPE_VIDEO_AVC, ow, oh);
        encFmt.setInteger(MediaFormat.KEY_COLOR_FORMAT,
                MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        encFmt.setInteger(MediaFormat.KEY_BIT_RATE, bitrate);
        encFmt.setInteger(MediaFormat.KEY_FRAME_RATE, 30);
        encFmt.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 2);
        MediaCodec encoder = MediaCodec.createEncoderByType(
                MediaFormat.MIMETYPE_VIDEO_AVC);
        encoder.configure(encFmt, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        android.view.Surface surface = encoder.createInputSurface();
        encoder.start();
        // The turn of a video goes into the new file as a note, like in the
        // original. The decoder must not turn the pictures as well.
        if (rotation != 0) vFmt.setInteger(MediaFormat.KEY_ROTATION, 0);
        FrameScaler scaler = new FrameScaler(surface, ow, oh);

        MediaCodec decoder = MediaCodec.createDecoderByType(
                vFmt.getString(MediaFormat.KEY_MIME));
        decoder.configure(vFmt, scaler.input(), null, 0);
        decoder.start();

        MediaMuxer muxer = new MediaMuxer(out.getAbsolutePath(),
                MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        if (rotation != 0) muxer.setOrientationHint(rotation);
        int muxTrack = -1; boolean muxStarted = false;
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        boolean inputDone = false, decoderDone = false, encoderDone = false;
        long firstFrameUs = Long.MIN_VALUE; long firstEncoderUs = Long.MIN_VALUE; long lastEncoderUs = -1L;
        long stallDeadline = System.currentTimeMillis() + 120000;
        long lastProgress = -1;
        try {
            while (!encoderDone) {
                if (System.currentTimeMillis() > stallDeadline)
                    throw new Exception("transcoder stalled (no progress 120s)");
                if (!inputDone) {
                    int idx = decoder.dequeueInputBuffer(10000);
                    if (idx >= 0) {
                        ByteBuffer buf = decoder.getInputBuffer(idx);
                        int size = ex.readSampleData(buf, 0);
                        if (size < 0) {
                            decoder.queueInputBuffer(idx, 0, 0, 0,
                                    MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            inputDone = true;
                        } else {
                            decoder.queueInputBuffer(idx, 0, size,
                                    ex.getSampleTime(), 0);
                            ex.advance();
                        }
                    }
                }
                if (!decoderDone) {
                    int idx = decoder.dequeueOutputBuffer(info, 10000);
                    if (idx >= 0) {
                        boolean eos = (info.flags
                                & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                        boolean picture = info.size > 0;
                        long time = info.presentationTimeUs;
                        decoder.releaseOutputBuffer(idx, picture);
                        if (picture) {
                        if (firstFrameUs == Long.MIN_VALUE) firstFrameUs = time;
                        scaler.pass(Math.max(0L, time - firstFrameUs));
                    }
                        if (eos) {
                            decoderDone = true;
                            encoder.signalEndOfInputStream();
                        }
                    }
                }
                int eIdx = encoder.dequeueOutputBuffer(info, 10000);
                if (eIdx == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    muxTrack = muxer.addTrack(encoder.getOutputFormat());
                    muxer.start(); muxStarted = true;
                } else if (eIdx >= 0) {
                    ByteBuffer buf = encoder.getOutputBuffer(eIdx);
                    if ((info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0)
                        info.size = 0;
                    if (info.size > 0 && muxStarted) {
                        buf.position(info.offset);
                        buf.limit(info.offset + info.size);
                        if (firstEncoderUs == Long.MIN_VALUE) firstEncoderUs = info.presentationTimeUs; info.presentationTimeUs = rebase(info.presentationTimeUs, firstEncoderUs, lastEncoderUs); lastEncoderUs = info.presentationTimeUs;
                            muxer.writeSampleData(muxTrack, buf, info);
                        if (cb != null && durationUs > 0) {
                            long pct = Math.min(99,
                                    info.presentationTimeUs * 100 / durationUs);
                            stallDeadline = System.currentTimeMillis() + 120000;
                        if (pct != lastProgress) {
                                lastProgress = pct; cb.onProgress((int) pct);
                            }
                        }
                    }
                    boolean eos = (info.flags
                            & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                    encoder.releaseOutputBuffer(eIdx, false);
                    if (eos) encoderDone = true;
                }
            }
        } finally {
            try { decoder.stop(); } catch (Exception ignored) {}
            decoder.release();
            try { encoder.stop(); } catch (Exception ignored) {}
            encoder.release();
            scaler.release();
            surface.release();
            if (muxStarted) { try { muxer.stop(); } catch (Exception ignored) {} }
            muxer.release();
            ex.release();
        }
        if (cb != null) cb.onProgress(100);
    }

    /** Second pass: copy transcoded video + original audio (passthrough). */
    private static void remuxWithAudio(File orig, File videoOnly, File out)
            throws Exception {
        MediaExtractor vEx = new MediaExtractor();
        vEx.setDataSource(videoOnly.getAbsolutePath());
        MediaExtractor aEx = new MediaExtractor();
        aEx.setDataSource(orig.getAbsolutePath());
        int vTrack = -1, aTrack = -1, rotation = 0;
        for (int i = 0; i < vEx.getTrackCount(); i++) {
            String m = vEx.getTrackFormat(i).getString(MediaFormat.KEY_MIME);
            if (m != null && m.startsWith("video/")) { vTrack = i; break; }
        }
        for (int i = 0; i < aEx.getTrackCount(); i++) {
            MediaFormat f = aEx.getTrackFormat(i);
            String m = f.getString(MediaFormat.KEY_MIME);
            if (m != null && m.startsWith("audio/")) aTrack = i;
            if (m != null && m.startsWith("video/")
                    && f.containsKey(MediaFormat.KEY_ROTATION))
                rotation = f.getInteger(MediaFormat.KEY_ROTATION);
        }
        if (vTrack < 0) { vEx.release(); aEx.release();
            throw new Exception("transcoded video missing"); }
        if (aTrack < 0) { // no audio: video-only file is the result
            vEx.release(); aEx.release();
            if (out.exists()) out.delete();
            if (!videoOnly.renameTo(out)) throw new Exception("rename failed");
            return;
        }
        MediaMuxer muxer = new MediaMuxer(out.getAbsolutePath(),
                MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        if (rotation != 0) muxer.setOrientationHint(rotation);
        int outV = muxer.addTrack(vEx.getTrackFormat(vTrack));
        int outA = muxer.addTrack(aEx.getTrackFormat(aTrack));
        vEx.selectTrack(vTrack); aEx.selectTrack(aTrack);
        muxer.start();
        long firstVideoUs = vEx.getSampleTime();
        long firstAudioUs = aEx.getSampleTime();
        long baseUs = firstAudioUs < 0 ? Math.max(0L, firstVideoUs) : firstVideoUs < 0 ? Math.max(0L, firstAudioUs) : Math.min(firstVideoUs, firstAudioUs);
        long lastVideoUs = -1L;
        long lastAudioUs = -1L;
        // Interleave by timestamp: MediaMuxer rejects/stalls on
        // all-video-then-all-audio (non-chronological) sample order.
        ByteBuffer vBuf = ByteBuffer.allocate(2 * 1024 * 1024);
        ByteBuffer aBuf = ByteBuffer.allocate(1024 * 1024);
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        boolean vDone = false, aDone = false;
        while (!vDone || !aDone) {
            long vTime = vDone ? Long.MAX_VALUE : vEx.getSampleTime();
            long aTime = aDone ? Long.MAX_VALUE : aEx.getSampleTime();
            if (vTime < 0) { vDone = true; continue; }
            if (aTime < 0) { aDone = true; continue; }
            if (vTime <= aTime) {
                int size = vEx.readSampleData(vBuf, 0);
                if (size < 0) { vDone = true; continue; }
                info.offset = 0; info.size = size;
                info.presentationTimeUs = rebase(vTime, baseUs, lastVideoUs); lastVideoUs = info.presentationTimeUs;
                info.flags = vEx.getSampleFlags();
                muxer.writeSampleData(outV, vBuf, info);
                vEx.advance();
            } else {
                int size = aEx.readSampleData(aBuf, 0);
                if (size < 0) { aDone = true; continue; }
                info.offset = 0; info.size = size;
                info.presentationTimeUs = rebase(aTime, baseUs, lastAudioUs); lastAudioUs = info.presentationTimeUs;
                info.flags = aEx.getSampleFlags();
                muxer.writeSampleData(outA, aBuf, info);
                aEx.advance();
            }
        }
        muxer.stop(); muxer.release(); vEx.release(); aEx.release();
    }

    private static void copyTrack(MediaExtractor ex, MediaMuxer muxer, int track) {
        ByteBuffer buf = ByteBuffer.allocate(1024 * 1024);
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        long copyBaseUs = Math.max(0L, ex.getSampleTime()); long copyLastUs = -1L;
        while (true) {
            int size = ex.readSampleData(buf, 0);
            if (size < 0) break;
            info.offset = 0; info.size = size;
            info.presentationTimeUs = rebase(ex.getSampleTime(), copyBaseUs, copyLastUs); copyLastUs = info.presentationTimeUs;
            info.flags = ex.getSampleFlags();
            muxer.writeSampleData(track, buf, info);
            ex.advance();
        }
    }

    // Rebase to the common zero shared by both tracks, preserving
    // relative A/V offset and strict monotonicity per track.
    private static long rebase(long t, long base, long last) {
        long pts = Math.max(0L, t - base);
        return pts <= last ? last + 1L : pts;
    }
}
