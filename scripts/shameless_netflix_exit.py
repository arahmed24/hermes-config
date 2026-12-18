#!/usr/bin/env python3
# One-shot reminder: Shameless leaves Netflix on Oct 11, 2026.
# Fires Sep 28 (two-week head's up) and Oct 10 (day before).
import datetime

today = datetime.date.today()
if today.month == 9 and today.day <= 30:
    msg = ("Shameless leaves Netflix on October 11 - two weeks away. "
           "Binge pace to finish all 11 seasons by then: about 5 episodes/day "
           "(roughly one season every 2-3 days). Prime Video still has the "
           "whole series included, so it's a fallback, not a blocker.")
else:
    msg = ("LAST DAY: Shameless leaves Netflix tomorrow (Oct 11). If there's "
           "any season left to watch, do it tonight. After tomorrow, all 11 "
           "seasons move to Prime Video only (included with Prime).")

print(msg)
