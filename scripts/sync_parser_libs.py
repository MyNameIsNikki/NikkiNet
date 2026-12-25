# -*- coding: utf-8 -*-
"""Sync shared parser libraries from the root app into parser-app/.

Usage:
    python scripts/sync_parser_libs.py --check   # report drift (exit 1 if any)
    python scripts/sync_parser_libs.py --apply   # copy newer root modules

Files synced: netparse.py, subs.py, webscan.py, singbox.py.
`vpn_parsers.py` is parser-app-only and is never touched.
"""
import argparse
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "parser-app")
FILES = ["netparse.py", "subs.py", "webscan.py", "singbox.py"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    drift = []
    for name in FILES:
        src = os.path.join(ROOT, name)
        dst = os.path.join(TARGET, name)
        if not os.path.isfile(dst):
            drift.append(name)
            print("missing in parser-app:", name)
            continue
        if not filecmp.cmp(src, dst, shallow=False):
            drift.append(name)
            print("differs:", name)
            if args.apply:
                shutil.copy2(src, dst)
                print("  -> copied", name)
    if args.check and drift:
        return 1
    if not drift:
        print("parser-app libraries are in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())
