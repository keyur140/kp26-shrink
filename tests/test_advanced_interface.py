#!/usr/bin/env python3
# KP26 Shrink: verifiable adaptive storage & reconstruction engine of KP26 Research Lab
# Author: KEYUR SHAILESHKUMAR PATEL
# ORCID: https://orcid.org/0009-0008-5261-043X
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of what stands behind the Advanced page of the app.

The app's own functions are run under Node (see test_app.py) and their results
are looked at. Until 1.3.1 this file only looked for words in app/app.js. All
of them were there while the button did nothing and 18 of the 25 settings
changed nothing. That every setting does what it says is tried in a real
browser by tests/app_in_browser.mjs.

Run: python3 -m unittest discover -s tests -v   (from the repository root)"""
import itertools
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_app import in_app


class TestOwnSettings(unittest.TestCase):
    def test_the_start_values_are_values_one_can_pick(self):
        got = in_app(self, "return[ownSettings(null),OWN_START,OWN_NUMBERS,OWN_CHOICES];")
        settings, start, numbers, choices = got
        self.assertEqual(settings, start)
        self.assertEqual(set(start), {n[0] for n in numbers} | {c[0] for c in choices} | {"ownDate"})
        for key, _, _, low, high, step, _, picks in numbers:
            for value in [start[key]] + [p[0] for p in picks]:
                self.assertTrue(low <= value <= high, (key, value))
            self.assertGreaterEqual(step, 1, key)
        for key, _, _, values in choices:
            self.assertIn(start[key], [v[0] for v in values], key)

    def test_whatever_was_stored_comes_back_within_its_limits(self):
        got = in_app(self, "return input.map(ownSettings);", [
            {"width": 1e9, "height": -5, "quality": "44.6", "fps": "many", "vbit": None, "abit": "",
             "target": 7, "denoise": [], "sharpen": {}},
            {"img": "avif", "vid": "mp4", "limit": True, "fit": "cover", "alpha": "constructor",
             "ownDate": "2001-02-03T04:05:59", "extra": "x", "aud": ["aac"]},
            {"ownDate": "<img src=x>"},
            [1, 2], "text", 5, None,
        ])
        start = got[-1]
        first = {k: v for k, v in got[0].items() if v != start[k]}
        self.assertEqual(first, {"width": 7680, "height": 16, "quality": 45, "target": 7})
        second = {k: v for k, v in got[1].items() if v != start[k]}
        self.assertEqual(second, {"vid": "mp4", "fit": "cover", "ownDate": "2001-02-03T04:05"})
        for other in got[2:]:
            self.assertEqual(other, start)

    def test_only_what_counts_for_the_file_is_written_down(self):
        got = in_app(self, r"""const a=ownSettings({limit:"on",target:3}),b=ownSettings(null);
          return{on:["image","video","audio","file"].map(k=>Object.keys(settingsFor(k,a)).sort()),
                 off:"target" in settingsFor("image",b),value:settingsFor("file",a)};""")
        size = ["fit", "height", "upscale", "width"]
        every = ["date", "limit", "target"]
        self.assertEqual(got["on"], [
            sorted(every + size + ["alpha", "denoise", "img", "quality", "sharpen"]),
            sorted(every + size + ["abit", "fps", "vbit", "vid"]),
            sorted(every + ["abit", "aud", "channels", "rate"]),
            every])
        self.assertFalse(got["off"])
        self.assertEqual(got["value"], {"date": "keep", "limit": "on", "target": 3})

    def test_the_date_that_is_written(self):
        got = in_app(self, r"""return input.map(([at,s])=>dateOfFile({lastModified:at},ownSettings(s)));""", [
            [981173100000, {}],
            [981173100000, {"date": "none"}],
            [5, {"date": "own", "ownDate": "2010-06-07T08:09"}],
            [5, {"date": "own"}],
            [None, {}], [0, {}], [-3, {}], [1e17, {}],
        ])
        self.assertEqual(got[0], "2001-02-03T04:05:00.000Z")
        self.assertIsNone(got[1])
        self.assertRegex(got[2], r"^2010-06-0[678]T\d\d:\d\d:00\.000Z$")   # the time zone of this computer
        self.assertEqual(got[3:], [None] * 5)

    def test_a_size_limit_is_kept_by_the_bitrates(self):
        got = in_app(self, r"""packMode="advanced";const out=[];
          for(const[target,seconds,vbit,abit]of input){
            own=ownSettings({limit:"on",target,vbit,abit});
            const v=videoRates(own,1e9,seconds,1),s=audioTarget({size:1e9},"advanced",seconds,2);
            out.push({limit:limitBytes(own),video:(v.picture+v.sound)*seconds/8,v,sound:s.bitrate*seconds/8,s})}
          own=ownSettings(null);out.push(limitBytes(own)===Infinity&&videoRates(own,1e9,60,1));
          return out;""", [[1, 10, 50000, 512], [10, 600, 2500, 96], [500, 5, 2500, 96]])
        for case in got[:3]:
            self.assertLess(case["limit"], 500e6 if case is got[2] else 10e6)
            self.assertLess(case["video"], case["limit"])
            self.assertLess(case["sound"], case["limit"])
        self.assertEqual(got[2]["v"], {"picture": 2500000, "sound": 96000})   # far under the limit: as set
        self.assertEqual(got[2]["s"]["bitrate"], 96000)
        self.assertEqual(got[3], {"picture": 2500000, "sound": 96000})


class TestThePicture(unittest.TestCase):
    def test_the_new_size(self):
        dice = random.Random(26)
        cases = [(3000, 2000, 1920, 1920), (2000, 3000, 640, 640), (100, 50, 640, 640), (1, 1, 16, 16),
                 (7000, 10, 16, 16), (640, 640, 640, 640)]
        cases += [tuple(dice.randint(1, 5000) for _ in range(2)) + tuple(dice.randint(16, 4000) for _ in range(2))
                  for _ in range(300)]
        got = in_app(self, r"""return input.map(([w,h,width,height])=>{const out={};
          for(const fit of["contain","cover","stretch"])for(const upscale of["never","allow"])
            out[fit+" "+upscale]=fitBox(w,h,ownSettings({width,height,fit,upscale}));return out});""", cases)
        for (w, h, bw, bh), seen in zip(cases, got):
            for way, box in seen.items():
                fit, grow = way.split()
                new, part = (box["width"], box["height"]), box["part"]
                with self.subTest(picture=(w, h), box=(bw, bh), way=way):
                    self.assertTrue(1 <= new[0] <= bw and 1 <= new[1] <= bh, new)
                    if grow == "never":
                        self.assertTrue(new[0] <= w and new[1] <= h, new)
                    # The part lies in the middle of the picture and inside it.
                    self.assertAlmostEqual(part["x"] * 2 + part["w"], w, places=6)
                    self.assertAlmostEqual(part["y"] * 2 + part["h"], h, places=6)
                    self.assertTrue(part["x"] >= 0 and part["y"] >= 0, part)
                    if fit != "cover":
                        self.assertEqual((part["w"], part["h"]), (w, h))
                    if fit == "contain" and min(new) > 1:   # the same shape, to one pixel
                        self.assertLess(abs(new[0] * h / w - new[1]), 1 + h / w)
                        if grow == "allow":
                            self.assertTrue(new[0] == bw or new[1] == bh, new)
                    if fit == "stretch":
                        self.assertEqual(new, (bw, bh) if grow == "allow" else (min(bw, w), min(bh, h)))
                    if fit == "cover" and grow == "allow":
                        self.assertEqual(new, (bw, bh))
                    if fit == "cover":                      # what is kept has the shape that was asked for
                        self.assertAlmostEqual(part["w"] / part["h"], bw / bh, places=6)

    def test_the_middle_of_nine_numbers(self):
        # A row of comparisons that sorts every list of zeros and ones right
        # sorts every list of numbers right, so these 512 lists prove it.
        lists = [list(p) for p in itertools.product((0, 1), repeat=9)]
        got = in_app(self, "return input.map(v=>middleOf9(v));", lists)
        self.assertEqual(got, [sorted(v)[4] for v in lists])

    def test_removing_noise_and_sharpening(self):
        got = in_app(self, r"""const w=9,h=7,make=f=>{const p=new Uint8ClampedArray(w*h*4);
            for(let y=0;y<h;y++)for(let x=0;x<w;x++){const v=f(x,y),i=(y*w+x)*4;p[i]=v;p[i+1]=v;p[i+2]=v;p[i+3]=77}return p};
          const at=(p,x,y)=>p[(y*w+x)*4+1],dot=(x,y)=>x===4&&y===3?200:100,edge=x=>x<4?80:160,out={};
          let p=make(dot);retouch(p,w,h,1,0);out.gone=at(p,4,3);out.around=at(p,3,3);
          p=make(dot);retouch(p,w,h,0.5,0);out.half=at(p,4,3);
          p=make(()=>90);retouch(p,w,h,1,1);out.even=[...new Set(p)].sort((a,b)=>a-b);
          p=make(edge);retouch(p,w,h,0,0.5);out.edge=[2,3,4,5].map(x=>at(p,x,3));out.border=[at(p,3,0),at(p,4,6)];
          p=make(edge);retouch(p,w,h,0,0);out.same=make(edge).every((v,i)=>v===p[i]);
          out.clear=[...new Set(p.filter((_,i)=>i%4===3))];return out;""")
        self.assertEqual((got["gone"], got["around"], got["half"]), (100, 100, 150))
        self.assertEqual(got["even"], [77, 90])
        self.assertEqual(got["edge"][0], 80)
        self.assertLess(got["edge"][1], 80)        # the dark side of the edge gets darker,
        self.assertGreater(got["edge"][2], 160)    # the bright side brighter
        self.assertEqual(got["edge"][3], 160)
        self.assertEqual(got["border"], [80, 160])
        self.assertTrue(got["same"])
        self.assertEqual(got["clear"], [77])


if __name__ == "__main__":
    unittest.main()
