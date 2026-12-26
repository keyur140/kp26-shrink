package lab.kp26.shrink;
import android.media.*;
import java.io.*;
import java.nio.*;
import java.util.*;
// Lossy audio recode: decode any platform-supported audio track to PCM,
// downmix/resample for the chosen mode, encode AAC-LC into an .m4a.
// Timestamps are rebased to a common zero and kept strictly increasing.
public final class AudioTranscoder {
    public interface Progress { void onProgress(int pct); }
    public static final class Result {
        public long size; public int bitrate; public int sampleRate;
        public int channels; public long durationUs; public String codec = "aac";
    }
    public static Result transcode(File in, File out, String mode, Progress progress) throws Exception {
        boolean max = "max".equals(mode);
        MediaExtractor ex = new MediaExtractor();
        ex.setDataSource(in.getAbsolutePath());
        int track = -1; MediaFormat fmt = null;
        for (int i = 0; i < ex.getTrackCount(); i++) {
            MediaFormat f = ex.getTrackFormat(i);
            String m = f.getString(MediaFormat.KEY_MIME);
            if (m != null && m.startsWith("audio/")) { track = i; fmt = f; break; }
        }
        if (track < 0) throw new IOException("no audio track");
        ex.selectTrack(track);
        String mime = fmt.getString(MediaFormat.KEY_MIME);
        int inRate = fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE);
        int inCh = fmt.containsKey(MediaFormat.KEY_CHANNEL_COUNT) ? fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT) : 2;
        long durationUs = fmt.containsKey(MediaFormat.KEY_DURATION) ? fmt.getLong(MediaFormat.KEY_DURATION) : 0;
        long srcBps = fmt.containsKey(MediaFormat.KEY_BIT_RATE) ? fmt.getInteger(MediaFormat.KEY_BIT_RATE)
            : (durationUs > 0 ? in.length() * 8000000L / durationUs : 0);
        int outCh = max ? 1 : Math.min(Math.max(inCh, 1), 2);
        int outRate = Math.min(inRate, max ? 32000 : 44100);
        int cap = max ? 40000 : (outCh > 1 ? 96000 : 64000);
        int floor = max ? 24000 : 32000;
        int bitrate = cap;
        if (srcBps > 0) bitrate = (int) Math.max(floor, Math.min(cap, srcBps * (max ? 0.45 : 0.72)));
        MediaCodec decoder = MediaCodec.createDecoderByType(mime);
        decoder.configure(fmt, null, null, 0); decoder.start();
        MediaFormat encFmt = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_AAC, outRate, outCh);
        encFmt.setInteger(MediaFormat.KEY_BIT_RATE, bitrate);
        encFmt.setInteger(MediaFormat.KEY_AAC_PROFILE, MediaCodecInfo.CodecProfileLevel.AACObjectLC);
        encFmt.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 16384);
        MediaCodec encoder = MediaCodec.createEncoderByType(MediaFormat.MIMETYPE_AUDIO_AAC);
        encoder.configure(encFmt, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE); encoder.start();
        MediaMuxer muxer = new MediaMuxer(out.getAbsolutePath(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        int muxTrack = -1; boolean muxStarted = false;
        Resampler resampler = new Resampler(inRate, inCh, outRate, outCh);
        ByteArrayOutputStream pending = new ByteArrayOutputStream();
        long framesWritten = 0; long lastPts = -1; long firstPts = Long.MIN_VALUE;
        boolean inputDone = false, decoderDone = false, encoderDone = false;
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        try {
        while (!encoderDone) {
            if (!inputDone) {
                int idx = decoder.dequeueInputBuffer(10000);
                if (idx >= 0) {
                    ByteBuffer buf = decoder.getInputBuffer(idx);
                    int n = ex.readSampleData(buf, 0);
                    if (n < 0) { decoder.queueInputBuffer(idx, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); inputDone = true; }
                    else { decoder.queueInputBuffer(idx, 0, n, Math.max(0, ex.getSampleTime()), 0); ex.advance(); }
                }
            }
            if (!decoderDone) {
                int idx = decoder.dequeueOutputBuffer(info, 10000);
                if (idx >= 0) {
                    boolean eos = (info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                    if (info.size > 0) {
                        ByteBuffer buf = decoder.getOutputBuffer(idx);
                        buf.position(info.offset); buf.limit(info.offset + info.size);
                        byte[] pcm = resampler.convert(buf, eos);
                        pending.write(pcm, 0, pcm.length);
                    } else if (eos) { byte[] pcm = resampler.flush(); pending.write(pcm, 0, pcm.length); }
                    decoder.releaseOutputBuffer(idx, false);
                    if (eos) decoderDone = true;
                } else if (idx == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat f = decoder.getOutputFormat();
                    if (f.containsKey(MediaFormat.KEY_SAMPLE_RATE)) resampler.setInput(f.getInteger(MediaFormat.KEY_SAMPLE_RATE),
                        f.containsKey(MediaFormat.KEY_CHANNEL_COUNT) ? f.getInteger(MediaFormat.KEY_CHANNEL_COUNT) : inCh);
                }
            }
            // Feed encoder from pending PCM.
            int eidx = encoder.dequeueInputBuffer(10000);
            if (eidx >= 0) {
                ByteBuffer buf = encoder.getInputBuffer(eidx);
                int room = buf.capacity();
                int frameBytes = outCh * 2;
                int want = Math.min(pending.size(), room - (room % frameBytes));
                if (want > 0) {
                    byte[] all = pending.toByteArray();
                    buf.clear(); buf.put(all, 0, want);
                    pending.reset(); pending.write(all, want, all.length - want);
                    long pts = framesWritten * 1000000L / outRate;
                    framesWritten += want / frameBytes;
                    encoder.queueInputBuffer(eidx, 0, want, pts, 0);
                } else if (decoderDone) {
                    encoder.queueInputBuffer(eidx, 0, 0, framesWritten * 1000000L / outRate, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                } else {
                    encoder.queueInputBuffer(eidx, 0, 0, framesWritten * 1000000L / outRate, 0);
                }
            }
            int oidx = encoder.dequeueOutputBuffer(info, 10000);
            if (oidx == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                if (muxStarted) throw new IOException("encoder format changed twice");
                muxTrack = muxer.addTrack(encoder.getOutputFormat());
                muxer.start(); muxStarted = true;
            } else if (oidx >= 0) {
                boolean eos = (info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                if (info.size > 0 && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                    if (!muxStarted) throw new IOException("encoder output before format");
                    if (firstPts == Long.MIN_VALUE) firstPts = info.presentationTimeUs;
                    long pts = Math.max(0L, info.presentationTimeUs - firstPts);
                    if (pts <= lastPts) pts = lastPts + 1;
                    lastPts = pts; info.presentationTimeUs = pts;
                    ByteBuffer buf = encoder.getOutputBuffer(oidx);
                    buf.position(info.offset); buf.limit(info.offset + info.size);
                    muxer.writeSampleData(muxTrack, buf, info);
                    if (progress != null && durationUs > 0)
                        progress.onProgress((int) Math.min(99, pts * 100 / durationUs));
                }
                encoder.releaseOutputBuffer(oidx, false);
                if (eos) encoderDone = true;
            }
        }
        } finally {
            try { decoder.stop(); } catch (Exception ignored) {} decoder.release();
            try { encoder.stop(); } catch (Exception ignored) {} encoder.release();
            if (muxStarted) { try { muxer.stop(); } catch (Exception ignored) {} }
            muxer.release(); ex.release();
        }
        if (!out.exists() || out.length() == 0) throw new IOException("audio recode produced nothing");
        Result r = new Result();
        r.size = out.length(); r.bitrate = bitrate; r.sampleRate = outRate;
        r.channels = outCh; r.durationUs = durationUs;
        if (progress != null) progress.onProgress(100);
        return r;
    }
    // Streaming PCM16 downmix + linear resample with phase carry, so
    // chunk boundaries do not click or drift.
    static final class Resampler {
        private int inRate; private int inCh;
        private final int outRate; private final int outCh;
        private float[] queue = new float[8192]; private int qFrames = 0;
        private long baseFrame = 0; private long nextOut = 0; private long totalIn = 0;
        Resampler(int inRate, int inCh, int outRate, int outCh) {
            this.inRate = inRate; this.inCh = Math.max(1, inCh);
            this.outRate = outRate; this.outCh = outCh;
        }
        void setInput(int rate, int ch) { if (totalIn == 0) { inRate = rate; inCh = Math.max(1, ch); } }
        byte[] convert(ByteBuffer buf, boolean eos) {
            int frames = buf.remaining() / (2 * inCh);
            ensure(qFrames + frames);
            for (int i = 0; i < frames; i++) {
                float l = 0, r = 0;
                for (int c = 0; c < inCh; c++) {
                    float s = buf.getShort() / 32768f;
                    if (c == 0) l = s; else if (c == 1) r = s; else { l += s; r += s; }
                }
                if (inCh == 1) r = l;
                int o = (qFrames + i) * 2;
                queue[o] = l; queue[o + 1] = r;
            }
            qFrames += frames; totalIn += frames;
            return drain(eos);
        }
        byte[] flush() { return drain(true); }
        private void ensure(int frames) {
            if (frames * 2 <= queue.length) return;
            float[] n = new float[Math.max(queue.length * 2, frames * 2)];
            System.arraycopy(queue, 0, n, 0, qFrames * 2); queue = n;
        }
        private byte[] drain(boolean eos) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            while (true) {
                double srcPos = (double) nextOut * inRate / outRate;
                long i0 = (long) Math.floor(srcPos);
                if (!eos && i0 + 1 >= totalIn) break;
                if (eos && i0 >= totalIn) break;
                double frac = srcPos - i0;
                int a = (int) (i0 - baseFrame);
                int b = Math.min(a + 1, qFrames - 1);
                if (a < 0) a = 0; if (b < 0) break;
                for (int c = 0; c < outCh; c++) {
                    float s;
                    if (outCh == 1) {
                        float la = (queue[a * 2] + queue[a * 2 + 1]) * 0.5f;
                        float lb = (queue[b * 2] + queue[b * 2 + 1]) * 0.5f;
                        s = (float) (la + (lb - la) * frac);
                    } else {
                        float va = queue[a * 2 + c], vb = queue[b * 2 + c];
                        s = (float) (va + (vb - va) * frac);
                    }
                    int v = Math.round(Math.max(-1f, Math.min(1f, s)) * 32767f);
                    out.write(v & 0xff); out.write((v >> 8) & 0xff);
                }
                nextOut++;
            }
            long dropTo = Math.min(totalIn, (long) Math.floor((double) nextOut * inRate / outRate));
            int drop = (int) Math.min(qFrames, Math.max(0, dropTo - baseFrame));
            if (drop > 0) {
                System.arraycopy(queue, drop * 2, queue, 0, (qFrames - drop) * 2);
                qFrames -= drop; baseFrame += drop;
            }
            return out.toByteArray();
        }
    }
}
