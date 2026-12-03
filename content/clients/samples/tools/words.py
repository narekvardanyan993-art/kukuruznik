#!/usr/bin/env python3
"""Слова голоса с секундами: python3 words.py content/vo/<имя>-words.json"""
import json, sys
d = json.load(open(sys.argv[1]))
for w in d["words"]:
    print("%-22s %.2f-%.2f" % (w.get("w") or w.get("word"), w.get("start", 0), w.get("end", 0)))
