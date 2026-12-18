"""Unit tests for klipper/extras/chamber_preheat.py, run against fakes.

Run: python -m unittest discover -s tests -v
The nozzle is a function of seconds since the wait started; the fake reactor
jumps straight to each wake time. The bed moves toward its target at a fixed
rate each way.
"""
import ast
import configparser
import importlib.util
import math
from pathlib import Path
import shlex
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


class FakeBed:
    """A bed that heats at `rise` and cools at `fall` C/min toward its target."""

    def __init__(self, reactor, temp=100.0, target=100.0, rise=4.0, fall=12.0,
                 max_temp=125.0):
        self.reactor, self.temp, self.target = reactor, temp, target
        self.rise, self.fall, self.max_temp = rise, fall, max_temp
        self.at, self.commands = reactor.now, []

    def _advance(self, eventtime):
        minutes, self.at = max(eventtime - self.at, 0.0) / 60.0, eventtime
        if self.temp < self.target:
            self.temp = min(self.target, self.temp + self.rise * minutes)
        else:
            self.temp = max(self.target, self.temp - self.fall * minutes)

    def get_temp(self, eventtime):
        self._advance(eventtime)
        return self.temp, self.target

    def set_temp(self, degrees):
        if degrees > self.max_temp:
            raise RuntimeError("Requested temperature (%.1f) out of range" % degrees)
        self._advance(self.reactor.now)
        self.target = degrees
        self.commands.append((self.reactor.now, degrees))


class FakeHeaters:
    def __init__(self, nozzle, bed):
        self.nozzle, self.bed = nozzle, bed

    def lookup_heater(self, name):
        return {"extruder": self.nozzle, "heater_bed": self.bed}[name]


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


class FakeSaveVariables:
    def __init__(self, variables):
        self.allVariables = dict(variables)


class FakeGcode:
    def __init__(self, printer):
        self.printer, self.scripts = printer, []

    def register_command(self, name, callback, desc=None):
        self.command = callback

    def run_script_from_command(self, script):
        self.scripts.append(script)
        for line in script.splitlines():
            cmd, _, raw = line.partition(" ")
            sv = self.printer.lookup_object("save_variables", None)
            if cmd != "SAVE_VARIABLE" or sv is None:
                raise RuntimeError("Unknown command:" + cmd)
            # Klipper's own parse: shell-style quoting, then a Python literal.
            lexer = shlex.shlex(raw, posix=True)
            lexer.whitespace_split, lexer.commenters = True, "#;"
            params = dict(arg.split("=", 1) for arg in lexer)
            sv.allVariables[params["VARIABLE"]] = ast.literal_eval(params["VALUE"])


class FakePrinter:
    def __init__(self, reactor, heaters, fan, saved=None):
        self.reactor, self.heaters, self.gcode = reactor, heaters, FakeGcode(self)
        self.objects = {"gcode": self.gcode,
                        "fan_generic part_cooling_fan": FakeFanGeneric(fan),
                        "temperature_sensor chamber_temp": FakeSensor()}
        if saved is not None:
            self.objects["save_variables"] = FakeSaveVariables(saved)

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

    def getboolean(self, name, default):
        self.asked[name] = default
        value = self.values.get(name, default)
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on")
        return bool(value)


class FakeGcmd:
    def __init__(self, **params):
        self.params, self.responses = params, []

    def get_float(self, name, default=None, minval=None, maxval=None, above=None):
        return float(self.params.get(name, default))

    def get_int(self, name, default=None, minval=None, maxval=None):
        return int(self.params.get(name, default))

    def respond_info(self, message):
        self.responses.append(message)

    def error(self, message):
        return RuntimeError(message)


def controller(nozzle_curve, values=None, nozzle_target=0.0, fan_speed=0.0,
               bed=None, saved=None):
    """`bed` holds FakeBed arguments; `saved` is [save_variables]' contents,
    and None leaves the section out."""
    # History seeding is off unless a test asks for it.
    config_values = {"history_seconds": 0.0}
    config_values.update(values or {})
    reactor = FakeReactor()
    fan = FakeFan(reactor, fan_speed)
    heaters = FakeHeaters(FakeHeater(nozzle_curve, nozzle_target),
                          FakeBed(reactor, **(bed or {})))
    printer = FakePrinter(reactor, heaters, fan, saved)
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

    def test_bed_is_commanded_at_one_tenth_of_a_degree(self):
        self.assertEqual(MODULE.quantize_target(65.0 + 3.14159), 68.1)
        self.assertEqual(MODULE.quantize_target(69.96), 70.0)
        self.assertEqual(MODULE.quantize_target(65.0), 65.0)

    @staticmethod
    def _approach(seconds):
        # A chamber closing on 50 C with a 10 min time constant, from 25 C.
        return 50.0 - 25.0 * math.exp(-seconds / 600.0)

    def test_a_wait_becomes_minutes_to_go_per_degree(self):
        trace = [(t, self._approach(t)) for t in range(0, 1200, 5)]
        arrival = -600.0 * math.log(5.0 / 25.0)          # 45 C at 965.7 s
        profile = MODULE.learn_eta_profile(trace, 45.0, arrival)
        for k in (1, 3, 8, 15):
            reached = -600.0 * math.log((5.0 + k) / 25.0)
            self.assertAlmostEqual(profile[k], (arrival - reached) / 60.0, delta=0.15)
        # 20 C short is colder than the trace ever was: not learned.
        self.assertNotIn(20, profile)

    def test_blending_averages_the_first_waits_then_follows_at_the_weight(self):
        old, new = {1: 2.0, 2: 4.0}, {1: 4.0, 3: 9.0}
        self.assertEqual(MODULE.blend_eta_profile({}, new, 0, 0.33), new)
        second = MODULE.blend_eta_profile(old, new, 1, 0.33)
        self.assertAlmostEqual(second[1], 3.0)            # mean of two waits
        self.assertEqual(second[2], 4.0)                  # untouched degree kept
        self.assertEqual(second[3], 9.0)                  # new degree taken
        later = MODULE.blend_eta_profile(old, new, 9, 0.33)
        self.assertAlmostEqual(later[1], 2.0 + 0.33 * 2.0)

    def test_reading_the_profile_between_and_beyond_its_degrees(self):
        profile = {1: 1.0, 2: 2.5, 4: 6.0}
        self.assertEqual(MODULE.profile_eta(profile, 0.0), 0.0)
        self.assertAlmostEqual(MODULE.profile_eta(profile, 0.5), 0.5)
        self.assertAlmostEqual(MODULE.profile_eta(profile, 1.5), 1.75)
        self.assertAlmostEqual(MODULE.profile_eta(profile, 3.0), 4.25)
        self.assertAlmostEqual(MODULE.profile_eta(profile, 5.0), 7.75)
        self.assertIsNone(MODULE.profile_eta({}, 5.0))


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
        self.assertTrue(gate.by_settling)
        self.assertFalse(gate.forced)

    def test_a_warm_chamber_waits_for_the_nozzle_to_reach_its_air(self):
        # A 60 C nozzle cooling toward 40 C air with a 33 C minimum. The wait
        # ends only once the nozzle has nearly arrived: projecting where it is
        # heading read up to 9 C high on real Zero cooldowns, so there is no
        # early finish on a still-falling nozzle.
        curve = decay(60.0, 40.0, 60.0)
        ctl, reactor, unused_fan, unused = controller(curve)
        gcmd = FakeGcmd(MINIMUM=33.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertFalse(ctl.proxy_gate.forced)
        self.assertLess(curve(reactor.now) - 40.0, 0.5)
        self.assertRegex(gcmd.responses[-1], r"^M191: chamber 40\.\dC by the nozzle, rear sensor 44\.0C$")

    def test_a_falling_nozzle_above_the_minimum_is_not_read_as_the_chamber(self):
        # Zero2, 2026-12-03: after a heat pulse the nozzle fell through the
        # 35 C minimum at 3 C/min while the air was still near 30. The wait
        # must ride the descent out and finish on the way back up.
        def nozzle(s):
            return 30.0 + 0.5 * s / 60.0 + 30.0 * math.exp(-s / 80.0)

        ctl, reactor, unused_fan, unused = controller(nozzle)
        gcmd = FakeGcmd(MINIMUM=35.0)
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        lowest = min(range(0, 3600, 5), key=nozzle)
        self.assertGreater(nozzle(0) - 35.0, 20.0)
        self.assertGreater(reactor.now, lowest)
        self.assertGreaterEqual(nozzle(reactor.now), 35.0)
        self.assertFalse(ctl.proxy_gate.forced)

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


def rise(seconds):
    """A cold nozzle climbing 0.5 C/min with the chamber: 35 C at 840 s."""
    return 28.0 + 0.5 * seconds / 60.0


# What rise() takes per degree short of the minimum, as a saved profile.
PROFILE = [[k, 2.0 * k] for k in range(1, 21)]


def bed_wait(curve=rise, saved=None, values=None, bed=None, **params):
    """A boosted wait, set up but not run: (controller, reactor, bed, gcmd).

    The bed starts at its 100 C target, as PRINT_START's M190 leaves it, and
    heats at 4 C/min and falls at 12 C/min. MINIMUM is 35 C.
    """
    args = {"MINIMUM": 35.0, "BED_TARGET": 100.0}
    args.update(params)
    ctl, reactor, unused_fan, unused = controller(
        curve, values=values, bed=bed, saved=saved)
    return ctl, reactor, ctl.heaters.bed, FakeGcmd(**args)


def run(*args, **kwargs):
    ctl, reactor, bed, gcmd = bed_wait(*args, **kwargs)
    ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
    return ctl, reactor, bed, gcmd


class BedDrivenChamber:
    """A nozzle in chamber air that climbs `hot` C/min with the bed at 120 C,
    `cool` C/min at 100 C, and in proportion between, from 28 C. Zero2's did
    about 0.86 and 0.49 near 44 C on 2026-12-04, and at the unboosted rate
    once a released bed was back at 100 C."""

    def __init__(self, hot=1.0, cool=0.5, start=28.0):
        self.hot, self.cool, self.temp, self.at, self.bed = hot, cool, start, 0.0, None

    def __call__(self, eventtime):
        if eventtime > self.at:
            share = min(max((self.bed.get_temp(eventtime)[0] - 100.0) / 20.0, 0.0), 1.0)
            rate = self.cool + (self.hot - self.cool) * share
            self.temp += rate * (eventtime - self.at) / 60.0
            self.at = eventtime
        return self.temp


def bed_driven(saved=None, **chamber):
    """A boosted wait on a BedDrivenChamber, set up but not run."""
    chamber = BedDrivenChamber(**chamber)
    ctl, reactor, bed, gcmd = bed_wait(curve=chamber, saved=saved)
    chamber.bed = bed
    return ctl, reactor, bed, gcmd, chamber


def failing(seconds):
    if seconds > 600.0:
        raise RuntimeError("sensor read failed")
    return rise(seconds)


class BedBoostTest(unittest.TestCase):
    def test_the_bed_goes_to_its_ceiling_at_once_unless_told_not_to(self):
        unused_ctl, unused_reactor, bed, gcmd = run()
        self.assertEqual(bed.commands[0], (0.0, 120.0))
        self.assertIn("M191: bed to 120.0C while the nozzle settles", gcmd.responses)
        # BOOST=0 means no boost at all; so does a bed with no target.
        for params in ({"BOOST": 0}, {"BED_TARGET": 0.0}):
            with self.subTest(**params):
                unused_ctl, reactor, bed, unused_gcmd = run(**params)
                self.assertEqual(bed.commands, [])
                self.assertEqual(reactor.now, 840.0)

    def test_the_ceiling_is_the_lowest_of_the_three_limits(self):
        cases = [
            ({}, {"temp": 60.0, "target": 60.0}, 60.0, 85.0),   # max_bed_boost
            ({"max_bed_temp": 110.0}, {}, 100.0, 110.0),        # max_bed_temp
            ({}, {"max_temp": 115.0}, 100.0, 114.0),            # heater, less margin
        ]
        for values, bed_args, target, ceiling in cases:
            with self.subTest(values=values, bed=bed_args):
                unused_ctl, unused_reactor, bed, unused_gcmd = run(
                    values=values, bed=bed_args, BED_TARGET=target)
                self.assertEqual(max(t for unused_when, t in bed.commands), ceiling)
                self.assertEqual(bed.target, target)

    def test_a_bed_with_no_headroom_waits_without_a_boost(self):
        # A print on a 121 C bed is above the 120 C ceiling. The wait goes on
        # without touching the bed rather than stopping the print at M191.
        for args in ({"BED_TARGET": 121.0}, {"BED_TARGET": 120.0}, {"BED_TARGET": 121.0, "BOOST": 0}):
            with self.subTest(**args):
                unused_ctl, reactor, bed, gcmd = run(**args)
                self.assertEqual((bed.commands, reactor.now), ([], 840.0))
                self.assertRegex(gcmd.responses[-1], r"by the nozzle")

    def test_without_learned_values_the_bed_is_held_until_the_minimum(self):
        unused_ctl, unused_reactor, bed, unused_gcmd = run()
        self.assertEqual(bed.commands, [(0.0, 120.0), (840.0, 100.0)])

    def test_the_wait_returns_only_once_the_bed_is_back_near_its_target(self):
        # Released at 840 s from 120 C, 12 C/min puts it within 2 C at 930 s.
        unused_ctl, reactor, bed, gcmd = run()
        self.assertEqual(reactor.now, 930.0)
        self.assertLessEqual(bed.temp - 100.0, 2.0)
        self.assertIn("M191: chamber reached 35.0C, waiting for the bed to come back "
                      "to 100.0C from 120.0C", gcmd.responses)
        self.assertRegex(gcmd.responses[-1],
                         r"^M191: chamber 35\.\dC by the nozzle, bed 102\.0C, rear sensor 44\.0C$")

    def test_a_learned_fall_and_climb_release_the_bed_early(self):
        saved = {"ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2,
                 "ch_release_climb": 0.5, "ch_release_climb_waits": 2}
        unused_ctl, reactor, bed, gcmd = run(saved=saved)
        released = bed.commands[1][0]
        # 20 C at 12 C/min is 100 s, at 0.5 C/min 0.83 C, so the release is
        # due 0.83 C short of 35 C, at 740 s.
        self.assertTrue(735.0 <= released <= 750.0, bed.commands)
        self.assertEqual(reactor.now, 840.0)      # landed before the chamber
        self.assertTrue(any(m.startswith("M191: bed back to 100.0C with the chamber 0.8C short")
                            and "(2 waits)" in m for m in gcmd.responses), gcmd.responses)

    def test_without_both_learned_rates_the_bed_is_held_until_the_minimum(self):
        # The full extra filled a missing fall rate with 5 C/min, released
        # minutes early on 2026-10-13 and stalled the chamber. A learned ETA
        # with a fall rate was the release rule until 2026-12-04.
        for saved in ({"ch_eta_profile": PROFILE, "ch_eta_waits": 3,
                       "ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2},
                      {"ch_release_climb": 0.5, "ch_release_climb_waits": 2},
                      {"ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2}):
            with self.subTest(saved=sorted(saved)):
                unused_ctl, unused_reactor, bed, unused_gcmd = run(saved=saved)
                self.assertEqual(bed.commands[1], (840.0, 100.0))

    def test_a_chamber_that_stalls_once_let_go_keeps_the_bed_to_the_minimum(self):
        # A learned climb of 0: released early, the chamber would never get
        # there, and the wait has no timeout once the nozzle qualifies.
        saved = {"ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2,
                 "ch_release_climb": 0.0, "ch_release_climb_waits": 2}
        unused_ctl, unused_reactor, bed, unused_gcmd = run(saved=saved)
        self.assertEqual(bed.commands[1], (840.0, 100.0))

    def test_the_eta_profile_does_not_move_the_release(self):
        # A profile twice as fast as this chamber released at 640 s under the
        # old rule. The climb and the fall alone decide it now.
        saved = {"ch_eta_profile": [[k, 1.0 * k] for k in range(1, 21)], "ch_eta_waits": 3,
                 "ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2,
                 "ch_release_climb": 0.5, "ch_release_climb_waits": 2}
        unused_ctl, unused_reactor, bed, unused_gcmd = run(saved=saved)
        self.assertTrue(735.0 <= bed.commands[1][0] <= 750.0, bed.commands)

    def test_after_an_early_release_the_eta_is_at_the_learned_climb(self):
        saved = {"ch_eta_profile": PROFILE, "ch_eta_waits": 3,
                 "ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2,
                 "ch_release_climb": 0.25, "ch_release_climb_waits": 2}
        ctl, reactor, unused_bed, gcmd = bed_wait(saved=saved)
        seen, pause = [], reactor.pause

        def watch(waketime):
            seen.append((waketime, ctl.get_status(waketime)["chamber_eta"]))
            return pause(waketime)

        reactor.pause = watch
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        # Released at 790 s, 0.42 C short: 0.42 C at 0.25 C/min is 1.7 min,
        # where the profile (2 min a degree) would say 0.8.
        eta = next(e for t, e in seen if t > 800.0)
        self.assertAlmostEqual(eta, (35.0 - rise(800.0 - 5.0)) / 0.25, delta=0.2)

    def test_a_nozzle_that_settles_below_the_minimum_gets_the_boost_then(self):
        # Started 5 C above the minimum, so no boost at first; it settles near
        # 32 C, and the bed goes up once it has.
        def nozzle(s):
            return 30.0 + 0.5 * s / 60.0 + 10.0 * math.exp(-s / 60.0)

        ctl, unused_reactor, bed, gcmd = run(curve=nozzle)
        self.assertGreater(bed.commands[0][0], 0.0)
        self.assertEqual([t for unused_when, t in bed.commands], [120.0, 100.0])
        self.assertTrue(ctl.proxy_gate.valid)
        self.assertIn("M191: bed to 120.0C to warm the chamber", gcmd.responses)

    def test_an_error_puts_the_bed_back_to_its_print_target(self):
        ctl, unused_reactor, bed, gcmd = bed_wait(curve=failing)
        fan = ctl.printer.lookup_object("fan_generic part_cooling_fan").fan
        with self.assertRaisesRegex(RuntimeError, "sensor read failed"):
            ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertEqual([t for unused_when, t in bed.commands], [120.0, 100.0])
        self.assertEqual((ctl.bed_boost, fan.speed, ctl.active), (0.0, 0.0, False))

    def test_status_shows_the_boost_and_the_eta(self):
        ctl, reactor, unused_bed, gcmd = bed_wait()
        seen, pause = [], reactor.pause

        def watch(waketime):
            seen.append(ctl.get_status(waketime))
            return pause(waketime)

        reactor.pause = watch
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertEqual(seen[0]["bed_boost"], 20.0)
        self.assertIsNone(seen[0]["chamber_eta"])          # not qualified yet
        self.assertTrue(any(s["bed_boost"] == 20.0 and s["chamber_eta"] for s in seen))
        self.assertEqual(seen[-1]["bed_boost"], 0.0)       # back on target
        final = ctl.get_status(reactor.now)
        self.assertEqual((final["bed_boost"], final["chamber_eta"]), (0.0, 0.0))


class LearningTest(unittest.TestCase):
    @staticmethod
    def saved(ctl):
        return ctl.printer.lookup_object("save_variables").allVariables

    def test_the_fall_and_the_climb_during_it_are_saved_on_landing(self):
        ctl, unused_reactor, unused_bed, gcmd = run(saved={})
        # 20 C down to within 2 C of target in 90 s, the nozzle climbing its
        # 0.5 C/min all the while.
        self.assertAlmostEqual(self.saved(ctl)["ch_bed_fall_rate"], 20.0 / 1.5, delta=0.01)
        self.assertEqual(self.saved(ctl)["ch_bed_fall_waits"], 1)
        self.assertAlmostEqual(self.saved(ctl)["ch_release_climb"], 0.5, delta=0.01)
        self.assertEqual(self.saved(ctl)["ch_release_climb_waits"], 1)
        self.assertIn("M191: bed back from 120.0C in 90 s, 13.3 C/min, the chamber "
                      "climbing 0.50 C/min meanwhile. Now taken as 13.3 C/min (1 wait) "
                      "and 0.50 C/min (1 wait)", gcmd.responses)

    def test_a_new_climb_blends_into_the_old_at_the_learning_weight(self):
        ctl, unused_reactor, unused_bed, unused_gcmd = run(
            saved={"ch_release_climb": 1.0, "ch_release_climb_waits": 4})
        self.assertAlmostEqual(self.saved(ctl)["ch_release_climb"],
                               1.0 + 0.33 * (0.5 - 1.0), delta=0.01)
        self.assertEqual(self.saved(ctl)["ch_release_climb_waits"], 5)

    def test_a_new_fall_blends_into_the_old_at_the_learning_weight(self):
        ctl, unused_reactor, unused_bed, unused_gcmd = run(
            saved={"ch_bed_fall_rate": 6.0, "ch_bed_fall_waits": 2})
        self.assertAlmostEqual(self.saved(ctl)["ch_bed_fall_rate"],
                               6.0 + 0.33 * (20.0 / 1.5 - 6.0), delta=0.01)
        self.assertEqual(self.saved(ctl)["ch_bed_fall_waits"], 3)

    def test_a_completed_wait_saves_its_eta_profile(self):
        ctl, unused_reactor, unused_bed, unused_gcmd = run(saved={})
        profile = dict(self.saved(ctl)["ch_eta_profile"])
        # Qualified near 29 C, so degrees 1-5 short of 35 C were crossed.
        self.assertEqual(sorted(profile), [1, 2, 3, 4, 5])
        for k in profile:
            self.assertAlmostEqual(profile[k], 2.0 * k, delta=0.1)
        self.assertEqual(self.saved(ctl)["ch_eta_waits"], 1)

    def test_an_error_saves_no_eta_profile(self):
        ctl, unused_reactor, unused_bed, gcmd = bed_wait(curve=failing, saved={})
        with self.assertRaises(RuntimeError):
            ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertNotIn("ch_eta_profile", self.saved(ctl))
        self.assertEqual(ctl.gcode.scripts, [])

    def test_what_one_wait_learns_the_next_uses(self):
        # Both values go through SAVE_VARIABLE's own quoting and literal_eval.
        origin = [0.0]
        ctl, reactor, bed, gcmd = bed_wait(curve=lambda s: rise(s - origin[0]), saved={})
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        self.assertEqual(bed.commands[-1], (840.0, 100.0))
        origin[0] = reactor.now
        ctl.cmd_CHAMBER_PREHEAT_WAIT(FakeGcmd(MINIMUM=35.0, BED_TARGET=100.0))
        released = bed.commands[-1][0] - origin[0]
        self.assertLess(released, 840.0)
        self.assertEqual(self.saved(ctl)["ch_eta_waits"], 2)
        self.assertEqual(self.saved(ctl)["ch_bed_fall_waits"], 2)
        self.assertEqual(self.saved(ctl)["ch_release_climb_waits"], 2)

    def test_learned_from_one_wait_the_next_lands_bed_and_chamber_together(self):
        # The chamber slows as the bed falls. The first wait holds to the
        # minimum and learns the fall and the climb during it; the second
        # lets the bed go so that both arrive within a sample of each other,
        # and returns sooner than holding did.
        ctl, reactor, bed, gcmd, chamber = bed_driven(saved={})
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        first = reactor.now
        origin = reactor.now
        for unused in range(30):                  # the bed settles back to 100
            reactor.now += 60.0
            bed.get_temp(reactor.now)
        second = BedDrivenChamber()
        second.bed, second.at = bed, reactor.now
        ctl.heaters.nozzle.curve = second
        origin = reactor.now
        gcmd = FakeGcmd(MINIMUM=35.0, BED_TARGET=100.0)
        crossed, landed, boosted = [], [], []
        pause = reactor.pause

        def watch(waketime):
            if not crossed and second.temp >= 35.0:
                crossed.append(waketime)
            if bed.target > 100.0:
                boosted.append(waketime)
            elif boosted and not landed and bed.temp <= 102.0:
                landed.append(waketime)
            return pause(waketime)

        reactor.pause = watch
        ctl.cmd_CHAMBER_PREHEAT_WAIT(gcmd)
        # Whichever came last ended the wait on that sample, unwatched.
        landed = landed or [reactor.now]
        crossed = crossed or [reactor.now]
        self.assertTrue(any("so the two land together" in m for m in gcmd.responses), gcmd.responses)
        self.assertLessEqual(abs(landed[0] - crossed[0]), 10.0, (landed, crossed))
        self.assertLess(reactor.now - origin, first)

    def test_without_save_variables_the_boost_runs_and_nothing_is_learned(self):
        ctl, unused_reactor, bed, gcmd = run(saved=None)
        self.assertEqual(bed.commands, [(0.0, 120.0), (840.0, 100.0)])
        self.assertEqual(ctl.gcode.scripts, [])
        self.assertFalse(any("bed back from" in m for m in gcmd.responses))

    def test_learning_can_be_switched_off(self):
        saved = {"ch_eta_profile": PROFILE, "ch_eta_waits": 3,
                 "ch_bed_fall_rate": 12.0, "ch_bed_fall_waits": 2,
                 "ch_release_climb": 0.5, "ch_release_climb_waits": 2}
        ctl, unused_reactor, bed, unused_gcmd = run(
            saved=saved, values={"eta_learn": "False", "bed_fall_learn": "False"})
        self.assertEqual(bed.commands[1], (840.0, 100.0))
        self.assertEqual(ctl.gcode.scripts, [])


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
