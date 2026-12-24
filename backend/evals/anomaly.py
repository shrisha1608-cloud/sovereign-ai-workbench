"""Scores the anomaly detector on labelled synthetic sensor data:  python -m evals.anomaly

Each case is a healthy recording for the baseline and a later recording with known
faults. The seeds used for tuning and for the reported score are different. The data
is simulated, so this shows that the method works, not how well it fits your sensors.
"""
import sys

import numpy as np

from app.services.anomaly import find_anomalies, make_baseline

LENGTH = 1000
FAULTS = ("step", "drift", "burst", "drop")

def noise(rng, n: int, memory: float) -> np.ndarray:
    """Noise whose neighbouring values are related, as in real sensors. Standard deviation 1."""
    out = np.empty(n)
    out[0] = rng.normal()
    for i, e in enumerate(rng.normal(scale=np.sqrt(1 - memory ** 2), size=n - 1), start=1):
        out[i] = memory * out[i - 1] + e
    return out

def make_case(seed: int) -> tuple:
    """Return (healthy recording, later recording, [(kind, start, end)])."""
    rng = np.random.default_rng(seed)
    level, scale, memory = rng.uniform(20, 200), rng.uniform(0.5, 5), rng.uniform(0, 0.6)
    healthy, later = noise(rng, LENGTH, memory), noise(rng, LENGTH, memory)
    later[rng.choice(LENGTH, 4, replace=False)] += rng.choice([-8, 8], 4)  # single bad readings are not faults
    labels = []
    if seed % 4:  # every fourth recording is healthy throughout
        kind = FAULTS[seed // 4 % 4]
        start, length = int(rng.integers(150, 600)), int(rng.integers(60, 250))
        part = slice(start, start + length)
        if kind == "step":
            later[part] += rng.uniform(3, 6)
        elif kind == "drift":
            later[part] += np.linspace(0, rng.uniform(4, 8), length)
        elif kind == "burst":
            part = slice(start, start + 8)
            later[part] += rng.uniform(7, 12)
        else:
            later[part] -= rng.uniform(3, 6)
        labels.append((kind, part.start, part.stop - 1))
    return level + scale * healthy, level + scale * later, labels

def score(seeds) -> dict:
    found, alarms, false_alarms, faults, healthy_hours = {k: [0, 0] for k in FAULTS}, 0, 0, 0, 0
    clean_with_alarm = clean = 0
    for seed in seeds:
        healthy, later, labels = make_case(seed)
        events = find_anomalies(later, make_baseline(healthy))
        hits = [any(e.start <= end and e.end >= start for _, start, end in labels) for e in events]
        alarms += len(events)
        false_alarms += hits.count(False)
        if not labels:
            clean += 1
            clean_with_alarm += bool(events)
        for kind, start, end in labels:
            found[kind][1] += 1
            found[kind][0] += any(e.start <= end and e.end >= start for e in events)
    caught, total = sum(f[0] for f in found.values()), sum(f[1] for f in found.values())
    return {"faults": total, "recall": caught / total, "precision": (alarms - false_alarms) / alarms if alarms else 1,
            "clean recordings": clean, "clean recordings with a false alarm": clean_with_alarm,
            "recall by kind": {k: f"{a}/{b}" for k, (a, b) in found.items()}}

TUNING_SEEDS, TEST_SEEDS = range(0, 400), range(10_000, 10_400)

if __name__ == "__main__":
    for name, seeds in (("tuning seeds", TUNING_SEEDS), ("held-out seeds", TEST_SEEDS)):
        result = score(seeds)
        print(f"{name}:")
        for key, value in result.items():
            print(f"  {key:38} {f'{value:.3f}' if isinstance(value, float) else value}")
    sys.exit(0)
