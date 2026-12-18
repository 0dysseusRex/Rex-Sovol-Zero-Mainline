"""PRINT_START's mesh step, rendered from config/Macro.cfg.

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


def print_start(rawparams):
    """PRINT_START reads its params and the print state, so rendering it shows what it sends."""
    config = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
    config.read(CONFIG_DIR / "Macro.cfg", encoding="utf-8")
    printer = {"print_stats": {"state": "printing"}}
    params = {key.upper(): value for key, value in re.findall(r"(\w+)=(\S+)", rawparams)}
    out = jinja2.Environment("{%", "%}", "{", "}").from_string(
        config["gcode_macro PRINT_START"]["gcode"]).render(
        params=params, rawparams=rawparams, printer=printer)
    return [line.strip() for line in out.splitlines() if line.strip()]


class PrintStartMeshTest(unittest.TestCase):
    def test_mesh_runs_with_the_bed_and_nozzle_held(self):
        lines = print_start("BED=100 HOTEND=250")
        before = lines[:lines.index("BED_MESH_CALIBRATE")]
        self.assertEqual([l for l in before if l.startswith("M140")][-1], "M140 S100.0")
        self.assertEqual([l for l in before if l.startswith("M104")][-1], "M104 S150")

    def test_mesh_leaves_the_camera_running(self):
        lines = print_start("BED=100 HOTEND=250")
        self.assertEqual([l for l in lines if l in ("STOP_CAMERA", "START_CAMERA")], [])


if __name__ == "__main__":
    unittest.main()
