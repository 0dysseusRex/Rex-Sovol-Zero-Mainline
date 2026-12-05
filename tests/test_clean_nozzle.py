"""CLEAN_NOZZLE's tail, rendered from config/Macro.cfg.

Run: python -m unittest discover -s tests -v (requires Jinja2).
CHAMBER_CONFIG_DIR may point at an older config/, as in test_chamber_macros.
"""
import configparser
import os
from pathlib import Path
import re
import unittest

import jinja2


CONFIG_DIR = Path(os.environ.get(
    "CHAMBER_CONFIG_DIR", Path(__file__).resolve().parents[1] / "config"))


def render(macro, **printer):
    config = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
    config.read(CONFIG_DIR / "Macro.cfg", encoding="utf-8")
    out = jinja2.Environment("{%", "%}", "{", "}").from_string(
        config["gcode_macro " + macro]["gcode"]).render(printer=printer, params={}, rawparams="")
    return [line.strip() for line in out.splitlines() if line.strip()]


class CleanNozzleTest(unittest.TestCase):
    def setUp(self):
        self.lines = render("CLEAN_NOZZLE", toolhead={"homed_axes": "xyz"})

    def test_no_bed_touch_cooldown(self):
        self.assertFalse([l for l in self.lines if l.startswith("NOZZLE_BED_COOLDOWN")])

    def test_ends_at_130_lifted_and_parked(self):
        temps = [l for l in self.lines if re.match(r"M10[49] ", l)]
        self.assertEqual(temps[-2:], ["M104 S130", "M109 S130"])
        moves = [l for l in self.lines if re.match(r"G[01] ", l)]
        self.assertEqual(moves[-2:], ["G1 Z5 F3000", "G0 X100 Y100 F6000"])


if __name__ == "__main__":
    unittest.main()
