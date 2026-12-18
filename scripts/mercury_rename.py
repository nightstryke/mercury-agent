#!/usr/bin/env python3
"""Rename Hermes Agent -> Mercury Agent in a tree (contents and paths). Idempotent.

Protected (left as-is): URLs, anything naming nousresearch, Nous Hermes models
(hermes-4, Hermes 4, nous_hermes), and the LICENSE body. Anything protected is
upstream identity we must not re-point.

Usage: mercury_rename.py [--root DIR] [--dry-run] [--post-only]
  --post-only  only add the fork notice to README.md / LICENSE
"""
import argparse
import os
import re
import sys

PROTECTED = re.compile(
    r"(?i:https?://\S*|git@github\.com:\S*|github:\S*"  # URLs / git remotes
    r"|[\w./@:-]*nousresearch[\w./@:-]*"  # org, bundle ids, npm scope, docker images
    r"|nous[-_ ]hermes"  # Nous Hermes models
    r"|hermes[-_ ]?\d"  # hermes-4, Hermes 4, hermes5, ...
    r"|hermes\[-_ \]\?\["  # regex source matching the above
    r"|hermesagent\.com|\[Hermes Agent\])"  # bare domain, fork-notice link text
)
TOKEN = re.compile(PROTECTED.pattern + r"|(hermes)", re.IGNORECASE)
CASES = {"hermes": "mercury", "Hermes": "Mercury", "HERMES": "MERCURY"}

README_NOTICE = (
    "> **Mercury Agent** was created by **NightStryke**, based on [Hermes Agent](https://github.com/NousResearch/hermes-agent) "
    "by Nous Research (MIT).\n"
    "> It adds **multi-user support**: several people share one install, each with an isolated agent home\n"
    "> (memory, sessions, skills, personality) while model settings and provider keys stay shared.\n"
    "> See [`apps/docs/content/en/user-guide/features/multi-user.md`](apps/docs/content/en/user-guide/features/multi-user.md)\n"
    "> and `mercury users --help`. Links below that still point at Nous Research's sites (docs, installer, Portal)\n"
    "> describe the upstream project and have not been re-hosted for Mercury.\n\n"
)
LICENSE_LINE = "Copyright (c) 2026 NightStryke (Mercury Agent: multi-user support and modifications)\n"
SKIP_DIRS = {".git", "node_modules", ".venv"}
SELF = os.path.basename(__file__)
SKIP_FILES = {"LICENSE", SELF}


def sub(text: str) -> str:
    def f(m):
        h = m.group(m.lastindex) if m.lastindex else None
        if h is None:
            return m.group(0)  # protected
        return CASES.get(h, "mercury" if h.islower() else "Mercury")
    return TOKEN.sub(f, text)


def rewrite_contents(path, dry):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        if b"\0" in raw[:8192]:
            return False
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    new = sub(text)
    if new == text:
        return False
    if not dry:
        with open(path, "wb") as fh:
            fh.write(new.encode("utf-8"))
    return True


def post(root, dry):
    readme = os.path.join(root, "README.md")
    if os.path.exists(readme):
        t = open(readme, encoding="utf-8-sig").read()
        if "based on [Hermes Agent]" not in t and not dry:
            open(readme, "w", encoding="utf-8", newline="").write(README_NOTICE + t)
    lic = os.path.join(root, "LICENSE")
    if os.path.exists(lic):
        t = open(lic, encoding="utf-8-sig").read()
        if "NightStryke" not in t and not dry:
            head, sep, rest = t.partition("Nous Research\n")
            if sep:
                open(lic, "w", encoding="utf-8", newline="").write(head + sep + LICENSE_LINE + rest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--post-only", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    files = paths = 0
    if not a.post_only:
        for d, dirs, names in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for n in names:
                if n != SELF and not (n == "LICENSE" and d == root):
                    files += rewrite_contents(os.path.join(d, n), a.dry_run)
        # paths, deepest first so parents rename after children
        for d, dirs, names in os.walk(root, topdown=False):
            if any(p in SKIP_DIRS for p in os.path.relpath(d, root).split(os.sep)):
                continue
            for n in dirs + names:
                new = sub(n)
                if new != n and n not in SKIP_FILES:
                    paths += 1
                    if not a.dry_run:
                        os.rename(os.path.join(d, n), os.path.join(d, new))
    post(root, a.dry_run)
    print(f"contents changed: {files}, paths renamed: {paths}{' (dry run)' if a.dry_run else ''}")


if __name__ == "__main__":
    sys.exit(main())
