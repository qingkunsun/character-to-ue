"""Evaluate one uninterrupted local-space contact, in cm."""
import argparse
import csv
import json
import math
import sys


def check(path, drift, gap):
    if not all(math.isfinite(n) and n >= 0 for n in (drift, gap)):
        raise ValueError("limits must be finite and non-negative")
    first = previous = None
    peak_move = peak_gap = (-1, None)
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            frame = int(row["frame"])
            point = tuple(float(row[k]) for k in "xyz")
            if not all(map(math.isfinite, point)):
                raise ValueError("non-finite coordinates")
            if previous is not None and frame != previous + 1:
                raise ValueError("non-consecutive frames")
            if first is None:
                first, start = point, frame
            previous = frame
            for_move = math.dist(first, point)
            distance = math.hypot(*point)
            if not math.isfinite(for_move + distance):
                raise ValueError("coordinate overflow")
            if for_move > peak_move[0]:
                peak_move = (for_move, frame)
            if distance > peak_gap[0]:
                peak_gap = (distance, frame)
    if first is None or start == previous:
        raise ValueError("need at least two frames")
    return dict(start=start, end=previous, drift_cm=peak_move[0],
                drift_frame=peak_move[1], gap_cm=peak_gap[0], gap_frame=peak_gap[1],
                within_limits=peak_move[0] <= drift and peak_gap[0] <= gap)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv")
    cli.add_argument("--max-drift", type=float, required=True)
    cli.add_argument("--max-gap", type=float, required=True)
    args = cli.parse_args()
    try:
        result = check(args.csv, args.max_drift, args.max_gap)
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as error:
        cli.error(str(error))
    print(json.dumps(result))
    sys.exit(0 if result["within_limits"] else 1)
