"""Static regression checks for the mobile-first 2.0 navigation structure."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UIStructureTests(unittest.TestCase):
    def test_six_primary_tabs_and_separate_lab(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        tabs = re.findall(r'<button class="tab" data-t="([^"]+)', html)
        self.assertEqual(tabs, ["check", "pred", "lab", "stats", "hist", "tools"])
        self.assertIn('id="t-lab"', html)
        self.assertNotIn('id="predictionLab"', html)
        self.assertIn('id="labAssistant"', html)
        self.assertIn('id="assistantQuestion"', html)
        self.assertIn('id="labV3"', html)
        self.assertIn('src="v3_lab.js"', html)
        analytics = (ROOT / "analytics.js").read_text(encoding="utf-8")
        self.assertIn('/api/assistant/status', analytics)
        self.assertIn('/api/assistant', analytics)
        pred_start, lab_start = html.index('id="t-pred"'), html.index('id="t-lab"')
        self.assertLess(pred_start, lab_start)
        self.assertNotIn('id="t-lab"', html[pred_start:lab_start])

    def test_tools_are_grouped_and_density_preference_is_local(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for tool in ("cage", "cageh", "tally"):
            self.assertIn(f'id="tool-{tool}"', html)
        self.assertIn('store("uiDensity", density)', html)
        self.assertIn('store("uiDensity") || "compact"', html)
        self.assertIn('id="predOfficial"', html)
        # init() gắn sự kiện vào #t-cage / #t-cageh / #t-tally; thiếu id nào là JS dừng giữa chừng.
        for el in ("t-cage", "t-cageh", "t-tally", "t-tools"):
            self.assertIn(f'id="{el}"', html)
        tools_start = html.index('id="t-tools"')
        for el in ("tool-cage", "tool-cageh", "tool-tally"):
            self.assertGreater(html.index(f'id="{el}"'), tools_start)

    def test_mobile_data_tables_scroll_without_squeezing_columns_and_current_pwa_assets(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        analytics = (ROOT / "analytics.js").read_text(encoding="utf-8")
        self.assertIn(".table-scroll{width:100%;max-width:100%;overflow-x:auto", html)
        self.assertIn(".table-scroll--wide table{min-width:720px}", html)
        self.assertIn('aria-label="Bảng kết quả backtest"', html)
        self.assertIn('aria-label="Bảng kiểm định các phương pháp"', analytics)
        self.assertIn("table-scroll-hint", html)
        self.assertIn("table-scroll-hint", analytics)
        v3_lab = (ROOT / "v3_lab.js").read_text(encoding="utf-8")
        self.assertIn("analytics_v3.json", v3_lab)
        self.assertIn("evaluation_v3.json", v3_lab)
        self.assertIn("predictions_v3_preview.json", v3_lab)
        self.assertIn("labV3Prediction", html)
        self.assertIn("any_ticket_ge2_bh_q_value", v3_lab)
        self.assertIn("labV3Tracker", v3_lab)
        self.assertIn("LOCKED_KEY", v3_lab)
        self.assertIn("Khóa 5 bộ cho kỳ này", v3_lab)
        self.assertIn("evaluateTicket", v3_lab)
        self.assertIn("localStorage", v3_lab)
        self.assertNotIn("legacy_methods", v3_lab)
        self.assertNotIn("legacy_method_comparison", v3_lab)
        self.assertIn('id="labV3Tracker"', html)
        sw = (ROOT / "sw.js").read_text(encoding="utf-8")
        self.assertIn('const C = "vietlott-v13"', sw)
        self.assertIn('src="thantai.png?v=mascot-3d-1"', html)
        self.assertIn('"v3_lab.js"', sw)

        # Popup mobile uses the actual #notif .nbox override (multi-line CSS).
        # Check declarations rather than relying on one exact minified string.
        nbox_rules = re.findall(r"#notif\s+\.nbox\s*\{([^}]*)\}", html)
        self.assertTrue(nbox_rules, "Missing #notif .nbox CSS rules")
        # There are base and responsive overrides; inspect all rules, not only the first.
        declarations = [re.sub(r"\s+", "", rule).lower() for rule in nbox_rules]
        self.assertTrue(any("overflow-x:hidden!important" in rule for rule in declarations))
        self.assertTrue(any("touch-action:pan-y!important" in rule for rule in declarations))
        self.assertTrue(any("min-width:0!important" in rule for rule in declarations))


    def test_winning_red_envelopes_and_coin_rain_are_foreground_for_all_tiers(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<canvas id="winFx" aria-hidden="true"></canvas>', html)
        self.assertRegex(html, r"#winFx\{[^}]*z-index:100003!important")
        self.assertIn('const cv = $("#winFx");', html)
        self.assertIn('setTimeout(() => coinRain(lv), 250);', html)
        self.assertIn('setTimeout(() => coinRain(level), 250);', html)
        self.assertIn('coinRain(3);', html)
        self.assertIn('kind: i < envelopes ? "envelope" : "coin"', html)


if __name__ == "__main__":
    unittest.main()
