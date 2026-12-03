"""Unit tests for klipper/extras/chamber_preheat.py, run against fakes.

Run: python -m unittest discover -s tests -v
The nozzle is a function of seconds since the wait started; the fake reactor
jumps straight to each wake time.
"""
import configparser
import importlib.util
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "chamber_preheat", ROOT / "klipper" / "extras" / "chamber_preheat.py")
MODULE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MODULE)

_MISSING = object()


class FakeReactor:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def pause(self, waketime):
        self.now = waketime
        return waketime


class FakeHeater:
    def __init__(self, curve, target=0.0):
        self.curve, self.target = curve, target

    def get_temp(self, eventtime):
        return self.curve(eventtime), self.target


class FakeHeaters:
    def __init__(self, nozzle):
        self.nozzle = nozzle

    def lookup_heater(self, name):
        assert name == "extruder", name
        return self.nozzle


class FakeFan:
    def __init__(self, reactor, speed=0.0):
        self.reactor, self.speed, self.commands = reactor, speed, []

    def set_speed(self, value, print_time=None):
        self.speed = value
        self.commands.append((self.reactor.now, value))

    def get_status(self, eventtime):
        return {"speed": self.speed, "rpm": None}


class FakeFanGeneric:
    def __init__(self, fan):
        self.fan = fan


class FakeSensor:
    def get_status(self, eventtime):
        return {"temperature": 44.0}


class FakeGcode:
    def register_command(self, name, callback, desc=None):
        self.command = callback


class FakePrinter:
    def __init__(self, reactor, heaters, fan):
        self.reactor, self.heaters, self.gcode = reactor, heaters, FakeGcode()
        self.objects = {"gcode": self.gcode,
                        "fan_generic part_cooling_fan": FakeFanGeneric(fan),
                        "temperature_sensor chamber_temp": FakeSensor()}

    def get_reactor(self):
        return self.reactor

    def lookup_object(self, name, default=_MISSING):
        if name in self.objects:
            return self.objects[name]
        if default is not _MISSING:
            return default
        raise KeyError(name)

    def load_object(self, config, name):
        assert name == "heaters", name
        return self.heaters

    def is_shutdown(self):
        return False


class FakeConfig:
    def __init__(self, printer, values=None):
        self.printer, self.values, self.asked = printer, values or {}, {}

    def get_printer(self):
        return self.printer

    def get(self, name, default=None):
        self.asked[name] = default
        return self.values.get(name, default)

    def getfloat(self, name, default, minval=None, maxval=None, above=None):
        self.asked[name] = default
        value = float(self.values.get(name, default))
        if ((minval is not None and value < minval)
                or (maxval is not None and value > maxval)
                or (above is not None and value <= above)):
            raise ValueError(name)
        return value


class FakeGcmd:
    def __init__(self, **params):
        self.params, self.responses = params, []

    def get_float(self, name, default=None, minval=None, maxval=None, above=None):
        return float(self.params.get(name, default))

    def respond_info(self, message):
        self.responses.append(message)

    def error(self, message):
        return RuntimeError(message)


def controller(nozzle_curve, values=None, nozzle_target=0.0, fan_speed=0.0):
    # History seeding is off unless a test asks for it.
    config_values = {"history_seconds": 0.0}
    config_values.update(values or {})
    reactor = FakeReactor()
    fan = FakeFan(reactor, fan_speed)
    printer = FakePrinter(reactor, FakeHeaters(FakeHeater(nozzle_curve, nozzle_target)), fan)
    config = FakeConfig(printer, config_values)
    return MODULE.ChamberPreheat(config), reactor, fan, config


def decay(start, final, tau):
    return lambda seconds: final + (start - final) * math.exp(-seconds / tau)


def store(temperatures):
    return lambda reactor, url, timeout: {"extruder": {
        "temperatures": temperatures, "targets": [0.0] * len(temperatures)}}


class HelperTest(unittest.TestCase):
    def test_least_squares_recovers_a_trend_buried_in_sensor_noise(self):
        # Measured nozzle noise is 0.10-0.18 C; the real trend is ~0.3 C/min.
        noise = [0.12, -0.09, 0.15, -0.14, 0.02, 0.11, -0.16, 0.07,
                 -0.05, 0.13, -0.11, 0.04, 0.09, -0.13, 0.06]
        samples = [(i * 5.0, 30.0 + 0.3 * (i * 5.0) / 60.0 + noise[i])
                   for i in range(len(noise))]
        slope, stderr = MODULE.least_squares_slope(samples)
        self.assertAlmostEqual(slope, 0.3, delta=0.25)
        self.assertLess(stderr, 0.35)

    def test_least_squares_needs_three_points_and_real_spread(self):
        self.assertEqual(MODULE.least_squares_slope([(0.0, 1.0)]), (None, None))
        self.assertEqual(MODULE.least_squares_slope(
            [(0.0, 1.0), (0.0, 2.0), (0.0, 3.0)]), (None, None))

    def test_slope_window_withholds_a_value_until_mostly_full(self):
        window = MODULE.SlopeWindow(120.0)
        for i in range(10):                       # 45 s of samples
            window.push(i * 5.0, 30.0 + i * 0.02)
        self.assertEqual(window.value(), (None, None))
        for i in range(10, 25):                   # past 96 s
            window.push(i * 5.0, 30.0 + i * 0.02)
        slope, unused_stderr = window.value()
        self.assertAlmostEqual(slope, 0.24, delta=0.01)
        self.assertLessEqual(window.span_seconds(), 120.0)

    def test_asymptote_refuses_a_rising_nozzle(self):
        # Cold starts: noise supplies spurious curvature, and an ungated fit
        # overshot the true settling point by +62 to +125 C.
        rise = [(i * 5.0, 25.0 + 0.3 * (i * 5.0) / 60.0
                 + (0.05, -0.04, 0.03, -0.06, 0.02)[i % 5]) for i in range(40)]
        self.assertEqual(MODULE.cooling_asymptote(rise, 0.10, 30.0, 1800.0, 60.0),
                         (None, "not clearly cooling"))

    def test_asymptote_recovers_the_destination_of_a_real_decay(self):
        samples = [(i * 5.0, decay(60.0, 40.0, 200.0)(i * 5.0)) for i in range(40)]
        estimate, reason = MODULE.cooling_asymptote(samples, 0.10, 30.0, 1800.0, 60.0)
        self.assertEqual(reason, "ok")
        self.assertAlmostEqual(estimate, 40.0, delta=1.0)

    def test_asymptote_refuses_near_linear_cooling(self):
        linear = [(i * 5.0, 60.0 - 0.02 * (i * 5.0)) for i in range(40)]
        estimate, unused_reason = MODULE.cooling_asymptote(linear, 0.10, 30.0, 600.0, 60.0)
        self.assertIsNone(estimate)

    def test_history_stops_at_the_last_commanded_nozzle_target(self):
        # 60 s heating, then 120 s cooling after M104 S0: only the tail counts.
        temps = [200.0] * 60 + [180.0 - i for i in range(120)]
        targets = [210.0] * 60 + [0.0] * 120
        got = MODULE.usable_history(temps, targets, 1.0, 1000.0, 300.0)
        self.assertEqual((len(got), got[0][1], got[-1][1]), (120, 180.0, 61.0))
        self.assertAlmostEqual(got[-1][0], 1000.0)

    def test_history_is_capped_and_refused_when_short_or_absent(self):
        temps = [25.0 + i * 0.001 for i in range(1200)]
        self.assertEqual(len(MODULE.usable_history(temps, [0.0] * 1200, 1.0, 500.0, 180.0)), 180)
        self.assertEqual(MODULE.usable_history([], [], 1.0, 0.0, 300.0), [])
        self.assertEqual(MODULE.usable_history([25.0, 25.0], [0.0, 0.0], 1.0, 0.0, 300.0), [])
        self.assertEqual(MODULE.usable_history([None] * 10, [0.0] * 10, 1.0, 0.0, 300.0), [])


class WaitTest(unittest.TestCase):
    def setUp(self):
        self.fetch = MODULE.fetch_temperature_store

    def tearDown(self):
        MODULE.fetch_temperature_store = self.fetch

    def test_cold_start_qualifies_then_waits_for_the_minimum(self):
        # A cold nozzle rising 0.5 C/min with the chamber: flat enough to
        # qualify after the dwell, then the wait runs until it reads 35 C.
        ctl, reactor, fan, unused = controller(lambda s: 28.0 + 0.5 * s / 60.0)
        gcmd = FakeGcmd(MINIMUM=35.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertGreaterEqual(28.0 + 0.5 * reactor.now / 60.0, 35.0)
        self.assertFalse(ctl.proxy_gate.forced)
        self.assertEqual(fan.commands[0], (0.0, 1.0))
        self.assertEqual(fan.commands[-1][1], 0.0)
        self.assertRegex(gcmd.responses[-1], r"^M191: chamber 35\.\dC by the nozzle, rear sensor 44\.0C$")

    def test_warm_nozzle_cools_then_qualifies(self):
        def nozzle(s):
            return 52.0 - 0.12 * s if s <= 90.0 else 41.2 + 0.02 * (s - 90.0)

        ctl, reactor, unused_fan, unused = controller(nozzle)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(FakeGcmd(MINIMUM=33.0))
        gate = ctl.proxy_gate
        self.assertGreater(reactor.now, 90.0)
        self.assertTrue(gate.cooling_seen)
        self.assertTrue(gate.by_settling or gate.by_asymptote is not None)
        self.assertFalse(gate.forced)

    def test_a_warm_printer_is_not_charged_for_the_descent(self):
        # 60 C nozzle heading for 40 C air, 33 C minimum: the chamber is
        # already warm enough, so the wait ends long before the nozzle settles.
        ctl, reactor, unused_fan, unused = controller(decay(60.0, 40.0, 200.0))
        gcmd = FakeGcmd(MINIMUM=33.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertGreaterEqual(ctl.proxy_gate.by_asymptote, 35.0)
        self.assertLess(reactor.now, 240.0)
        self.assertTrue(any("read as the chamber now" in m for m in gcmd.responses))

    def test_the_end_line_reports_where_a_cooling_nozzle_is_heading(self):
        # Zero2, 2026-12-03: qualified on a 40.1 C destination with the nozzle
        # still at 47.8 C, the wait ended "chamber 47.8C by the nozzle".
        ctl, reactor, unused_fan, unused = controller(decay(60.0, 40.0, 200.0))
        gcmd = FakeGcmd(MINIMUM=33.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        estimate = ctl.proxy_gate.by_asymptote
        nozzle = decay(60.0, 40.0, 200.0)(reactor.now)
        self.assertGreater(nozzle, estimate + 1.0)
        self.assertEqual(
            gcmd.responses[-1],
            "M191: chamber %.1fC by the nozzle's cooling, nozzle %.1fC, rear sensor 44.0C"
            % (estimate, nozzle))

    def test_a_nozzle_heading_below_the_minimum_is_not_qualified_early(self):
        samples = [(i * 5.0, decay(60.0, 25.0, 200.0)(i * 5.0)) for i in range(40)]
        estimate, reason = MODULE.cooling_asymptote(samples, 0.10, 30.0, 1800.0, 60.0)
        self.assertEqual(reason, "ok")
        self.assertLess(estimate, 33.0 + 2.0)

    def test_qualification_gives_up_rather_than_hanging_the_print(self):
        ctl, reactor, unused_fan, unused = controller(
            lambda s: 60.0 - 0.02 * s, values={"qualify_timeout": 300.0})
        gcmd = FakeGcmd(MINIMUM=33.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertTrue(ctl.proxy_gate.forced)
        self.assertGreaterEqual(reactor.now, 300.0)
        self.assertTrue(gcmd.responses[-1].endswith(", unqualified"))

    def test_a_heated_nozzle_is_refused_before_anything_runs(self):
        ctl, unused_reactor, fan, unused = controller(lambda s: 46.0, nozzle_target=46.0)
        with self.assertRaisesRegex(RuntimeError, "M104 S0"):
            ctl.cmd_CHAMBER_PREHEAT_WAIT(FakeGcmd(MINIMUM=35.0))
        self.assertEqual(fan.commands, [])

    def test_the_stir_fan_goes_back_to_its_speed_even_on_an_error(self):
        def nozzle(s):
            if s > 60.0:
                raise RuntimeError("sensor read failed")
            return 25.0 + 0.5 * s / 60.0

        ctl, unused_reactor, fan, unused = controller(nozzle, fan_speed=0.4)
        with self.assertRaisesRegex(RuntimeError, "sensor read failed"):
            ctl.cmd_CHAMBER_PREHEAT_WAIT(FakeGcmd(MINIMUM=30.0))
        self.assertEqual([speed for unused_t, speed in fan.commands], [1.0, 0.4])
        self.assertFalse(ctl.active)

    def test_overnight_history_qualifies_without_waiting(self):
        MODULE.fetch_temperature_store = store([25.3] * 400)
        ctl, unused_reactor, unused_fan, unused = controller(
            lambda s: 25.3 + 0.5 * s / 60.0, values={"history_seconds": 300.0})
        gcmd = FakeGcmd(MINIMUM=30.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertTrue(any("history" in m and m.endswith("settled") for m in gcmd.responses),
                        gcmd.responses)

    def test_history_that_disagrees_with_the_live_reading_is_ignored(self):
        MODULE.fetch_temperature_store = store([80.0] * 400)
        ctl, unused_reactor, unused_fan, unused = controller(
            lambda s: 25.3 + 0.5 * s / 60.0, values={"history_seconds": 300.0})
        gcmd = FakeGcmd(MINIMUM=30.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertTrue(any("history ignored" in m for m in gcmd.responses))
        self.assertEqual(ctl.proxy_gate.state, MODULE.ProxyGate.VALID)

    def test_unreachable_moonraker_costs_the_wait_but_never_the_print(self):
        def refuse(reactor, url, timeout):
            raise OSError("connection refused")

        MODULE.fetch_temperature_store = refuse
        ctl, unused_reactor, unused_fan, unused = controller(
            lambda s: 25.0 + 0.5 * s / 60.0, values={"history_seconds": 300.0})
        gcmd = FakeGcmd(MINIMUM=30.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertTrue(any("no temperature history" in m for m in gcmd.responses))
        self.assertEqual(ctl.proxy_gate.state, MODULE.ProxyGate.VALID)


class ConfigTest(unittest.TestCase):
    def test_shipped_cfg_matches_the_code_defaults(self):
        # Installing the extra with a trimmed section must behave as documented.
        parser = configparser.RawConfigParser(strict=False, inline_comment_prefixes=(";", "#"))
        parser.read(ROOT / "config" / "chamber_preheat.cfg", encoding="utf-8")
        shipped = dict(parser["chamber_preheat"])
        unused_ctl, unused_reactor, unused_fan, config = controller(lambda s: 25.0, values={})
        for name, value in shipped.items():
            self.assertIn(name, config.asked)
            default = config.asked[name]
            if isinstance(default, float):
                self.assertEqual(float(value), default, name)
            else:
                self.assertEqual(value, default, name)


if __name__ == "__main__":
    unittest.main()
