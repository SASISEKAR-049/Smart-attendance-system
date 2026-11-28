"""Summarize attendance across all days.

Usage:
    python report.py                 # print summary
    python report.py --out summary.csv
"""
import argparse
import csv
import json

import config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="write summary CSV here")
    args = ap.parse_args()

    names = {}
    if config.LABELS_FILE.exists():
        names = {int(k): v for k, v in json.loads(config.LABELS_FILE.read_text()).items()}

    days = sorted(config.ATTENDANCE_DIR.glob("*.csv"))
    if not days:
        raise SystemExit("No attendance files yet.")

    present = {pid: 0 for pid in names}
    for day in days:
        with open(day, newline="") as f:
            for row in csv.DictReader(f):
                pid = int(row["ID"])
                present[pid] = present.get(pid, 0) + 1
                names.setdefault(pid, row["Name"])

    total = len(days)
    rows = []
    print(f"{'ID':>6}  {'Name':<25} {'Present':>8} {'Total':>6} {'%':>6}")
    for pid in sorted(present):
        pct = 100 * present[pid] / total
        rows.append([pid, names[pid], present[pid], total, f"{pct:.1f}"])
        flag = "  <75%" if pct < 75 else ""
        print(f"{pid:>6}  {names[pid]:<25} {present[pid]:>8} {total:>6} {pct:>5.1f}%{flag}")

    if args.out:
        with open(args.out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ID", "Name", "DaysPresent", "TotalDays", "Percent"])
            w.writerows(rows)
        print(f"Saved {args.out}")


if __name__ == "__main__":
    main()
