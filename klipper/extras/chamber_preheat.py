# Chamber wait on the stirred, unheated nozzle instead of the rear sensor.
#
# The rear chamber sensor sits beside stepper_b and reads high during a soak,
# by more the longer it runs. With the hotend off, parked mid-chamber and the
# part fan stirring, the nozzle thermistor reads the air instead, but only once
# it has stopped gaining or losing heat of its own. That is a trend, not a
# threshold, and TEMPERATURE_WAIT holds the gcode mutex for its whole length,
# so no macro can judge it. This extra runs its own wait. While it waits, the
# bed can run above its print target to warm the chamber faster; it is back
# on that target before the wait returns.
#
# Cut down from chamber_preheat.py in rpcyan586/svzero-profiles to the
# qualifier, the wait and the bed boost's hold policy. Evidence is from one
# Zero on Sovol's 1.3.7.
#
# This file may be distributed under the terms of the GNU GPLv3 license.

import json
import logging
import threading
import urllib.request

TAG = "M191:"


def least_squares_slope(samples):
    """Return (C/min, standard error) for (seconds, temperature) samples.

    The nozzle thermistor carries 0.10-0.18 C of noise while the chamber
    climbs 0.2-0.5 C/min, so a two-point rate over one 5 s interval is mostly
    noise. Regressing a trailing window costs latency and buys back roughly a
    factor of three, and its standard error says how far to trust the slope.
    """
    n = len(samples)
    if n < 3:
        return None, None
    mean_t = sum(t for t, _ in samples) / n
    mean_v = sum(v for _, v in samples) / n
    sxx = sum((t - mean_t) ** 2 for t, _ in samples)
    if sxx <= 0.0:
        return None, None
    sxy = sum((t - mean_t) * (v - mean_v) for t, v in samples)
    slope = sxy / sxx
    residual = sum((v - (mean_v + slope * (t - mean_t))) ** 2
                   for t, v in samples)
    variance = residual / (n - 2) if n > 2 else 0.0
    stderr = (variance / sxx) ** 0.5
    return slope * 60.0, stderr * 60.0


class SlopeWindow:
    """Trailing least-squares view of the nozzle temperature."""

    def __init__(self, span_seconds, minimum_fill=0.8):
        self.span = span_seconds
        self.minimum_fill = minimum_fill
        self.samples = []

    def push(self, eventtime, temperature):
        # History is pushed first and the live loop continues from it, so
        # samples are monotonic. An out-of-order push would collapse the span.
        if self.samples and eventtime <= self.samples[-1][0]:
            return
        self.samples.append((eventtime, temperature))
        horizon = eventtime - self.span
        self.samples = [s for s in self.samples if s[0] >= horizon]

    def span_seconds(self):
        if len(self.samples) < 2:
            return 0.0
        return self.samples[-1][0] - self.samples[0][0]

    def value(self):
        """(slope, stderr), or (None, None) until the window is mostly full."""
        if self.span_seconds() < self.span * self.minimum_fill:
            return None, None
        return least_squares_slope(self.samples)


def eta_minutes(temperature, target, rate, minimum_rate):
    """Linear minutes to target, or None when there is no usable warming trend."""
    if temperature >= target:
        return 0.0
    if rate is None or rate < minimum_rate:
        return None
    return (target - temperature) / rate


def quantize_target(value, step=0.1):
    """Command the bed at sensible resolution; 0.01 C was meaningless."""
    return round(round(value / step) * step, 3)


def learn_eta_profile(trace, target, arrival, max_deficit=20,
                      smooth_seconds=15.0):
    """Minutes still to go at each whole degree short of `target`.

    `trace` is the qualified nozzle, [(eventtime, temperature)], and `arrival`
    is when it reached the target. Degree k maps to `arrival` minus the first
    time the nozzle, averaged over +/- smooth_seconds, came within k degrees of
    the target. Degrees the wait started inside, or never got that close to,
    are absent: they say nothing about how long that degree takes.
    """
    out = {}
    start = None
    for i, (t, unused) in enumerate(trace):
        near = [v for tt, v in trace[max(0, i - 60):i + 61]
                if abs(tt - t) <= smooth_seconds]
        deficit = target - sum(near) / len(near)
        if start is None:
            start = deficit
        for k in range(1, max_deficit + 1):
            if k < start and deficit <= k and k not in out and arrival >= t:
                out[k] = (arrival - t) / 60.0
    return out


def blend_eta_profile(old, new, waits, weight):
    """Fold one wait into the saved profile: a running mean for the first few
    waits, then an exponential average at `weight`, degree by degree."""
    alpha = max(1.0 / (waits + 1), weight)
    out = dict(old)
    for k, v in new.items():
        out[k] = v if k not in old else old[k] + alpha * (v - old[k])
    return out


def profile_eta(profile, deficit):
    """Minutes to go at `deficit` degrees short, read off a learned profile:
    linear between whole degrees, to zero below the first, and along the last
    segment beyond the deepest. None without a profile."""
    if not profile:
        return None
    if deficit <= 0.0:
        return 0.0
    keys = sorted(profile)
    below = [k for k in keys if k < deficit]
    above = [k for k in keys if k >= deficit]
    if above:
        hi = above[0]
        lo = below[-1] if below else 0
        lo_v = profile[lo] if below else 0.0
        if hi == lo:
            return profile[hi]
        return lo_v + (profile[hi] - lo_v) * (deficit - lo) / (hi - lo)
    if len(keys) >= 2:
        k1, k2 = keys[-2], keys[-1]
        slope = (profile[k2] - profile[k1]) / (k2 - k1)
        return profile[k2] + max(slope, 0.0) * (deficit - k2)
    return profile[keys[-1]] * deficit / keys[-1]


def usable_history(temperatures, targets, interval, now, span_seconds):
    """Trailing (eventtime, temperature) pairs the nozzle can be judged on.

    Moonraker keeps 1200 one-second samples of every sensor. After an idle
    night the last two minutes of them already show a settled nozzle. Samples
    are taken newest-first and stop at the first commanded nozzle target,
    because anything at or before that describes a heater, not the chamber.
    """
    if not temperatures or interval <= 0.0:
        return []
    targets = targets or []
    wanted = int(span_seconds / interval)
    picked = []
    for offset in range(1, min(len(temperatures), wanted) + 1):
        temperature = temperatures[-offset]
        target = targets[-offset] if offset <= len(targets) else 0.0
        if temperature is None:
            break
        if target is None or target > 0.0:
            break
        picked.append(temperature)
    picked.reverse()
    if len(picked) < 3:
        return []
    oldest = now - (len(picked) - 1) * interval
    return [(oldest + i * interval, t) for i, t in enumerate(picked)]


def fetch_temperature_store(reactor, base_url, timeout):
    """GET Moonraker's temperature store without stalling the reactor.

    Moonraker is on loopback and answers in milliseconds, but a stalled socket
    inside a command would freeze the MCU link, so the request runs on a
    thread while the command yields with reactor.pause().
    """
    url = base_url.rstrip("/") + "/server/temperature_store"
    box = {}

    def worker():
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                box["result"] = json.load(response).get("result")
        except Exception as error:
            box["error"] = error

    thread = threading.Thread(target=worker)
    thread.daemon = True
    thread.start()
    limit = timeout + 1.0
    eventtime = reactor.monotonic()
    deadline = eventtime + limit
    while thread.is_alive() and eventtime < deadline:
        eventtime = reactor.pause(eventtime + 0.1)
    if thread.is_alive():
        raise RuntimeError("no answer within %.0fs" % limit)
    if "error" in box:
        raise box["error"]
    return box.get("result")


class ProxyGate:
    """Qualify the nozzle as a chamber thermometer from its own trend.

    There is no warm-threshold shortcut. On 2026-08-25 a nozzle that started
    at 31.7 C, still cooling, was trusted at once because it was below a warm
    threshold, so every start now qualifies the same way.
    """

    COOLING = 2
    SETTLING = 3
    VALID = 4

    def __init__(self, ready_slope, dwell_seconds):
        self.ready_slope = ready_slope
        self.dwell_seconds = dwell_seconds
        self.cooling_seen = False
        self.dwell = 0.0
        self.valid = False
        self.state = self.COOLING
        self.forced = False
        self.by_settling = False

    def update(self, slope, elapsed_seconds, stderr=None, temperature=None,
               minimum=None, confidence=2.0):
        """Advance on a regressed slope; None means the window is not full."""
        if self.valid or slope is None:
            return self.valid
        if slope < self.ready_slope:
            # Still shedding its own heat, so it is reading itself.
            self.cooling_seen = True
            self.dwell = 0.0
            self.state = self.COOLING
            return False
        # A nozzle that was clearly cooling, has flattened to within the
        # regression's own uncertainty of zero, and sits above the minimum has
        # already reached chamber air. The dwell exists to reject a momentary
        # flat spot in noise, and the standard error answers that directly.
        settled = slope + confidence * (stderr or 0.0) >= 0.0
        above = (
            minimum is not None and temperature is not None
            and temperature >= minimum
        )
        if self.cooling_seen and settled and above:
            self.valid = True
            self.state = self.VALID
            self.by_settling = True
            return True
        self.dwell += elapsed_seconds
        self.state = self.SETTLING
        if self.dwell >= self.dwell_seconds:
            self.valid = True
            self.state = self.VALID
        return self.valid

    def force(self):
        """Give up waiting and proceed unqualified, recording that we did."""
        self.forced = True
        self.valid = True
        self.state = self.VALID
        return self.valid


class ChamberPreheat:
    cmd_CHAMBER_PREHEAT_WAIT_help = (
        "Wait until the stirred, unheated nozzle reads at least MINIMUM, "
        "with the bed boosted above BED_TARGET meanwhile"
    )

    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.heaters = self.printer.load_object(config, "heaters")
        # Defaults here match config/chamber_preheat.cfg; a test pins the pair.
        self.stir_fan = config.get("stir_fan", "part_cooling_fan")
        self.chamber_sensor = config.get(
            "chamber_sensor", "temperature_sensor chamber_temp")
        self.update_seconds = config.getfloat(
            "update_seconds", 5.0, minval=1.0)
        # Qualification: the regressed slope reaches this band from below and
        # holds for the dwell, or the standard error already says it is flat.
        self.ready_slope = config.getfloat("ready_slope", -0.02, maxval=0.0)
        self.settle_dwell = config.getfloat("settle_dwell", 30.0, minval=5.0)
        # Give up qualifying rather than hang a print. Proceeding is announced
        # and the wait then reads the nozzle unqualified.
        self.qualify_timeout = config.getfloat(
            "qualify_timeout", 900.0, minval=60.0)
        self.slope_window = config.getfloat(
            "slope_window_seconds", 120.0, minval=30.0)
        self.slope_confidence = config.getfloat(
            "slope_confidence", 2.0, minval=0.0)
        self.minimum_rate = config.getfloat("minimum_rate", 0.02, above=0.0)
        # Seed the slope window from Moonraker's temperature store. Zero turns
        # it off; any failure only costs the first two minutes of the wait.
        self.history_seconds = config.getfloat(
            "history_seconds", 300.0, minval=0.0)
        self.history_interval = config.getfloat(
            "history_interval", 1.0, above=0.0)
        # The store's newest sample and the live reading are a second apart.
        # If they disagree the store is stale, and splicing it on would read
        # as a step change.
        self.history_match = config.getfloat(
            "history_match_tolerance", 2.0, above=0.0)
        self.moonraker_url = config.get(
            "moonraker_url", "http://127.0.0.1:7125")
        self.moonraker_timeout = config.getfloat(
            "moonraker_timeout", 5.0, above=0.0)
        self.report_seconds = config.getfloat(
            "report_seconds", 60.0, minval=5.0)
        # Bed boost ceiling: BED_TARGET + max_bed_boost, never above
        # max_bed_temp or the heater's max_temp less max_temp_margin. Sovol's
        # manual gives the bed as 120 C at most, and max_temp (125) is a
        # shutdown threshold, not a clamp. The bed is commanded to the ceiling
        # in one step, so 120 leaves 5 C for overshoot.
        self.max_bed_boost = config.getfloat("max_bed_boost", 25.0, minval=0.0)
        self.max_bed_temp = config.getfloat("max_bed_temp", 120.0, above=0.0)
        self.max_temp_margin = config.getfloat(
            "max_temp_margin", 1.0, minval=0.0)
        # PRINT_START runs CLEAN_NOZZLE and probes Z with the nozzle right
        # after M191, with no M190 between, so a boosted wait returns only once
        # the bed is back this close to BED_TARGET.
        self.bed_tolerance = config.getfloat("bed_tolerance", 2.0, above=0.0)
        # Each completed wait saves its minutes to go at each whole degree
        # short of the minimum (ch_eta_profile), for the console's estimate.
        # Each release saves how fast the bed fell (ch_bed_fall_rate) and how
        # fast the nozzle still climbed while it did (ch_release_climb), which
        # together time the release. All three are blended over waits at
        # eta_learn_weight; bed_fall_learn covers the last two. Without
        # [save_variables] none is learned. The live fit has little to go on
        # while the bed heats: on a 2026-10-13 soak it read 134 min, then 49,
        # 91 and 29, for a 17 min wait. Predicting each of six waits from the
        # other five, the learned profile was out by 0.67 min on average and
        # 3.2 at worst.
        self.eta_learn = config.getboolean("eta_learn", True)
        self.bed_fall_learn = config.getboolean("bed_fall_learn", True)
        self.eta_learn_weight = config.getfloat(
            "eta_learn_weight", 0.33, above=0.0, maxval=1.0)
        self.active = False
        self.slope = None
        self.slope_stderr = None
        self.proxy_gate = None
        self.bed_boost = 0.0
        self.chamber_eta = None
        self.eta_profile, self.eta_waits = {}, 0
        self.eta_hot_time = None
        self.gcode.register_command(
            "CHAMBER_PREHEAT_WAIT", self.cmd_CHAMBER_PREHEAT_WAIT,
            desc=self.cmd_CHAMBER_PREHEAT_WAIT_help)

    @staticmethod
    def _trend(slope, stderr=None):
        if slope is None:
            return ""
        if stderr is None:
            return " (%+.2f C/min)" % slope
        return " (%+.2f +/- %.2f C/min)" % (slope, stderr)

    def _rear(self, eventtime):
        """The rear sensor's reading for the console, or "" if there is none."""
        sensor = self.printer.lookup_object(self.chamber_sensor, None)
        if sensor is None:
            return ""
        temperature = sensor.get_status(eventtime).get("temperature")
        return "" if temperature is None else ", rear sensor %.1fC" % temperature

    @staticmethod
    def _waits(count):
        return "%d %s" % (count, "wait" if count == 1 else "waits")

    def _set_bed(self, bed, target, bed_target):
        bed.set_temp(target)
        self.bed_boost = target - bed_target

    def _variables(self):
        """[save_variables]' values, or None without the section."""
        sv = self.printer.lookup_object("save_variables", None)
        if sv is None:
            return None
        return getattr(sv, "allVariables", None) or {}

    def _load_eta_profile(self):
        """The saved profile as {degree: minutes}, and how many waits made
        it."""
        stored = self._variables() if self.eta_learn else None
        if stored is None:
            return {}, 0
        try:
            return ({int(k): float(v)
                     for k, v in stored.get("ch_eta_profile", [])},
                    int(stored.get("ch_eta_waits", 0)))
        except (TypeError, ValueError):
            return {}, 0

    def _load_bed_fall(self):
        """The learned fall of a released bed in C/min, and how many waits
        made it; (None, 0) before any."""
        stored = self._variables() if self.bed_fall_learn else None
        if stored is None:
            return None, 0
        try:
            rate = stored.get("ch_bed_fall_rate")
            return ((float(rate) if rate else None),
                    int(stored.get("ch_bed_fall_waits", 0)))
        except (TypeError, ValueError):
            return None, 0

    def _load_release_climb(self):
        """The learned climb of the nozzle while a released bed falls, in
        C/min, and how many waits made it; (None, 0) before any. 0.0 is a
        learned value: a chamber that stalls once the bed is let go."""
        stored = self._variables() if self.bed_fall_learn else None
        if stored is None:
            return None, 0
        try:
            rate = stored.get("ch_release_climb")
            return ((float(rate) if rate is not None else None),
                    int(stored.get("ch_release_climb_waits", 0)))
        except (TypeError, ValueError):
            return None, 0

    def _profile_eta(self, temperature, minimum, eventtime):
        """The learned ETA, scaled by this wait's own pace once the bed is hot.

        The nozzle barely moves while the bed heats, so the pace only counts
        from when the bed first came within 2 C of its ceiling, and only after
        2 min of that.
        """
        eta = profile_eta(self.eta_profile, minimum - temperature)
        if eta is None or self.eta_hot_time is None:
            return eta
        span = (eventtime - self.eta_hot_time[0]) / 60.0
        expected = (profile_eta(self.eta_profile,
                                minimum - self.eta_hot_time[1]) - eta)
        if span >= 2.0 and expected > 0.5:
            eta *= min(max(span / expected, 0.5), 2.0)
        return eta

    def _eta(self, temperature, minimum, eventtime):
        """Minutes to the minimum: from past waits when there are any,
        otherwise linear on the slope; None when there is no trend."""
        if temperature >= minimum:
            return 0.0
        learned = self._profile_eta(temperature, minimum, eventtime)
        if learned is not None:
            return learned
        return eta_minutes(temperature, minimum, self.slope, self.minimum_rate)

    def _save_eta_profile(self, minimum, arrival, trace):
        """Fold this wait's nozzle trace into the saved profile. Never fails
        a wait."""
        try:
            if (not self.eta_learn or arrival is None or len(trace) < 10
                    or trace[-1][1] - trace[0][1] < 3.0
                    or self._variables() is None):
                return
            learned = learn_eta_profile(trace, minimum, arrival)
            if not learned:
                return
            merged = blend_eta_profile(self.eta_profile, learned,
                                       self.eta_waits, self.eta_learn_weight)
            value = json.dumps([[k, round(merged[k], 2)]
                                for k in sorted(merged)])
            self.gcode.run_script_from_command(
                "SAVE_VARIABLE VARIABLE=ch_eta_profile VALUE='%s'\n"
                "SAVE_VARIABLE VARIABLE=ch_eta_waits VALUE=%d"
                % (value, self.eta_waits + 1))
        except Exception:
            logging.exception("chamber_preheat: ETA profile not saved")

    def _record_fall(self, gcmd, fall, landed_at, landing, nozzle_temp):
        """Fold the fall just timed, and the nozzle's climb during it, into
        the saved rates. Never fails a wait.

        The drop runs to `landing` and the time to within bed_tolerance of
        it, which is what the release has to allow for; the climb is over
        the same span.
        """
        try:
            if fall is None or not self.bed_fall_learn:
                return
            began, from_temp, from_nozzle = fall
            drop, seconds = from_temp - landing, landed_at - began
            if drop < 3.0 or seconds <= 0.0 or self._variables() is None:
                return
            observed = min(max(drop / (seconds / 60.0), 1.0), 60.0)
            old, waits = self._load_bed_fall()
            rate = (observed if old is None
                    else old + self.eta_learn_weight * (observed - old))
            climbed = min(max((nozzle_temp - from_nozzle)
                              / (seconds / 60.0), 0.0), 10.0)
            old_climb, climb_waits = self._load_release_climb()
            climb = (climbed if old_climb is None
                     else old_climb + self.eta_learn_weight
                     * (climbed - old_climb))
            self.gcode.run_script_from_command(
                "SAVE_VARIABLE VARIABLE=ch_bed_fall_rate VALUE=%.2f\n"
                "SAVE_VARIABLE VARIABLE=ch_bed_fall_waits VALUE=%d\n"
                "SAVE_VARIABLE VARIABLE=ch_release_climb VALUE=%.2f\n"
                "SAVE_VARIABLE VARIABLE=ch_release_climb_waits VALUE=%d"
                % (rate, waits + 1, climb, climb_waits + 1))
            gcmd.respond_info(
                "%s bed back from %.1fC in %.0f s, %.1f C/min, the chamber "
                "climbing %.2f C/min meanwhile. Now taken as %.1f C/min (%s) "
                "and %.2f C/min (%s)"
                % (TAG, from_temp, seconds, observed, climbed, rate,
                   self._waits(waits + 1), climb,
                   self._waits(climb_waits + 1)))
        except Exception:
            logging.exception("chamber_preheat: bed fall rate not saved")

    def _seed_from_history(self, gcmd, window, gate, now, current_temp):
        """Pre-fill the slope window from Moonraker. Never fatal."""
        if self.history_seconds <= 0.0:
            return 0.0
        try:
            result = fetch_temperature_store(
                self.reactor, self.moonraker_url, self.moonraker_timeout)
        except Exception as error:
            gcmd.respond_info(
                "%s no temperature history from Moonraker (%s)" % (TAG, error))
            return 0.0
        extruder = (result or {}).get("extruder") or {}
        samples = usable_history(
            extruder.get("temperatures"), extruder.get("targets"),
            self.history_interval, now, self.history_seconds)
        if not samples:
            return 0.0
        drift = abs(samples[-1][1] - current_temp)
        if drift > self.history_match:
            gcmd.respond_info(
                "%s temperature history ignored, %.1fC off the live reading"
                % (TAG, drift))
            return 0.0
        previous = samples[0][0]
        for eventtime, temperature in samples:
            window.push(eventtime, temperature)
            slope, unused_stderr = window.value()
            gate.update(slope, eventtime - previous)
            previous = eventtime
        return samples[-1][0] - samples[0][0]

    def cmd_CHAMBER_PREHEAT_WAIT(self, gcmd):
        minimum = gcmd.get_float("MINIMUM")
        stir = gcmd.get_float("STIR", 1.0, minval=0.0, maxval=1.0)
        bed_target = gcmd.get_float("BED_TARGET", 0.0, minval=0.0)
        boost = gcmd.get_int("BOOST", 1, minval=0, maxval=1)
        nozzle = self.heaters.lookup_heater("extruder")
        fan_object = self.printer.lookup_object(
            "fan_generic " + self.stir_fan, None)
        if fan_object is None:
            raise gcmd.error("chamber_preheat: no [fan_generic %s] to stir with"
                             % self.stir_fan)
        fan = fan_object.fan
        start_time = self.reactor.monotonic()
        start_temp, nozzle_target = nozzle.get_temp(start_time)
        if nozzle_target > 0.0:
            # A heated nozzle reads its heater, so there is nothing to qualify.
            raise gcmd.error("chamber_preheat: the hotend is set to %.0fC; "
                             "turn it off (M104 S0) before the wait"
                             % nozzle_target)
        # BOOST=0 means no boost at all. In the full extra only the opening
        # boost read it, and on 2026-10-13 BOOST=0 still took a 100 C bed to
        # 119 C.
        bed, ceiling = None, bed_target
        if boost and bed_target > 0.0:
            bed = self.heaters.lookup_heater("heater_bed")
            safe = min(self.max_bed_temp, bed.max_temp - self.max_temp_margin)
            # A bed already at or above the ceiling has no room to boost. That
            # costs this wait the boost, never the print.
            ceiling = max(bed_target, quantize_target(
                min(bed_target + self.max_bed_boost, safe)))
        boosting = ceiling > bed_target
        previous_speed = fan.get_status(start_time).get("speed", 0.0)
        gate = self.proxy_gate = ProxyGate(self.ready_slope, self.settle_dwell)
        window = SlopeWindow(self.slope_window)
        self.active = True
        self.slope = self.slope_stderr = self.chamber_eta = None
        self.bed_boost = 0.0
        self.eta_profile, self.eta_waits = self._load_eta_profile()
        fall_rate, fall_waits = self._load_bed_fall()
        climb, climb_waits = self._load_release_climb()
        self.eta_hot_time = None
        trace = []
        try:
            fan.set_speed(stir)
            if boosting and start_temp < minimum:
                # The ceiling depends on nothing qualification learns, so the
                # bed goes there now. Waiting for it on 2026-08-26 left the
                # bed at its print target for four minutes while the nozzle
                # settled.
                self._set_bed(bed, ceiling, bed_target)
                gcmd.respond_info("%s bed to %.1fC while the nozzle settles"
                                  % (TAG, ceiling))
            # History first, then the live sample, so the window stays ordered.
            seeded = self._seed_from_history(
                gcmd, window, gate, start_time, start_temp)
            window.push(start_time, start_temp)
            if seeded:
                self.slope, self.slope_stderr = window.value()
                gcmd.respond_info(
                    "%s %.0f min of temperature history, nozzle%s, %s"
                    % (TAG, seeded / 60.0, self._trend(self.slope),
                       "settled" if gate.valid else "still settling"))

            eventtime = previous = start_time
            nozzle_temp = start_temp
            deadline = start_time + self.qualify_timeout
            next_report = start_time + self.report_seconds
            while not gate.valid:
                if self.printer.is_shutdown():
                    raise gcmd.error("chamber_preheat: Klipper shut down")
                eventtime = self.reactor.pause(eventtime + self.update_seconds)
                nozzle_temp, unused_target = nozzle.get_temp(eventtime)
                window.push(eventtime, nozzle_temp)
                self.slope, self.slope_stderr = window.value()
                gate.update(self.slope, eventtime - previous,
                            self.slope_stderr, nozzle_temp, minimum,
                            self.slope_confidence)
                previous = eventtime
                if not gate.valid and eventtime >= deadline:
                    gate.force()
                    gcmd.respond_info(
                        "%s nozzle did not settle in %.0f min, going ahead on "
                        "its reading" % (TAG, self.qualify_timeout / 60.0))
                if not gate.valid and eventtime >= next_report:
                    gcmd.respond_info(
                        "%s nozzle settling at %.1fC%s, steady for %.0f of %.0f s"
                        % (TAG, nozzle_temp, self._trend(self.slope),
                           gate.dwell, self.settle_dwell))
                    next_report = eventtime + self.report_seconds

            # The bed holds its ceiling while the chamber climbs, and is
            # released back to BED_TARGET, not walked down, when the nozzle
            # reaches the minimum. The full extra's first planner walked it
            # down at 1 C/min to land as the chamber arrived; on 2026-09-03
            # that kept it below the ceiling for twenty minutes of the soak.
            # It is let go earlier only when the degrees still to go, at the
            # rate the nozzle climbs while a released bed falls, fit inside
            # the bed's fall, so the two land together. Both rates are learned
            # from past releases; until there are both, or if the chamber
            # stopped climbing once let go, the bed holds to the minimum.
            # The ETA at the held rate is the wrong yardstick: with the bed
            # back at its target the chamber climbs at its unboosted rate,
            # about half the held one near the minimum on Zero2, so every
            # early release decided on it (five, 2026-10-14 to 2026-12-04)
            # took 1.1 to 1.6 times its ETA. No fall rate is assumed either:
            # the full extra's default 5 C/min, against a measured 14 with the
            # part fan stirring, released 7.5 and 5.8 min early on 2026-10-13.
            reached = nozzle_temp >= minimum
            arrival = eventtime if reached else None
            released, landed, fall = not boosting, not self.bed_boost, None
            fall_minutes = ((ceiling - bed_target) / fall_rate
                            if fall_rate else None)
            covers = (climb * fall_minutes
                      if climb is not None and fall_minutes is not None
                      else None)
            if not reached:
                eta = self._eta(nozzle_temp, minimum, eventtime)
                gcmd.respond_info(
                    "%s nozzle settled at %.1fC%s, waiting for %.1fC%s%s"
                    % (TAG, nozzle_temp, self._trend(self.slope), minimum,
                       "" if eta is None else ", about %.0f min%s" % (
                           max(eta, 1.0),
                           " (from %s)" % self._waits(self.eta_waits)
                           if self.eta_profile else ""),
                       self._rear(eventtime)))
            told_bed = False
            next_report = eventtime + self.report_seconds
            while True:
                bed_temp = bed.get_temp(eventtime)[0] if boosting else None
                if not reached and nozzle_temp >= minimum:
                    reached, arrival = True, eventtime
                if (self.eta_hot_time is None and self.bed_boost
                        and bed_temp >= ceiling - 2.0):
                    self.eta_hot_time = (eventtime, nozzle_temp)
                # Once the bed is let go, minutes to go are at the learned
                # climb, not the held pace.
                self.chamber_eta = (
                    max(minimum - nozzle_temp, 0.0) / climb
                    if fall is not None and climb
                    else self._eta(nozzle_temp, minimum, eventtime))
                if not released:
                    early = (not reached and covers is not None
                             and minimum - nozzle_temp <= covers)
                    if reached or early:
                        released = True
                        if self.bed_boost:
                            fall = (eventtime, bed_temp, nozzle_temp)
                            self._set_bed(bed, bed_target, bed_target)
                            if early:
                                gcmd.respond_info(
                                    "%s bed back to %.1fC with the chamber "
                                    "%.1fC short: it falls %.1f C/min here "
                                    "(%s) and the chamber climbs %.2f C/min "
                                    "meanwhile (%s), so the two land together"
                                    % (TAG, bed_target, minimum - nozzle_temp,
                                       fall_rate, self._waits(fall_waits),
                                       climb, self._waits(climb_waits)))
                    elif not self.bed_boost:
                        # The nozzle started above the minimum and settled
                        # below it.
                        self._set_bed(bed, ceiling, bed_target)
                        landed = False
                        gcmd.respond_info("%s bed to %.1fC to warm the chamber"
                                          % (TAG, ceiling))
                if (not landed and released
                        and abs(bed_temp - bed_target) <= self.bed_tolerance):
                    landed = True
                    self._record_fall(gcmd, fall, eventtime, bed_target,
                                      nozzle_temp)
                if reached and landed:
                    break
                if reached and not told_bed:
                    told_bed = True
                    gcmd.respond_info(
                        "%s chamber reached %.1fC, waiting for the bed to "
                        "come back to %.1fC from %.1fC"
                        % (TAG, nozzle_temp, bed_target, bed_temp))
                    next_report = eventtime + self.report_seconds
                elif eventtime >= next_report:
                    if reached:
                        gcmd.respond_info(
                            "%s waiting for the bed to come back to %.1fC, "
                            "%.1fC now" % (TAG, bed_target, bed_temp))
                    else:
                        gcmd.respond_info(
                            "%s chamber %.1fC of %.1fC%s, %s%s%s"
                            % (TAG, nozzle_temp, minimum,
                               self._trend(self.slope),
                               "not warming yet" if self.chamber_eta is None
                               else "about %.0f min to go"
                               % max(self.chamber_eta, 1.0),
                               ", bed %.1fC" % bed_temp if boosting else "",
                               self._rear(eventtime)))
                    next_report = eventtime + self.report_seconds
                if self.printer.is_shutdown():
                    raise gcmd.error("chamber_preheat: Klipper shut down")
                eventtime = self.reactor.pause(eventtime + self.update_seconds)
                nozzle_temp, unused_target = nozzle.get_temp(eventtime)
                window.push(eventtime, nozzle_temp)
                self.slope, self.slope_stderr = window.value()
                trace.append((eventtime, nozzle_temp))
            gcmd.respond_info(
                "%s chamber %.1fC by the nozzle%s%s%s"
                % (TAG, nozzle_temp,
                   ", bed %.1fC" % bed_temp if boosting else "",
                   self._rear(eventtime),
                   ", unqualified" if gate.forced else ""))
            self._save_eta_profile(minimum, arrival, trace)
        finally:
            # Any return, error or shutdown puts a boosted bed back to
            # BED_TARGET and the stir fan back to its speed.
            try:
                if self.bed_boost:
                    self._set_bed(bed, bed_target, bed_target)
            finally:
                fan.set_speed(previous_speed)
                self.active = False

    def get_status(self, eventtime):
        gate = self.proxy_gate
        return {
            "active": self.active,
            "slope": self.slope,
            "slope_stderr": self.slope_stderr,
            "proxy_validity": None if gate is None else gate.state,
            "forced": False if gate is None else gate.forced,
            # C above BED_TARGET the bed is commanded to, and minutes until
            # the nozzle reaches the minimum (None before it qualifies or
            # without a trend).
            "bed_boost": self.bed_boost,
            "chamber_eta": self.chamber_eta,
        }


def load_config(config):
    return ChamberPreheat(config)
