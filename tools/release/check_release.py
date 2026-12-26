#!/usr/bin/env python3
"""Checks that nothing in the repository (or in built files) must not be made public.

    python3 tools/release/check_release.py [built file ...]     (every tracked file, then the files named: disks, zips)

Fails on Kickstart ROMs (by name, by their first bytes, or one inside a bigger file), private keys and access tokens,
and paths from somebody's own computer. The Android debug key is allowed: it is public on purpose (docs/releasing.md).
"""
import gzip
import os
import re
import subprocess
import sys
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# A Kickstart ROM starts with its size word, then a JMP into itself at $F8xxxx or $FCxxxx, and names its maker.
CHECKS = [
    ("a Kickstart ROM", re.compile(rb"\x11(?:\x11|\x14|\x16)\x4e\xf9\x00[\xf8\xfc]")),
    ("Kickstart ROM text", re.compile(rb"(?:exec|kick) \d\d\.\d+ \(\d+\.\d+\.\d+\)|AMIROMTYPE1|AMIGA ROM Operating System")),
    # with key data after the header: the Godot engine has the bare header in it, to read keys with
    ("a private key", re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:\\n|\s)+(?:[\w-]+: [^\n]*\s+)*[A-Za-z0-9+/=]{40}")),
    ("an access token", re.compile(rb"\b(?:gh[opsu]_[A-Za-z0-9]{30}|github_pat_\w{30}|sk-ant-[\w-]{20}|AKIA[0-9A-Z]{16}|sk_[0-9a-f]{40})")),
]
PATHS = ("a path on somebody's computer", re.compile(rb"/Users/\w+/|/home/(?!runner\b)\w+/|[A-Z]:\\Users\\"))
TEXT = (".md", ".txt", ".py", ".sh", ".gd", ".c", ".h", ".S", ".json", ".yml", ".html", ".cfg", ".godot", ".tmj", "Makefile")


def check(name, data):
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            pass
    found = [what for what, pattern in CHECKS if pattern.search(data)]
    if name.lower().endswith((".rom", ".key", ".pem")) or re.search(r"(?i)(^|/)kick[^/]*\.(rom|bin)$", name):
        found.append("a file type that must not be here")
    if name.endswith(TEXT) and PATHS[1].search(data):
        found.append(PATHS[0])
    return [f"{name}: {what}" for what in found]


def main():
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    bad, n = [], 0
    for name in filter(None, names):
        path = os.path.join(ROOT, name)
        if name == "tools/release/check_release.py" or not os.path.isfile(path):
            continue
        bad += check(name, open(path, "rb").read())
        n += 1
    for path in sys.argv[1:]:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                for i in z.namelist():
                    bad += check(f"{path}/{i}", z.read(i))
        bad += check(path, open(path, "rb").read())
        n += 1
    print("\n".join(bad) if bad else f"{n} files checked, nothing that must stay private")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
