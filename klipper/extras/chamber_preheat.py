# Chamber wait on the stirred, unheated nozzle instead of the rear sensor.
#
# The rear chamber sensor sits beside stepper_b and reads high during a soak,
# by more the longer it runs. With the hotend off, parked mid-chamber and the
# part fan stirring, the nozzle thermistor reads the air instead, but only once
# it has stopped gaining or losing heat of its own. That is a trend, not a
# threshold, and TEMPERATURE_WAIT holds the gcode mutex for its whole length,
# so no macro can judge it. This extra runs its own wait.
#
# Cut down from chamber_preheat.py in rpcyan586/svzero-profiles to the
# qualifier and the wait. Evidence is from one Zero on Sovol's 1.3.7.
#
# This file may be distributed under the terms of the GNU GPLv3 license.

import json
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


def _line(points):
    """Ordinary least squares through (x, y) pairs."""
    n = len(points)
    if n < 3:
        return None, None
    mean_x = sum(x for x, unused in points) / n
    mean_y = sum(y for unused, y in points) / n
    sxx = sum((x - mean_x) ** 2 for x, unused in points)
    if sxx <= 0.0:
        return None, None
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in points)
    gradient = sxy / sxx
    return gradient, mean_y - gradient * mean_x


def cooling_asymptote(samples, min_decay, tau_min, tau_max, drop_max,
                      min_span=60.0, min_samples=12):
    """Where a cooling nozzle is heading, from Newton's law of cooling.

    dT/dt = -(T - T_inf)/tau, so regressing each sub-block's rate against its
    mean temperature gives a line whose intercept and gradient yield
    T_inf = -b/m. The nozzle asymptotes to chamber air, so T_inf is a chamber
    estimate available long before the nozzle gets there.

    Only a nozzle that is clearly shedding heat is admitted. On a cold start
    the nozzle rises with the chamber, noise supplies a spurious curvature and
    -b/m explodes: replayed without this guard, four recorded cold starts
    overshot the true settling point by +62 to +125 C.

    Returns (temperature, reason). A None temperature means "do not use".
    """
    if len(samples) < min_samples:
        return None, "too few samples"
    if samples[-1][0] - samples[0][0] < min_span:
        return None, "span too short"
    slope, stderr = least_squares_slope(samples)
    if slope is None:
        return None, "no fit"
    if slope + 2.0 * (stderr or 0.0) >= -min_decay:
        return None, "not clearly cooling"
    blocks = []
    size = max(3, len(samples) // 4)
    for start in range(0, len(samples) - size + 1, size):
        chunk = samples[start:start + size]
        rate, unused = least_squares_slope(chunk)
        if rate is None:
            continue
        mean_temp = sum(v for unused_t, v in chunk) / len(chunk)
        blocks.append((mean_temp, rate))
    if len(blocks) < 3:
        return None, "too few blocks"
    gradient, intercept = _line(blocks)
    if gradient is None or gradient >= 0.0:
        return None, "no decay curvature"
    tau = -60.0 / gradient
    if not tau_min <= tau <= tau_max:
        return None, "time constant %.0fs implausible" % tau
    estimate = -intercept / gradient
    now = samples[-1][1]
    if estimate >= now or estimate < now - drop_max:
        return None, "asymptote not below the nozzle"
    return estimate, "ok"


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
        self.by_asymptote = None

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

    def qualify_by_asymptote(self, estimate):
        """Accept a still-cooling nozzle whose destination is already warm."""
        self.valid = True
        self.state = self.VALID
        self.by_asymptote = estimate
        return True

    def force(self):
        """Give up waiting and proceed unqualified, recording that we did."""
        self.forced = True
        self.valid = True
        self.state = self.VALID
        return self.valid


class ChamberPreheat:
    cmd_CHAMBER_PREHEAT_WAIT_help = (
        "Wait until the stirred, unheated nozzle reads at least MINIMUM"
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
        # A still-cooling nozzle qualifies when its Newton-cooling destination
        # clears MINIMUM by this margin. Zero turns it off.
        self.asymptote_margin = config.getfloat(
            "asymptote_margin", 2.0, minval=0.0)
        self.asymptote_min_decay = config.getfloat(
            "asymptote_min_decay", 0.10, above=0.0)
        self.asymptote_tau_min = config.getfloat(
            "asymptote_tau_min", 30.0, above=0.0)
        self.asymptote_tau_max = config.getfloat(
            "asymptote_tau_max", 1800.0, above=0.0)
        self.asymptote_drop_max = config.getfloat(
            "asymptote_drop_max", 60.0, above=0.0)
        self.asymptote_min_span = config.getfloat(
            "asymptote_min_span", 60.0, above=0.0)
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
        self.active = False
        self.slope = None
        self.slope_stderr = None
        self.proxy_gate = None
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
        previous_speed = fan.get_status(start_time).get("speed", 0.0)
        gate = self.proxy_gate = ProxyGate(self.ready_slope, self.settle_dwell)
        window = SlopeWindow(self.slope_window)
        self.active = True
        self.slope = self.slope_stderr = None
        try:
            fan.set_speed(stir)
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
                if not gate.valid and self.asymptote_margin > 0.0:
                    estimate, unused_reason = cooling_asymptote(
                        window.samples, self.asymptote_min_decay,
                        self.asymptote_tau_min, self.asymptote_tau_max,
                        self.asymptote_drop_max, self.asymptote_min_span)
                    if (estimate is not None
                            and estimate >= minimum + self.asymptote_margin):
                        # Still cooling, but heading somewhere warm enough:
                        # take the destination as the chamber and stop
                        # waiting out the descent.
                        gate.qualify_by_asymptote(estimate)
                        gcmd.respond_info(
                            "%s nozzle is heading for %.1fC, above the %.1fC "
                            "needed, so it is read as the chamber now"
                            % (TAG, estimate, minimum + self.asymptote_margin))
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

            if nozzle_temp < minimum:
                eta = eta_minutes(nozzle_temp, minimum, self.slope,
                                  self.minimum_rate)
                gcmd.respond_info(
                    "%s nozzle settled at %.1fC%s, waiting for %.1fC%s%s"
                    % (TAG, nozzle_temp, self._trend(self.slope),
                       minimum, "" if eta is None else
                       ", about %.0f min" % max(eta, 1.0),
                       self._rear(eventtime)))
            next_report = eventtime + self.report_seconds
            while nozzle_temp < minimum:
                if self.printer.is_shutdown():
                    raise gcmd.error("chamber_preheat: Klipper shut down")
                eventtime = self.reactor.pause(eventtime + self.update_seconds)
                nozzle_temp, unused_target = nozzle.get_temp(eventtime)
                window.push(eventtime, nozzle_temp)
                self.slope, self.slope_stderr = window.value()
                if eventtime >= next_report and nozzle_temp < minimum:
                    eta = eta_minutes(nozzle_temp, minimum, self.slope,
                                      self.minimum_rate)
                    gcmd.respond_info(
                        "%s chamber %.1fC of %.1fC%s, %s%s"
                        % (TAG, nozzle_temp, minimum, self._trend(self.slope),
                           "not warming yet" if eta is None
                           else "about %.0f min to go" % max(eta, 1.0),
                           self._rear(eventtime)))
                    next_report = eventtime + self.report_seconds
            estimate = gate.by_asymptote
            if estimate is not None and estimate < nozzle_temp:
                # Qualified on where it is heading: the nozzle is still above
                # the air, so its own reading is not the chamber.
                reading = "chamber %.1fC by the nozzle's cooling, nozzle %.1fC" % (
                    estimate, nozzle_temp)
            else:
                reading = "chamber %.1fC by the nozzle" % nozzle_temp
            gcmd.respond_info(
                "%s %s%s%s" % (TAG, reading, self._rear(eventtime),
                               ", unqualified" if gate.forced else ""))
        finally:
            # Any return, error or shutdown puts the stir fan back.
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
            "asymptote": None if gate is None else gate.by_asymptote,
        }


def load_config(config):
    return ChamberPreheat(config)
