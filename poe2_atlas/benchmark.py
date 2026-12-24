"""Run a paired discovery benchmark on the configured SQLite index."""
import json
import math
import platform
from statistics import median
from time import perf_counter_ns

from . import mechanics


TOPICS = ("Winter's Bite", "Elemental Focus", "Inescapable Cold", "Herald of Ice",
          "Blade of Night", "Dark Fortune", "Freeze", "Whisper of the Brotherhood")


def timed(topic):
    start = perf_counter_ns()
    result = mechanics.discover(topic)
    return result, (perf_counter_ns() - start) / 1e6


def benchmark():
    result, first = timed(TOPICS[0])
    samples = {"rebuild_dictionary": [], "cached": []}
    for topic in TOPICS * 5:
        mechanics._skill_slugs.cache_clear()
        reference, elapsed = timed(topic)
        samples["rebuild_dictionary"].append(elapsed)
        hit, elapsed = timed(topic)
        samples["cached"].append(elapsed)
        if reference != hit:
            raise RuntimeError("Cache changed graph results")
    report = dict(python=platform.python_version(), system=platform.system(),
                  version=result["version"], indexed=result["indexed"],
                  counts=result["counts"], first_ms=round(first, 2))
    for mode, times in samples.items():
        report[mode] = dict(n=len(times), median_ms=round(median(times), 2),
                            p95_ms=round(sorted(times)[math.ceil(.95 * len(times))-1], 2))
    return report


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
