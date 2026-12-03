#!/usr/bin/env python3
"""Паузы в голосе (ffmpeg silencedetect −35 dB, 0,05 с): python3 silences.py <mp3>"""
import os, re, subprocess, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
FF = os.path.join(REPO, "_bin", "ffmpeg")
err = subprocess.run([FF, "-hide_banner", "-nostats", "-i", sys.argv[1], "-af",
                      "silencedetect=noise=-35dB:d=0.05", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
s = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
e = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
for a, b in zip(s, e):
    print("%.3f-%.3f (%.2f)" % (a, b, b - a))
