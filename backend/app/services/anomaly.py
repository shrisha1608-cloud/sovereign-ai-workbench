"""Finds sensor values that do not fit a machine's own healthy baseline.

There are no built-in limits. A person marks one dataset of a machine as healthy;
its median and spread per column become the baseline. Later values are measured in
units of that spread. Two rules, so that a single bad reading raises no alarm:
- OUT_OF_RANGE: at least 3 readings in a row more than 4 spreads away
- SHIFTED: the average of 20 readings more than 1.5 spreads away (slow drift, small steps)
"""
from dataclasses import dataclass
from typing import List, Optional

import numpy as np

MIN_BASELINE_READINGS = 30
RANGE_LIMIT, RANGE_RUN = 4.0, 3
SHIFT_LIMIT, SHIFT_WINDOW = 1.5, 20

@dataclass
class Baseline:
    center: float
    spread: float
    count: int

@dataclass
class Event:
    kind: str  # OUT_OF_RANGE or SHIFTED
    start: int  # first and last row
    end: int
    peak: float  # the value furthest from the baseline
    score: float  # its distance in spreads, negative when below

def make_baseline(values: np.ndarray) -> Optional[Baseline]:
    values = values[np.isfinite(values)]
    if len(values) < MIN_BASELINE_READINGS:
        return None
    center = float(np.median(values))
    spread = float(1.4826 * np.median(np.abs(values - center)))  # equals the standard deviation for normal noise
    # A value that hardly moves (a speed setpoint) must not raise alarms for its last digit
    return Baseline(center, max(spread, 0.005 * abs(center), 1e-6), len(values))

def _runs(flags: np.ndarray) -> List[tuple]:
    edges = np.flatnonzero(np.diff(np.concatenate(([0], flags.astype(int), [0]))))
    return [(int(a), int(b) - 1) for a, b in zip(edges[::2], edges[1::2])]

def find_anomalies(values: np.ndarray, baseline: Baseline) -> List[Event]:
    rows = np.flatnonzero(np.isfinite(values))  # skip gaps, but report original rows
    if not len(rows):
        return []
    z = (values[rows] - baseline.center) / baseline.spread
    marked = np.zeros(len(z), dtype=bool)
    sharp = np.zeros(len(z), dtype=bool)
    for sign in (1, -1):
        for a, b in _runs(sign * z > RANGE_LIMIT):
            if b - a + 1 >= RANGE_RUN:
                marked[a:b + 1] = sharp[a:b + 1] = True
    if len(z) >= SHIFT_WINDOW:
        # Limit single readings first, so that one spike cannot move the average
        means = np.convolve(np.clip(z, -RANGE_LIMIT, RANGE_LIMIT), np.ones(SHIFT_WINDOW) / SHIFT_WINDOW, "valid")
        for i in np.flatnonzero(np.abs(means) > SHIFT_LIMIT):
            marked[i:i + SHIFT_WINDOW] = True
    events = []
    for a, b in _runs(marked):
        # The averaging window reaches past the fault. Report only the part that is clearly off.
        off = np.flatnonzero(sharp[a:b + 1]) if sharp[a:b + 1].any() else np.flatnonzero(np.abs(z[a:b + 1]) > SHIFT_LIMIT)
        a, b = a + int(off[0]), a + int(off[-1])
        peak = a + int(np.argmax(np.abs(z[a:b + 1])))
        events.append(Event("OUT_OF_RANGE" if sharp[a:b + 1].any() else "SHIFTED", int(rows[a]), int(rows[b]),
                            float(values[rows[peak]]), round(float(z[peak]), 1)))
    return events
