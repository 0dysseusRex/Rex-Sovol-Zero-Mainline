"""BED_LOADCELL_Z_OFFSET: this print's touch, plus nozzle growth to the first layer.

Run: python -m unittest discover -s tests -v (requires Jinja2).
CHAMBER_CONFIG_DIR may point at an older config/, as in test_chamber_macros.
As in Klipper, a macro renders in full before any of its commands run, so a
status value its own commands change still reads the old value while it renders.
"""
import ast
import configparser
import os
from pathlib import Path
import re
import unittest

import jinja2


CONFIG_DIR = Path(os.environ.get(
    "CHAMBER_CONFIG_DIR", Path(__file__).resolve().parents[1] / "config"))


class Printer:
    """probe_pressure.cfg's macros, with RUN_PROBE_PRESSURE returning scripted touches."""

    def __init__(self, touches, last=0.0, z_offset=None, target=150.0, saved=None):
        config = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
        config.read(CONFIG_DIR / "probe_pressure.cfg", encoding="utf-8")
        self.env = jinja2.Environment("{%", "%}", "{", "}")
        self.touches = list(touches)
        residual = float(config["probe_pressure"]["z_offset"]) if z_offset is None else z_offset
        self.status = {
            "toolhead": {"homed_axes": "xyz"},
            "probe_pressure": {"last_z_result": last},
            "configfile": {"settings": {"probe_pressure": {"z_offset": residual}}},
            "extruder": {"target": target},
            "save_variables": {"variables": dict(saved or {})},
        }
        self.macros = {}
        for section in config.sections():
            kind, _, name = section.partition(" ")
            if kind == "gcode_macro":
                self.macros[name.upper()] = config[section]["gcode"]
                self.status[section] = {
                    key[len("variable_"):]: ast.literal_eval(value)
                    for key, value in config[section].items() if key.startswith("variable_")}
        self.offsets, self.messages, self.errors, self.saves = [], [], [], 0

    def run(self, script):
        for line in script.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                self.command(line)

    def command(self, line):
        # Older Klipper parsers end a command at ; # or *, quotes or not.
        if any(c in line for c in ";#*"):
            raise AssertionError("Comment character in command: " + line)
        cmd, _, rest = line.partition(" ")
        cmd = cmd.upper()
        params = {key.upper(): value.strip('"')
                  for key, value in re.findall(r'(\w+)=("[^"]*"|\S+)', rest)}
        if cmd in self.macros:
            self.run(self.env.from_string(self.macros[cmd]).render(
                printer=self.status, params=params, rawparams=rest))
        elif cmd == "RUN_PROBE_PRESSURE":
            self.status["probe_pressure"]["last_z_result"] = self.touches.pop(0)
        elif cmd == "SET_GCODE_OFFSET":
            self.offsets.append(float(params["Z"]))
        elif cmd == "SAVE_VARIABLE":
            self.status["save_variables"]["variables"][params["VARIABLE"].lower()] = \
                ast.literal_eval(params["VALUE"])
            self.saves += 1
        elif cmd == "SET_GCODE_VARIABLE":
            self.status["gcode_macro " + params["MACRO"]][params["VARIABLE"].lower()] = \
                ast.literal_eval(params["VALUE"])
        elif cmd == "RESPOND":
            (self.errors if params.get("TYPE") == "error" else self.messages).append(params["MSG"])
        elif cmd in ("G90", "G0", "G28", "M117"):
            pass
        else:
            raise AssertionError("Unknown command: " + line)


class TouchOffsetTest(unittest.TestCase):
    def z(self, printer, call="BED_LOADCELL_Z_OFFSET TEMP=271"):
        printer.run(call)
        return printer.offsets[-1]

    def saved(self, printer):
        return printer.status["save_variables"]["variables"]

    def test_offset_uses_this_touch_not_the_previous_one(self):
        # last_z_result still holds an earlier touch, 0.5; this one reads 0.03.
        printer = Printer(touches=[0.03], last=0.5)
        self.assertAlmostEqual(self.z(printer, "BED_LOADCELL_Z_OFFSET"), 0.03, delta=1e-4)

    def test_a_new_install_gets_the_whole_growth_from_the_touch(self):
        printer = Printer(touches=[0.03])
        self.assertAlmostEqual(self.z(printer), 0.03 + 0.0011 * (271 - 150), delta=1e-4)
        self.assertEqual(self.saved(printer)["z_offset_tuned_at"], 150.0)

    def test_a_tuned_squish_is_adopted_once_without_double_counting(self):
        printer = Printer(touches=[0.03, 0.03], z_offset=0.24)
        # The first print after the update comes out as before...
        self.assertAlmostEqual(self.z(printer), 0.03 + 0.24, delta=1e-4)
        self.assertEqual(self.saved(printer)["z_offset_tuned_at"], 271.0)
        self.assertTrue(any("predates nozzle growth" in m for m in printer.messages))
        # ...and a later print at another temperature is corrected from it.
        self.assertAlmostEqual(self.z(printer, "BED_LOADCELL_Z_OFFSET TEMP=223"),
                               0.03 + 0.24 + 0.0011 * (223 - 271), delta=1e-4)
        self.assertEqual(printer.saves, 1)

    def test_a_saved_tuning_temperature_is_used_and_kept(self):
        printer = Printer(touches=[0.03], z_offset=0.24, saved={"z_offset_tuned_at": 223.0})
        self.assertAlmostEqual(self.z(printer), 0.03 + 0.24 + 0.0011 * (271 - 223), delta=1e-4)
        self.assertEqual(printer.saves, 0)

    def test_no_growth_and_nothing_saved_without_a_first_layer_or_a_touch_target(self):
        printer = Printer(touches=[0.03], z_offset=0.24)
        self.assertAlmostEqual(self.z(printer, "BED_LOADCELL_Z_OFFSET"), 0.27, delta=1e-4)
        cold = Printer(touches=[0.03], z_offset=0.24, target=0.0)
        self.assertAlmostEqual(self.z(cold), 0.27, delta=1e-4)
        self.assertEqual(printer.saves + cold.saves, 0)

    def test_saved_rate_wins_and_zero_turns_growth_off(self):
        off = Printer(touches=[0.03], saved={"nozzle_growth_mm_per_c": 0.0})
        self.assertAlmostEqual(self.z(off), 0.03, delta=1e-4)
        pt1000 = Printer(touches=[0.03], saved={"nozzle_growth_mm_per_c": 0.00115})
        self.assertAlmostEqual(self.z(pt1000), 0.03 + 0.00115 * 121, delta=1e-4)

    def test_a_slip_in_the_rate_is_refused_not_clamped(self):
        printer = Printer(touches=[0.03], saved={"nozzle_growth_mm_per_c": 0.011})
        self.assertAlmostEqual(self.z(printer), 0.03, delta=1e-4)
        self.assertTrue(any("refused" in message for message in printer.errors))

    def test_console_line_shows_each_part(self):
        printer = Printer(touches=[0.03])
        self.z(printer)
        self.assertIn("touch 0.0300 + z_offset 0.0 + growth 0.1331, first layer 271C, "
                      "z_offset tuned at 150C", printer.messages[-1])

    def test_print_start_passes_the_first_layer_temperature(self):
        config = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
        config.read(CONFIG_DIR / "Macro.cfg", encoding="utf-8")
        out = jinja2.Environment("{%", "%}", "{", "}").from_string(
            config["gcode_macro PRINT_START"]["gcode"]).render(
                params={"BED": "100", "HOTEND": "250"}, rawparams="BED=100 HOTEND=250",
                printer={"print_stats": {"state": "printing"}})
        self.assertIn("BED_LOADCELL_Z_OFFSET TEMP=250.0", [l.strip() for l in out.splitlines()])


if __name__ == "__main__":
    unittest.main()
