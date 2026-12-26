// KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
// Author: KEYUR SHAILESHKUMAR PATEL
// ORCID: https://orcid.org/0009-0008-5261-043X
// Affiliations: (1) MSc Artificial Intelligence student, Department of Computer Science, Brunel University London, UK; (2) Independent researcher
// Conducted independently; not an official Brunel University London project.
// SPDX-License-Identifier: AGPL-3.0-only
package lab.kp26.shrink;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;

/**
 * The note in an MP4 file that says when a track starts (ISO/IEC 14496-12, "edit list"). It can say that a track starts
 * later than the others, or that its first part is not to be shown. Android 11 and newer read it. Android 10 and older
 * give the times without it, so there the app has to read it by itself.
 */
final class EditList {
    /** The time of the first packet in microseconds: as it is stored, and with the note applied. */
    private long stored, meant;
    private boolean found;

    private long movieScale, trackScale, empty, skipped, offset;
    private String handler;
    private boolean plain;

    private EditList() {}

    /**
     * What has to be added to the times that Android gives for the first track of a kind ("vide" or "soun").
     * It is 0 when Android has read the note, when there is none, and when it is of a kind that this class does not know.
     */
    static long missing(File file, String kind, long firstUs) {
        EditList track = new EditList();
        try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
            track.read(in, 0, in.length(), kind);
        } catch (IOException | RuntimeException e) { return 0; }
        // Android has not read the note when it gives the time as it is stored.
        return track.found && Math.abs(firstUs - track.stored) < 2000 ? track.meant - track.stored : 0;
    }

    private void read(RandomAccessFile in, long at, long end, String kind) throws IOException {
        while (!found && at + 8 <= end) {
            in.seek(at);
            long size = in.readInt() & 0xffffffffL, body = at + 8;
            byte[] name = new byte[4];
            in.readFully(name);
            if (size == 1) { size = in.readLong(); body += 8; }
            if (size == 0) size = end - at;
            long next = at + size;
            if (next < body || next > end) return;   // no MP4 file, or a damaged one
            switch (new String(name, "ISO-8859-1")) {
                case "trak":
                    trackScale = empty = skipped = offset = 0; handler = ""; plain = false;
                    read(in, body, next, kind);
                    if (!handler.equals(kind)) break;
                    found = true;                    // only the first track of a kind is asked for
                    if (!plain || movieScale <= 0 || trackScale <= 0) { stored = meant = 0; break; }
                    stored = offset * 1000000 / trackScale;
                    meant = empty * 1000000 / movieScale + (offset - skipped) * 1000000 / trackScale;
                    break;
                case "moov": case "mdia": case "minf": case "stbl": case "edts":
                    read(in, body, next, kind);
                    break;
                case "mvhd": movieScale = scale(in); break;
                case "mdhd": trackScale = scale(in); break;
                case "hdlr":
                    in.skipBytes(8);
                    in.readFully(name);
                    if (handler.isEmpty()) handler = new String(name, "ISO-8859-1");
                    break;
                case "ctts":                         // how much later than stored the first picture is shown
                    in.skipBytes(4);
                    if (in.readInt() > 0) { in.skipBytes(4); offset = in.readInt(); }
                    break;
                case "elst": edits(in); break;
                default:
            }
            at = next;
        }
    }

    /** Units a second, from a movie or a track header. */
    private static long scale(RandomAccessFile in) throws IOException {
        int version = in.readInt() >>> 24;
        in.skipBytes(version == 1 ? 16 : 8);
        return in.readInt() & 0xffffffffL;
    }

    /** One entry, or an empty one before it: the same two forms that Android 11 and newer read. */
    private void edits(RandomAccessFile in) throws IOException {
        int version = in.readInt() >>> 24, count = in.readInt();
        if (count < 1 || count > 2) return;
        for (int i = 0; i < count; i++) {
            long length = version == 1 ? in.readLong() : in.readInt() & 0xffffffffL;
            long from = version == 1 ? in.readLong() : in.readInt();
            in.skipBytes(4);
            if (from == -1 && i == 0 && count == 2) empty = length;
            else if (from >= 0 && i == count - 1) { skipped = from; plain = true; }
            else return;
        }
    }
}
