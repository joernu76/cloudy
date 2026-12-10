#!/usr/bin/env python3
"""List backups on the backup disk that the rotation would drop. Deletes nothing.

Keeps per folder: every backup of the last 8 weeks, the first backup of each
month for 12 months, the first backup of each year forever. Entries without a
date in the name and latest-* are never listed.

Usage:  prune_list.py [BASE] > prune.txt      (summary goes to stderr)
        less prune.txt
        sudo xargs -d '\\n' rm -rf < prune.txt
"""
import datetime
import os
import re
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "/media/disk2"
FOLDERS = ["cloudy", "influxdb2", "mariadb", "paperless"]
WEEKS, MONTHS_DAYS = 8, 365
DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")

today = datetime.date.today()
for folder in FOLDERS:
    path = os.path.join(BASE, folder)
    items = []
    for name in os.listdir(path):
        match = DATE.search(name)
        if match and not name.startswith("latest"):
            items.append((datetime.date.fromisoformat(match[1]), name))
    items.sort()
    keep, months, years = set(), set(), set()
    for date, name in items:
        age = (today - date).days
        if age <= WEEKS * 7:
            keep.add(name)
        if age <= MONTHS_DAYS and (date.year, date.month) not in months:
            months.add((date.year, date.month))
            keep.add(name)
        if date.year not in years:
            years.add(date.year)
            keep.add(name)
    drop = [name for _, name in items if name not in keep]
    print(f"{folder}: keep {len(keep)}, drop {len(drop)}", file=sys.stderr)
    for name in drop:
        print(os.path.join(path, name))
