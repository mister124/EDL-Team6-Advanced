"""Report gaps between fresh camera measurements on one acquisition or playback clock."""

import math


def observation_gaps(times, valid, end, threshold=.25):
    times, valid = list(times), list(valid)
    if (not times or len(times) != len(valid) or not all(math.isfinite(t) for t in [*times, end])
            or any(b <= a for a, b in zip(times, times[1:])) or end < times[-1] or threshold <= 0):
        raise ValueError("Expected ordered frame times, matching validity and a finite observation window")
    received = [t for t, available in zip(times, valid) if available]
    # Split at every fresh observation. A consumer can encounter a large gap
    # even when the recorder omitted every frame during the outage.
    boundaries = [times[0], *received, end]
    rows = [{"start_s": round(a, 9), "end_s": round(b, 9), "duration_s": round(b-a, 9)}
            for a, b in zip(boundaries, boundaries[1:]) if b > a]
    return {"intervals_ge_250ms": [r for r in rows if r["duration_s"] >= threshold],
            "longest_s": max((r["duration_s"] for r in rows), default=0.),
            "leading_missing": not valid[0], "trailing_missing": not valid[-1]}
