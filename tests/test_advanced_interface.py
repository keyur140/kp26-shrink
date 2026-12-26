import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = (ROOT / "app" / "app.js").read_text(encoding="utf-8")


class AdvancedInterface(unittest.TestCase):
    def test_version(self):
        self.assertIn('APP_VERSION="1.3.2"', APP)

    def test_advanced_only_when_selected(self):
        self.assertIn('"modeAdvanced"', APP)
        self.assertIn("panel.hidden=true", APP)
        self.assertIn("aria-expanded", APP)

    def test_all_facilities_with_limits(self):
        for marker in (
            '"target","Target size",1,500',
            '"quality","Quality",1,100',
            '"width","Resolution max width",16,7680',
            '"height","Resolution max height",16,4320',
            '"vbit","Video bitrate",100,50000',
            '"abit","Audio bitrate",8,512',
            '"fps","Frame rate cap",1,120',
            "Limits ",
        ):
            self.assertIn(marker, APP)

    def test_timestamp_and_audio(self):
        for marker in (
            '"timestamp","Timestamp"',
            "Preserve original timestamp",
            "Custom timestamp",
            '"channels","Audio channels"',
            '"sampleRate","Audio sample rate"',
            "KP26_ADVANCED.abit*1000",
        ):
            self.assertIn(marker, APP)

    def test_encoder_hooks(self):
        self.assertIn("KP26_ADVANCED.quality/100", APP)
        self.assertIn("KP26_ADVANCED.vbit*1000", APP)
        self.assertIn("KP26_ADVANCED.width", APP)

    def test_preset_crud(self):
        for marker in ("advCreate", "advLoad", "advUpdate", "advDup", "advDel"):
            self.assertIn(marker, APP)

    def test_no_inner_html_in_advanced(self):
        advanced = APP[APP.find("Advanced interface") :]
        self.assertNotIn("innerHTML", advanced)


if __name__ == "__main__":
    unittest.main()
