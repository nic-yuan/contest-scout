#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""版本检查 / 打 tag。用法：--check | --tag | --bump patch|minor|major"""

import argparse
import io
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = os.path.join(ROOT, "VERSION")


def read_version():
    return io.open(VERSION, encoding="utf-8").read().strip()


def write_version(v):
    io.open(VERSION, "w", encoding="utf-8", newline="\n").write(v + "\n")


def run(cmd, check=True):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=check)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tag", action="store_true")
    ap.add_argument("--bump", choices=["patch", "minor", "major"])
    a = ap.parse_args()
    v = read_version()
    if a.check:
        print("VERSION", v)
        dirty = run(["git", "status", "--porcelain"]).stdout.strip()
        print("working tree", "dirty" if dirty else "clean")
        return 0
    if a.bump:
        parts = [int(x) for x in v.split(".")]
        if a.bump == "major":
            parts = [parts[0] + 1, 0, 0]
        elif a.bump == "minor":
            parts = [parts[0], parts[1] + 1, 0]
        else:
            parts = [parts[0], parts[1], parts[2] + 1]
        v = ".".join(map(str, parts))
        write_version(v)
        print("VERSION ->", v)
        return 0
    if a.tag:
        tag = "v" + v
        exists = run(["git", "tag", "-l", tag]).stdout.strip()
        if exists:
            print("tag exists:", tag)
            return 1
        dirty = run(["git", "status", "--porcelain"]).stdout.strip()
        if dirty:
            print("working tree dirty; commit first")
            return 1
        run(["git", "tag", "-a", tag, "-m", "release " + tag])
        print("tagged", tag)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
