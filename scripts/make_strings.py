#!/usr/bin/env python3
"""Build strings/<video>/<lang>.json from strings/<video>/ms.json and i18n/<lang>.json.

i18n/ms_source.json numbers every unique Malay string; i18n/<lang>.json maps the same
numbers to the translation. Usage: python3 scripts/make_strings.py en zh bn ne hi my
"""
import glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = json.load(open(f"{ROOT}/i18n/ms_source.json"))
key = {v: k for k, v in src.items()}
for lang in sys.argv[1:]:
    tr = json.load(open(f"{ROOT}/i18n/{lang}.json"))
    missing = [k for k in src if not tr.get(k)]
    if missing:
        raise SystemExit(f"{lang}: missing {missing}")
    T = lambda s: tr[key[s]]
    for f in sorted(glob.glob(f"{ROOT}/strings/*/ms.json")):
        S = json.load(open(f))
        out = {"lang": lang, "why_label": T(S["why_label"]), "end_label": T(S["end_label"]), "end_title": T(S["end_title"]),
               "pills": [{"tag": T(p["tag"]), "text": T(p["text"])} for p in S["pills"]],
               "freezes": [{k: T(z[k]) for k in ("title", "a_label", "a", "b_label", "b", "why")} for z in S["freezes"]],
               "end_points": [T(e) for e in S["end_points"]]}
        json.dump(out, open(f.replace("/ms.json", f"/{lang}.json"), "w"), ensure_ascii=False, indent=2)
    print(lang, "ok")
