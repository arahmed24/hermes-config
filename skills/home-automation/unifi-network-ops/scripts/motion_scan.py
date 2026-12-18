#!/usr/bin/env python3
"""Small-object motion scan for Protect substream/main-stream clips.

MOG2 background subtraction -> small-contour centroids written to detections.csv,
with a per-minute summary on stdout. Use the cheap substream clip for discovery,
then re-run on a short main-stream clip around candidate buckets.

Requires OpenCV (cv2). On the Mac mini use /usr/bin/python3 (has cv2); verify import first.

Usage:
  motion_scan.py <video.mp4> <outdir> [--min-area 8] [--max-area 800] [--step 1]
Columns: t_sec,cx,cy,w,h,area  (coordinates are in the clip's own pixel space)
"""
import argparse, csv, os, sys
from collections import defaultdict

import cv2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("outdir")
    ap.add_argument("--min-area", type=float, default=8)
    ap.add_argument("--max-area", type=float, default=800)
    ap.add_argument("--step", type=int, default=1, help="process every Nth frame")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"cannot open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    bg = cv2.createBackgroundSubtractorMOG2(history=60, varThreshold=25, detectShadows=False)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    os.makedirs(args.outdir, exist_ok=True)
    rows = []
    per_min = defaultdict(lambda: [0, 0, None])  # hits, max_area, bbox
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % args.step:
            idx += 1
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mask = bg.apply(gray)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        t = idx / fps
        minute = int(t // 60)
        for c in contours:
            area = cv2.contourArea(c)
            if not (args.min_area <= area <= args.max_area):
                continue
            x, y, w, h = cv2.boundingRect(c)
            if w > 200 or h > 200:  # frame-wide change, not a small target
                continue
            m = cv2.moments(c)
            if m["m00"] == 0:
                continue
            cx, cy = m["m10"] / m["m00"], m["m01"] / m["m00"]
            rows.append((round(t, 2), round(cx, 1), round(cy, 1), w, h, round(area, 1)))
            pm = per_min[minute]
            pm[0] += 1
            if area > pm[1]:
                pm[1] = int(area)
                pm[2] = (x, y, w, h)
        idx += 1
    cap.release()
    with open(os.path.join(args.outdir, "detections.csv"), "w", newline="") as f:
        wcsv = csv.writer(f)
        wcsv.writerow(["t_sec", "cx", "cy", "w", "h", "area"])
        wcsv.writerows(rows)
    for minute in sorted(per_min):
        hits, amax, bbox = per_min[minute]
        if hits:
            print(f"minute {minute:4d} hits={hits:5d} max_area={amax} bbox={bbox}")
    print(f"total detections: {len(rows)} -> {os.path.join(args.outdir, 'detections.csv')}")
    print("Next: require net centroid displacement over seconds (static clusters = flicker);")
    print("count detections per image region (floor/counter/doorway) before claiming a path.")


if __name__ == "__main__":
    main()
