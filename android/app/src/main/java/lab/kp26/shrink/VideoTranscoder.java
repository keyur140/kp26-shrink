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
 * -> FrameScaler (the whole picture at the new size) -> MediaCodec AVC encoder (Smart and Max: 720p max long edge 1280,
 * ~35% of original bitrate capped at 1.5 Mbps; Advanced: as the person has set it) -> MediaMuxer MP4. Audio track is copied
 * compressed (passthrough) in a second muxing pass. Rotation metadata is
 * preserved via the muxer orientation hint.
 *
 * Picture and sound stay together: both keep their distance from one common start. When the picture starts later than
 * the sound, the first picture is shown from the start. The gap could also be written as an "edit list", but Android 10
 * and older do not read one, and there the sound would come at the wrong time.
 */
public class VideoTranscoder {
    public interface Progress { void onProgress(int percent); }

    /** What the new video is to be like. As it stands here, it is Smart. */
    public static final class Plan {
        /** This part of the original's bitrate, when no bitrate is given. */
        double ratio = 0.35;
        /** Bits a second for the pictures; 0 means by the ratio. */
        int bitrate = 0;
        /** The picture as it is seen gets at most this size. */
        int width = 1280, height = 1280;
        /** At most so many pictures a second; 0 means all of them. */
        int fps = 0;
        /** Both sides on their own, instead of the same shape. */
        boolean stretch = false;
        /** A smaller picture is made larger, up to the size. */
        boolean grow = false;
        /** The whole file gets at most so many bytes; 0 means no limit. */
        long limit = 0;
    }

    public static void transcode(File in, File out, Plan plan, Progress cb)
            throws Exception {
        File videoOnly = new File(out.getParent(), out.getName() + ".v.mp4");
        try {
            long startUs = transcodeVideo(in, videoOnly, plan, cb);
            addSound(in, videoOnly, out, startUs);
        } finally {
            if (videoOnly.exists()) videoOnly.delete();
        }
    }

    /** So much of a sound may lie before the start: a decoder needs a lead-in. */
    private static final long LEAD_IN_US = 50000;

    /** The first track of a kind ("video/" or "audio/"), read packet by packet. */
    private static final class Track implements AutoCloseable {
        final MediaExtractor from = new MediaExtractor();
        MediaFormat format;   // null when the file has no such track
        long missing;         // what Android leaves out of the times, see EditList

        Track(File file, String kind) throws Exception {
            try {
                from.setDataSource(file.getAbsolutePath());
                for (int i = 0; format == null && i < from.getTrackCount(); i++) {
                    MediaFormat f = from.getTrackFormat(i);
                    String mime = f.getString(MediaFormat.KEY_MIME);
                    if (mime != null && mime.startsWith(kind)) { from.selectTrack(i); format = f; }
                }
                if (more()) missing = EditList.missing(file, kind.startsWith("v") ? "vide" : "soun", time());
            } catch (Exception e) { from.release(); throw e; }
        }

        /**
         * Whether another packet is there. Its time cannot tell: since Android 11 the first packets of
         * a sound may lie before zero. Up to app 1.3.1 that was taken for the end, and the sound was lost.
         */
        boolean more() { return format != null && from.getSampleTrackIndex() >= 0; }

        long time() { return from.getSampleTime() + missing; }

        ByteBuffer room() {
            int most = format.containsKey(MediaFormat.KEY_MAX_INPUT_SIZE)
                    ? format.getInteger(MediaFormat.KEY_MAX_INPUT_SIZE) : 0;
            return ByteBuffer.allocate(Math.max(2 * 1024 * 1024, most));
        }

        @Override public void close() { from.release(); }
    }

    /** The first sound track, from where a player starts it. */
    private static Track sound(File file) throws Exception {
        Track sound = new Track(file, "audio/");
        while (sound.more() && sound.time() < -LEAD_IN_US) sound.from.advance();
        return sound;
    }

    private static int even(double side) {
        return Math.max(2, (int) Math.round(side / 2) * 2);
    }

    /** The bytes of the first sound track: it is copied as it is. */
    private static long soundBytes(File file) throws Exception {
        try (Track sound = sound(file)) {
            long sum = 0;
            if (sound.more())
                for (ByteBuffer buf = sound.room(); sound.more(); sound.from.advance())
                    sum += Math.max(0, sound.from.readSampleData(buf, 0));
            return sum;
        }
    }

    /**
     * First pass: the new pictures alone. Gives the moment of the original at which the new file starts:
     * where its picture or its sound starts, whichever comes first.
     */
    private static long transcodeVideo(File in, File out, Plan plan,
                                       Progress cb) throws Exception {
        long soundUs = Long.MAX_VALUE;
        try (Track sound = sound(in)) { if (sound.more()) soundUs = sound.time(); }
        Track film = new Track(in, "video/");
        if (!film.more()) { film.close(); throw new Exception("no video track"); }
        MediaExtractor ex = film.from;
        MediaFormat vFmt = film.format;
        // Pictures that were cut away can still be in the file, with times
        // below zero, and no player shows them. The last of them are decoded,
        // because the next ones are built on them, and are then left out.
        long lift = 0;   // a decoder gets no time below zero
        if (film.time() < 0) {
            ex.seekTo(-film.missing, MediaExtractor.SEEK_TO_PREVIOUS_SYNC);
            lift = 10000000L - Math.min(0L, film.time());
        }
        int w = vFmt.getInteger(MediaFormat.KEY_WIDTH);
        int h = vFmt.getInteger(MediaFormat.KEY_HEIGHT);
        int rotation = vFmt.containsKey(MediaFormat.KEY_ROTATION)
                ? vFmt.getInteger(MediaFormat.KEY_ROTATION) : 0;
        long durationUs = vFmt.containsKey(MediaFormat.KEY_DURATION)
                ? vFmt.getLong(MediaFormat.KEY_DURATION) : 0;
        // The size is meant for the picture as it is seen. A video that is
        // stored lying on its side gets the two sides the other way round.
        boolean lying = rotation == 90 || rotation == 270;
        double most = plan.grow ? Double.MAX_VALUE : 1.0;
        double sx = Math.min(most, (lying ? plan.height : plan.width) / (double) w);
        double sy = Math.min(most, (lying ? plan.width : plan.height) / (double) h);
        if (!plan.stretch) sx = sy = Math.min(sx, sy);
        int ow = even(w * sx), oh = even(h * sy);
        long origBps = durationUs > 0
                ? (long) (in.length() * 8.0 * 1000000.0 / durationUs) : 4000000;
        int bitrate = plan.bitrate > 0 ? plan.bitrate : (int) Math.max(250000,
                Math.min(1500000, origBps * plan.ratio));
        if (plan.limit > 0 && durationUs > 0) {
            // A tenth stays free for what a video file holds besides pictures and sound.
            double room = plan.limit * 0.9 - soundBytes(in);
            bitrate = (int) Math.min(bitrate, room * 8.0 * 1000000.0 / durationUs);
            if (bitrate < 50000)
                throw new Exception("the size limit is too small for a video of "
                        + durationUs / 1000000 + " seconds");
        }

        MediaFormat encFmt = MediaFormat.createVideoFormat(
                MediaFormat.MIMETYPE_VIDEO_AVC, ow, oh);
        encFmt.setInteger(MediaFormat.KEY_COLOR_FORMAT,
                MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        encFmt.setInteger(MediaFormat.KEY_BIT_RATE, bitrate);
        encFmt.setInteger(MediaFormat.KEY_FRAME_RATE, plan.fps > 0 ? plan.fps : 30);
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
        long startUs = Long.MIN_VALUE;   // the start of the new file, in the time of the original
        long dueUs = 0;   // when the next picture is wanted
        boolean written = false;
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
                                    film.time() + lift, 0);
                            ex.advance();
                        }
                    }
                }
                if (!decoderDone) {
                    int idx = decoder.dequeueOutputBuffer(info, 10000);
                    if (idx >= 0) {
                        boolean eos = (info.flags
                                & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                        long time = info.presentationTimeUs - lift;
                        // The picture that is just being shown at zero may have begun a little earlier.
                        boolean picture = info.size > 0 && time > -33000;
                        long at = 0;   // the first picture is shown from the start
                        if (picture && startUs == Long.MIN_VALUE) startUs = Math.min(time, soundUs);
                        else if (picture) at = time - startUs;
                        if (picture && plan.fps > 0) {
                            // Fewer pictures a second: one that comes too early is left out.
                            if (at + 500 < dueUs) picture = false;
                            else dueUs = Math.max(dueUs, at - 1000000L / plan.fps) + 1000000L / plan.fps;
                        }
                        decoder.releaseOutputBuffer(idx, picture);
                        if (picture) scaler.pass(at);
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
                        if (!written) info.presentationTimeUs = 0;
                        written = true;
                        muxer.writeSampleData(muxTrack, buf, info);
                        stallDeadline = System.currentTimeMillis() + 120000;
                        if (cb != null && durationUs > 0) {
                            long pct = Math.min(99,
                                    info.presentationTimeUs * 100 / durationUs);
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
            film.close();
        }
        if (!written) throw new Exception("the new video has no pictures");
        if (cb != null) cb.onProgress(100);
        return startUs;
    }

    /** Second pass: the new pictures, and the sound of the original as it is. */
    private static void addSound(File original, File pictures, File out, long startUs)
            throws Exception {
        long bytes = soundBytes(original);
        if (bytes == 0) { // no sound: the pictures are the whole video
            if (out.exists()) out.delete();
            if (!pictures.renameTo(out)) throw new Exception("rename failed");
            return;
        }
        MediaMuxer muxer = new MediaMuxer(out.getAbsolutePath(),
                MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        try (Track picture = new Track(pictures, "video/"); Track sound = sound(original)) {
            if (picture.format.containsKey(MediaFormat.KEY_ROTATION))
                muxer.setOrientationHint(picture.format.getInteger(MediaFormat.KEY_ROTATION));
            int outV = muxer.addTrack(picture.format);
            int outA = muxer.addTrack(sound.format);
            muxer.start();
            ByteBuffer vBuf = picture.room(), aBuf = sound.room();
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            // Interleave by timestamp: MediaMuxer rejects/stalls on
            // all-video-then-all-audio (non-chronological) sample order.
            while (picture.more() || sound.more()) {
                long vTime = picture.more() ? picture.time() : Long.MAX_VALUE;
                long aTime = sound.more() ? sound.time() - startUs : Long.MAX_VALUE;
                boolean video = vTime <= aTime;
                Track next = video ? picture : sound;
                ByteBuffer buf = video ? vBuf : aBuf;
                info.offset = 0;
                info.size = next.from.readSampleData(buf, 0);
                info.presentationTimeUs = video ? vTime : aTime;
                info.flags = next.from.getSampleFlags() & MediaExtractor.SAMPLE_FLAG_SYNC;
                muxer.writeSampleData(video ? outV : outA, buf, info);
                next.from.advance();
            }
            muxer.stop();
        } finally { muxer.release(); }
        // Looked at in the finished file: a video must not lose its sound without a word.
        if (soundBytes(out) != bytes) throw new Exception("the sound did not get into the new video");
    }
}
