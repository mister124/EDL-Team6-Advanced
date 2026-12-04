"""Score paired, held-out cube-center measurements in base_link from a CSV."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean


FIELDS = ("sample_id", "location_id", "split", "height_group", "stamp_s", "frame_id",
          "ref_x_m", "ref_y_m", "ref_z_m", "ref_yaw_rad", "detected",
          "est_x_m", "est_y_m", "est_z_m", "est_yaw_rad")
ERRORS = ("abs_x_mm", "abs_y_mm", "xy_mm", "abs_z_mm", "abs_yaw_deg")


def finite(row, key):
    try:
        value = float(row[key])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{row['sample_id']}: {key} must be finite") from exc
    if not math.isfinite(value):
        raise ValueError(f"{row['sample_id']}: {key} must be finite")
    return value


def score(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or ()):
            raise ValueError("Missing measurement columns; see --template")
        records = list(reader)
    samples = set()
    splits = {}
    measured = {"floor": [], "raised": []}
    for r in records:
        sample, location, split = r["sample_id"], r["location_id"], r["split"]
        if not sample or sample in samples or not location or split not in ("calibration", "heldout"):
            raise ValueError("Use unique sample IDs, a location ID, and calibration or heldout")
        samples.add(sample)
        if splits.setdefault(location, split) != split:
            raise ValueError(f"Location {location} appears in both calibration and held-out records")
        if split == "calibration":
            continue
        group = r["height_group"]
        if group not in measured or r["frame_id"] != "base_link":
            raise ValueError(f"{sample}: use floor/raised and base_link")
        detected = (r["detected"] or "").strip().lower()
        if detected not in ("true", "false"):
            raise ValueError(f"{sample}: detected must be true or false")
        ref = [finite(r, key) for key in ("ref_x_m", "ref_y_m", "ref_z_m", "ref_yaw_rad")]
        row = {"sample_id": sample, "location_id": location, "stamp_s": finite(r, "stamp_s"),
               "detected": detected == "true"}
        if row["detected"]:
            x, y, z, yaw = [finite(r, key) for key in ("est_x_m", "est_y_m", "est_z_m", "est_yaw_rad")]
            dx, dy, dz = (1000 * (v - expected) for v, expected in zip((x, y, z), ref[:3]))
            yaw_diff = (math.degrees(yaw - ref[3]) + 45) % 90 - 45
            row.update(abs_x_mm=abs(dx), abs_y_mm=abs(dy), xy_mm=math.hypot(dx, dy),
                       abs_z_mm=abs(dz), abs_yaw_deg=abs(yaw_diff))
        measured[group].append(row)
    groups = {}
    for name, rows in measured.items():
        valid = [r for r in rows if r["detected"]]
        groups[name] = {"pairs": len(rows), "detected": len(valid),
                        "detection_rate": len(valid) / len(rows) if rows else None,
                        "mean_error": {k: mean(r[k] for r in valid) if valid else None for k in ERRORS},
                        "samples": rows}
    return {"frame": "base_link", "heldout_pairs": sum(len(v) for v in measured.values()),
            "excluded_calibration_rows": sum(r["split"] == "calibration" for r in records),
            "groups": groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="CSV with one row per timestamped sample")
    source.add_argument("--template", type=Path, help="Create a fresh, header-only measurement sheet")
    parser.add_argument("--output", type=Path, help="Save results to a new JSON file")
    args = parser.parse_args()
    if args.template:
        if args.output:
            parser.error("--output is used with --input")
        with args.template.open("x", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow(FIELDS)
        return
    result = json.dumps(score(args.input), indent=2, ensure_ascii=False, allow_nan=False)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(result + "\n")
    else:
        print(result)


if __name__ == "__main__":
    main()
