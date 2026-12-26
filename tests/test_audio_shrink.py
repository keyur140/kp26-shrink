#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of how sounds are made smaller, by the app and by the Python engine.

The app's own functions are run under Node (see test_app.py). Until 1.3.1 this
file only looked for words in the app's files. All of them were there while no
sound ever got smaller in the app. The whole way of a sound through a real
browser is tried by tests/app_in_browser.mjs.

Run: python3 -m unittest discover -s tests -v   (from the repository root)"""
import base64
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import kp26shrink as ks
from test_app import in_app

FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")

# A sound as the browser hands it over, and a song that never repeats.
SOUND = r'''
class Sound{
  constructor({length,numberOfChannels,sampleRate}){Object.assign(this,{length,numberOfChannels,sampleRate,duration:length/sampleRate});
    this.d=Array.from({length:numberOfChannels},()=>new Float32Array(length))}
  getChannelData(c){return this.d[c]}
  copyToChannel(from,c){this.d[c].set(from)}
}
globalThis.AudioBuffer=Sound;
const make=(seconds,rate,channels,f)=>{const s=new Sound({length:Math.round(seconds*rate),numberOfChannels:channels,sampleRate:rate});
  for(let c=0;c<channels;c++)for(let i=0;i<s.length;i++)s.d[c][i]=f(i/rate,c);return s};
const song=t=>t<0?0:0.3*Math.sin(2*Math.PI*(200+90*t)*t)+0.1*Math.sin(2*Math.PI*1900*t)*Math.sin(3*t);
let seed=26;const noise=()=>{seed=(seed*1103515245+12345)%2147483648;return seed/1073741824-1};
'''


def ogg_pages(data, stream=1):
    """[(flags, position, number, [packets])] of an Ogg file, every rule checked."""
    pages, at = [], 0
    while at < len(data):
        head = data[at:at + 27]
        assert head[:5] == b"OggS\0", at
        flags, position, serial, number, crc, count = struct.unpack("<BqIIIB", head[5:27])
        lacing = data[at + 27:at + 27 + count]
        end = at + 27 + count + sum(lacing)
        page = data[at:at + 22] + b"\0\0\0\0" + data[at + 26:end]
        seen = 0
        for byte in page:                       # the check sum of RFC 3533, bit by bit
            seen ^= byte << 24
            for _ in range(8):
                seen = ((seen << 1) ^ 0x04C11DB7 if seen & 0x80000000 else seen << 1) & 0xFFFFFFFF
        assert seen == crc, ("check sum", number)
        assert stream in (None, serial)
        packets, part, pos = [], b"", at + 27 + count
        for size in lacing:
            part += data[pos:pos + size]
            pos += size
            if size < 255:
                packets.append(part)
                part = b""
        assert part == b"", "a packet goes on to the next page"
        pages.append((flags, position, number, packets))
        at = end
    return pages


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, capture_output=True).stdout


class TestTheComparison(unittest.TestCase):
    def test_a_copy_that_starts_later_is_lined_up_first(self):
        # An encoder needs a run-up, so each copy starts a little later. The app
        # compared the sounds as they lay and found a good copy bad, every time.
        late = [0, 1, 312, 1024, -1024, 4331, 7680]
        got = in_app(self, SOUND + r"""const original=make(6,48000,2,song);
          return input.map(late=>audioQuality(original,make(6,48000,2,t=>song(t-late/48000)+0.002*noise()),"smart"));""", late)
        for samples, q in zip(late, got):
            with self.subTest(late=samples):
                self.assertAlmostEqual(q["shift_ms"], samples / 48, delta=0.051)
                # The song has a power of 0.0475. The noise has 0.002 squared by 3, and
                # half of that in the mean of two channels: that is 48.5 dB.
                self.assertAlmostEqual(q["quality_db"], 48.5, delta=0.3)
                self.assertTrue(q["ok"])

    def test_an_even_tone_is_not_moved_by_a_whole_wave(self):
        # A tone fits again after each wave. A tone that begins tells its place.
        got = in_app(self, SOUND + r"""const tone=t=>0.3*Math.sin(2*Math.PI*440*t),begins=t=>t<0?0:tone(t);
          return[audioQuality(make(3,48000,1,tone),make(3,48000,1,t=>tone(t-19/48000)),"smart"),
            audioQuality(make(3,48000,1,tone),make(3,48000,1,t=>begins(t-2112/48000)),"smart")];""")
        self.assertEqual([q["shift_ms"] for q in got], [0.4, 44])
        self.assertTrue(all(q["quality_db"] > 60 for q in got), got)

    def test_another_sound_does_not_pass(self):
        got = in_app(self, SOUND + r"""const original=make(4,48000,1,song),q=(s,f)=>audioQuality(original,make(s,48000,1,f),"max");
          return{noise:q(4,()=>0.3*noise()),silence:q(4,()=>0),short:q(3,song),loud:q(4,t=>3*song(t)),
            other:q(4,t=>0.3*Math.sin(2*Math.PI*333*t)),rough:q(4,t=>song(t)+0.2*noise()),same:q(4,song)};""")
        for name in ("noise", "silence", "short", "loud", "other", "rough"):
            self.assertFalse(got[name]["ok"], (name, got[name]))
        self.assertTrue(got["same"]["ok"])
        self.assertEqual(got["same"]["quality_db"], 99)

    def test_the_limits_differ_between_the_modes(self):
        # The song has a power of 0.0475, the noise of 0.1 squared by 3: that is 11.5 dB.
        # Enough for Max and Advanced, not enough for Smart.
        got = in_app(self, SOUND + r"""const original=make(4,48000,1,song),copy=make(4,48000,1,t=>song(t)+0.1*noise());
          return["smart","max","advanced"].map(mode=>audioQuality(original,copy,mode));""")
        self.assertAlmostEqual(got[0]["quality_db"], 11.5, delta=0.3)
        self.assertEqual([(q["ok"], q["quality_floor_db"]) for q in got], [(False, 15), (True, 8), (True, 8)])


class TestTheSoundFile(unittest.TestCase):
    def test_what_each_mode_asks_for(self):
        got = in_app(self, r"""const f=(bytes,s)=>({size:bytes}),seconds=100;
          const ask=(mode,bytes,channels,set)=>{packMode=mode;own=ownSettings(set||null);return audioTarget({size:bytes},mode,seconds,channels)};
          return[ask("smart",4000000,2),ask("smart",4000000,1),ask("smart",1000000,6),ask("smart",100000,2),
            ask("max",4000000,2),ask("max",500000,1),ask("advanced",4000000,2,{abit:320,channels:"mono",rate:"16000",aud:"opus"})];""")
        self.assertEqual([(t["channels"], t["bitrate"], t["sampleRate"], t["format"]) for t in got], [
            (2, 96000, 48000, "auto"), (1, 64000, 48000, "auto"), (2, 57600, 48000, "auto"), (2, 32000, 48000, "auto"),
            (1, 40000, 48000, "auto"), (1, 24000, 48000, "auto"), (1, 320000, 16000, "opus")])

    def test_one_of_n_samples(self):
        got = in_app(self, SOUND + r"""const s=make(0.01,48000,2,(t,c)=>Math.round(t*48000)+c*1000),e=everyNth(s,6);
          return[e.sampleRate,e.length,[...e.getChannelData(0)].slice(0,4),[...e.getChannelData(1)].slice(-1)];""")
        self.assertEqual(got, [8000, 80, [0, 6, 12, 18], [1474]])

    def test_the_pages_of_an_ogg_file(self):
        sizes = [0, 1, 254, 255, 256, 509, 510, 511, 1000]
        got = in_app(self, r"""const p=input.map((n,i)=>new Uint8Array(n).fill(i+1));
          return Buffer.concat([oggPage(p,2,0,0),oggPage(p.slice(3),0,5000000000,1),oggPage([],4,5000000001,2)]).toString("base64");""", sizes)
        pages = ogg_pages(base64.b64decode(got))
        packets = [bytes([i + 1]) * n for i, n in enumerate(sizes)]
        self.assertEqual(pages, [(2, 0, 0, packets), (0, 5000000000, 1, packets[3:]), (4, 5000000001, 2, [])])

    @unittest.skipUnless(FFMPEG, "ffmpeg not available")
    def test_an_opus_file_is_written_as_its_packets_say(self):
        # ffmpeg encodes a sound. A stand-in for the browser's encoder hands those
        # packets to the app, the app writes its own file, and ffmpeg must read
        # the very same samples from both.
        with tempfile.TemporaryDirectory() as td:
            first, second = Path(td) / "first.opus", Path(td) / "second.ogg"
            ffmpeg("-f", "lavfi", "-i", "aevalsrc=0.3*sin(2*PI*(300+90*t)*t)|0.2*sin(2*PI*1900*t):s=48000:d=3.21",
                   "-c:a", "libopus", "-b:a", "96k", first)
            packets = [p for page in ogg_pages(first.read_bytes(), None) for p in page[3]]
            head, sound = packets[0], packets[2:]
            made = in_app(self, SOUND + r"""const u=s=>new Uint8Array(Buffer.from(s,"base64")),sound=input.sound.map(u);
              globalThis.AudioData=class{constructor(o){Object.assign(this,o)}close(){}};
              globalThis.AudioEncoder=class{
                static async isConfigSupported(c){return{supported:c.codec==="opus"&&c.bitrate===96000}}
                constructor(o){this.o=o;this.state="configured";this.encodeQueueSize=0}
                configure(){} close(){this.state="closed"} async flush(){while(sound.length)this.give()}
                give(){const p=sound.shift();if(p)this.o.output({byteLength:p.length,copyTo:t=>t.set(p)},
                  {decoderConfig:{description:u(input.head)}})}
                encode(){this.give()}};
              const b=await encodeOpusOgg(make(3.21,48000,2,()=>0),96000);
              return Buffer.from(await b.arrayBuffer()).toString("base64");""",
                          {"head": base64.b64encode(head).decode(),
                           "sound": [base64.b64encode(p).decode() for p in sound]})
            second.write_bytes(base64.b64decode(made))
            pages = ogg_pages(second.read_bytes())
            self.assertEqual([p for page in pages for p in page[3]][2:], sound)
            self.assertEqual([p[2] for p in pages], list(range(len(pages))))
            self.assertEqual([p[0] for p in pages], [2] + [0] * (len(pages) - 2) + [4])
            samples = [ffmpeg("-i", f, "-f", "f32le", "-") for f in (first, second)]
            self.assertEqual(len(samples[1]), round(3.21 * 48000) * 8)   # as long as the original
            self.assertEqual(samples[0], samples[1])

    @unittest.skipUnless(FFMPEG, "ffmpeg not available")
    def test_the_head_of_each_aac_piece(self):
        with tempfile.TemporaryDirectory() as td:
            for rate in (48000, 24000, 16000, 8000):
                for channels in (1, 2):
                    sound = Path(td) / f"{rate}-{channels}.aac"
                    ffmpeg("-f", "lavfi", "-i", f"sine=440:d=1:r={rate}", "-ac", channels, "-c:a", "aac", sound)
                    data, at, sizes, heads = sound.read_bytes(), 0, [], []
                    while at < len(data):
                        h = data[at:at + 7]
                        size = (h[3] & 3) << 11 | h[4] << 3 | h[5] >> 5
                        heads.append(h.hex())
                        sizes.append(size - 7)
                        at += size
                    got = in_app(self, "return input.sizes.map(n=>Buffer.from(adtsHeader(n,input.rate,input.channels)).toString('hex'));",
                                 {"sizes": sizes, "rate": rate, "channels": channels})
                    self.assertGreater(len(sizes), 5)
                    self.assertEqual(got, heads, (rate, channels))


class TestThePythonEngine(unittest.TestCase):
    @unittest.skipUnless(FFMPEG, "ffmpeg not available")
    def test_every_sound_format_gets_smaller(self):
        formats = [("mp3", "libmp3lame"), ("wav", "pcm_s16le"), ("flac", "flac"), ("ogg", "libvorbis"),
                   ("opus", "libopus"), ("m4a", "aac"), ("aac", "aac"), ("amr", "libopencore_amrnb"),
                   ("wma", "wmav2"), ("aiff", "pcm_s16le")]
        tried = 0
        with tempfile.TemporaryDirectory() as td:
            for ext, codec in formats:
                source = Path(td) / f"tone.{ext}"
                made = subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=3:sample_rate=44100",
                                       "-ac", "2", "-c:a", codec, str(source)], capture_output=True)
                if made.returncode:          # this ffmpeg cannot write the format
                    continue
                tried += 1
                with self.subTest(format=ext):
                    sizes = [len(c["data"]) for c in ks.audio_candidates(source, "small", Path(td)) if c.get("data")]
                    self.assertTrue(sizes)
                    self.assertLess(min(sizes), source.stat().st_size)
        self.assertGreaterEqual(tried, 8)

    @unittest.skipUnless(FFMPEG, "ffmpeg not available")
    def test_a_sound_of_few_bits_gets_fewer_still_and_the_name_says_how_many(self):
        """Opus and MP3 get at most 45 % (tiny: 32 %) of the bits the original has."""
        with tempfile.TemporaryDirectory() as td:
            for name, how, small, tiny in (
                    ("rich.wav", ["-ar", 44100, "-ac", 2], ["opus-48k", "mp3-64k"], ["opus-16k", "mp3-64k"]),
                    ("plain.wav", ["-ar", 8000, "-ac", 1], ["opus-48k", "mp3-57k"], ["opus-16k", "mp3-40k"]),
                    ("poor.mp3", ["-ar", 16000, "-ac", 1, "-b:a", "32k"], ["opus-14k", "mp3-16k"], ["opus-12k", "mp3-16k"])):
                source = Path(td) / name
                ffmpeg("-f", "lavfi", "-i", "sine=f=440:d=3", *how, source)
                for mode, wanted in (("small", small), ("tiny", tiny)):
                    with self.subTest(name, mode=mode):
                        _, *lossy = ks.audio_candidates(source, mode, Path(td))
                        self.assertEqual([c["strategy"] for c in lossy], wanted)


if __name__ == "__main__":
    unittest.main()
