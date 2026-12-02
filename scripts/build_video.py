#!/usr/bin/env python3
"""Build a safety-training explainer from a source video.

Usage: python3 scripts/build_video.py IMG_8234 ms

Reads plans/<video>.json (times, boxes, colours) and strings/<video>/<lang>.json
(all on-screen text). Writes output/<video>_<lang>.mp4.
Source videos are looked up in $SRC_DIR (default: source_videos/ in the repo).
Layout, timing and encoding follow build.py in the repo root.
"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1920, 1080
FD = "/usr/share/fonts/opentype/inter/"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SYMBOLS = {"check": "✓", "cross": "✗", "bang": "!", None: None}

BG = (246, 245, 242); INK = (17, 17, 20); GRAY = (110, 110, 118); LINE = (220, 218, 213)
DARK = (60, 60, 68)
COL = {"red": (229, 72, 77), "green": (48, 164, 108), "blue": (62, 99, 221), "amber": (232, 155, 20)}

# Fonts per script. Latin uses Inter; other scripts are filled in when those languages are built.
FONTS = {"latin": {w: FD + f"Inter-{w}.otf" for w in ("Regular", "Medium", "SemiBold", "Bold")}}
SCRIPT = {}  # lang -> script key for the Pillow path; default latin
# Languages whose text is laid out by headless Chromium (scripts/render_text.js):
# real shaping, font fallback for mixed Latin terms, and proper line breaking.
HTML_LANGS = {"zh": ("zh-Hans", ["Noto Sans CJK SC"]), "bn": ("bn", ["Noto Sans Bengali"]),
              "ne": ("ne", ["Noto Sans Devanagari"]), "hi": ("hi", ["Noto Sans Devanagari"]),
              "my": ("my", ["Noto Sans Myanmar"])}
# Burmese stacks tall glyphs: more line height and a smaller, lower title.
HTML_TUNE = {"my": {"lh": 1.62, "title_size": 52, "title_dy": 8}}


def tint(c, a=0.14):
    return tuple(int(255 * (1 - a) + v * a) for v in c)


class Typo:
    def __init__(self, lang):
        self.fonts = FONTS[SCRIPT.get(lang, "latin")]
        self.nospace = lang in ("zh", "my")
        self.cache = {}

    def F(self, s, w="Regular"):
        k = (s, w)
        if k not in self.cache:
            self.cache[k] = ImageFont.truetype(self.fonts[w], s)
        return self.cache[k]

    def wrap(self, d, text, f, maxw):
        units = list(text) if self.nospace else text.split()
        sep = "" if self.nospace else " "
        lines, cur = [], ""
        for u in units:
            t = (cur + sep + u) if cur else u
            if d.textlength(t, font=f) <= maxw:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = u
        if cur:
            lines.append(cur)
        return lines

    def fit(self, d, text, size, w, maxw, max_lines, min_size=30, lh=1.39):
        """Largest size <= size where text wraps into max_lines within maxw."""
        s = size
        while True:
            f = self.F(s, w)
            lines = self.wrap(d, text, f, maxw)
            if (len(lines) <= max_lines and all(d.textlength(l, font=f) <= maxw for l in lines)) or s <= min_size:
                return f, lines, int(s * lh)
            s -= 1


def pill(T, d, x, y, color, label, sym=None):
    f = T.F(28, "Bold"); tw = d.textlength(label, font=f)
    pad = 26; sw = 44 if sym else 0
    w = int(tw + pad * 2 + sw); h = 62
    d.rounded_rectangle((x, y, x + w, y + h), radius=31, fill=tint(color))
    cx = x + pad
    if sym:
        d.ellipse((cx, y + 13, cx + 36, y + 49), fill=color)
        d.text((cx + 18, y + 31), sym, font=ImageFont.truetype(SYM, 22), fill="white", anchor="mm")
        cx += sw
    else:
        d.ellipse((cx, y + 23, cx + 16, y + 39), fill=color)
        cx += 30
    d.text((cx, y + 32), label, font=f, fill=color, anchor="lm")
    return h


def block(T, d, x, y, w, color, label, sym, body, max_lines):
    ph = pill(T, d, x, y, color, label, sym)
    f, lines, lh = T.fit(d, body, 36, "Regular", w, max_lines)
    yy = y + ph + 22
    for ln in lines:
        d.text((x, yy), ln, font=f, fill=INK); yy += lh
    return yy


def shadow(im, box, r=28, blur=26, off=12, alpha=60):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    x0, y0, x1, y1 = box
    d.rounded_rectangle((x0, y0 + off, x1, y1 + off), radius=r, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    im.alpha_composite(sh)


def freeze_card(T, S, src_png, out_png, idx, total, fz, txt, overlay=None):
    src = Image.open(src_png).convert("RGB").resize((W, H), Image.LANCZOS)
    im = Image.new("RGBA", (W, H), BG + (255,)); d = ImageDraw.Draw(im)
    if not overlay:
        d.text((90, 92), f"{idx:02d} / {total:02d}", font=T.F(26, "SemiBold"), fill=GRAY, anchor="lm")
        tf, tl, _ = T.fit(d, txt["title"], 62, "Bold", 1060, 1, min_size=44)
        d.text((90, 150), tl[0], font=tf, fill=INK, anchor="lm")
    fw, fh = 1060, 596; fx, fy = 90, 214; s = fw / W
    small = src.resize((fw, fh), Image.LANCZOS)
    box = fz.get("box")
    if box:
        b = [int(v * s) for v in box]
        dim = ImageEnhance.Brightness(small).enhance(0.38)
        dim.paste(small.crop(tuple(b)), (b[0], b[1])); small = dim
    shadow(im, (fx, fy, fx + fw, fy + fh))
    mask = Image.new("L", (fw, fh), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, fw, fh), radius=28, fill=255)
    im.paste(small, (fx, fy), mask)
    d = ImageDraw.Draw(im)
    if box:
        # ring sits just outside the box but is kept inside the frame (3.5px = half the stroke)
        x0 = max(fx + 4, fx + int(box[0] * s) - 6); y0 = max(fy + 4, fy + int(box[1] * s) - 6)
        x1 = min(fx + fw - 4, fx + int(box[2] * s) + 6); y1 = min(fy + fh - 4, fy + int(box[3] * s) + 6)
        d.rounded_rectangle((x0, y0, x1, y1), radius=16, outline=COL[fz["ring"]], width=7)
    if overlay:
        d.line((90, 858, 90, 1000), fill=COL["amber"], width=6)
        for i in range(total):
            cx = 1260 + i * 34; cy = 1000
            d.ellipse((cx, cy, cx + 16, cy + 16), fill=INK if i + 1 == idx else LINE)
        im.alpha_composite(Image.open(overlay).convert("RGBA"))
        im.convert("RGB").save(out_png)
        return
    # right column
    x = 1260; w = 570
    ac, asym = fz["a"]; bc, bsym = fz["b"]
    y = block(T, d, x, 214, w, COL[ac], txt["a_label"], SYMBOLS[asym], txt["a"], 4)
    ly = max(y + 34, 520)
    d.line((x, ly, x + w, ly), fill=LINE, width=2)
    yb = block(T, d, x, ly + 34, w, COL[bc], txt["b_label"], SYMBOLS[bsym], txt["b"], 4)
    # bottom of block B must clear the progress dots (y=1000)
    if yb > 975:
        raise SystemExit(f"overflow: freeze {idx} right column ends at y={yb}")
    # why
    d.line((90, 858, 90, 1000), fill=COL["amber"], width=6)
    d.text((124, 874), S["why_label"], font=T.F(24, "Bold"), fill=COL["amber"], anchor="lm")
    f, lines, lh = T.fit(d, txt["why"], 33, "Regular", 1030, 3, min_size=28)
    yy = 900
    for ln in lines:
        d.text((124, yy), ln, font=f, fill=DARK); yy += lh
    for i in range(total):
        cx = 1260 + i * 34; cy = 1000
        d.ellipse((cx, cy, cx + 16, cy + 16), fill=INK if i + 1 == idx else LINE)
    im.convert("RGB").save(out_png)


def banner(T, out_png, tag, color, text):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tf = T.F(30, "Bold"); xf = T.F(40, "SemiBold")
    d0 = ImageDraw.Draw(im)
    tw = d0.textlength(tag, font=tf); xw = d0.textlength(text, font=xf)
    w = int(34 + 22 + 18 + tw + 26 + xw + 44); h = 96; x = 70; y = H - 70 - h
    if x + w > W - 70:
        raise SystemExit(f"overflow: pill '{text}' is {w}px wide")
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x, y + 8, x + w, y + h + 8), radius=48, fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(16)); im.alpha_composite(sh)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((x, y, x + w, y + h), radius=48, fill=(255, 255, 255, 235))
    cx = x + 34; d.ellipse((cx, y + h / 2 - 11, cx + 22, y + h / 2 + 11), fill=color + (255,))
    d.text((cx + 22 + 18, y + h / 2), tag, font=tf, fill=color + (255,), anchor="lm")
    d.text((cx + 22 + 18 + tw + 26, y + h / 2), text, font=xf, fill=INK + (255,), anchor="lm")
    im.save(out_png)


def endcard(T, S, plan, out_png):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((150, 150), S["end_label"], font=T.F(30, "SemiBold"), fill=GRAY, anchor="lm")
    tf, tl, _ = T.fit(d, S["end_title"], 84, "Bold", 1620, 1, min_size=56)
    d.text((150, 230), tl[0], font=tf, fill=INK, anchor="lm")
    y = 360
    for i, (t, c) in enumerate(zip(S["end_points"], plan["end_colors"]), 1):
        d.text((150, y + 40), f"{i:02d}", font=T.F(54, "Bold"), fill=COL[c], anchor="lm")
        f, lines, _ = T.fit(d, t, 44, "Medium", 1480, 1, min_size=30)
        d.text((290, y + 40), lines[0], font=f, fill=INK, anchor="lm")
        d.line((150, y + 98, 1770, y + 98), fill=LINE, width=2)
        y += 120
    im.save(out_png)


def run(c):
    subprocess.run(c, check=True)


def enc():
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]


def main(name, lang):
    plan = json.load(open(f"{ROOT}/plans/{name}.json"))
    S = json.load(open(f"{ROOT}/strings/{name}/{lang}.json"))
    T = Typo(lang)
    src_dir = os.environ.get("SRC_DIR", f"{ROOT}/source_videos")
    vid = f"{src_dir}/{plan['video']}"
    WD = os.environ.get("WORK_DIR", f"{ROOT}/work") + f"/{name}/{lang}"
    os.makedirs(WD, exist_ok=True); os.makedirs(f"{ROOT}/output", exist_ok=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", vid]).decode())
    segs = plan["segments"]
    total = sum(1 for s in segs if s["freeze"])
    html = lang in HTML_LANGS
    if html:
        hl, fonts = HTML_LANGS[lang]
        fzs = [s["freeze"] for s in segs if s["freeze"]]
        job = {"lang": hl, "fonts": fonts, "why_label": S["why_label"], **HTML_TUNE.get(lang, {}),
               "cards": [{"file": f"{WD}/ov{k}.png", "idx": k, "total": total, "title": t["title"], "why": t["why"],
                          "a": {"color": f["a"][0], "sym": f["a"][1], "label": t["a_label"], "body": t["a"]},
                          "b": {"color": f["b"][0], "sym": f["b"][1], "label": t["b_label"], "body": t["b"]}}
                         for k, (f, t) in enumerate(zip(fzs, S["freezes"]), 1)],
               "banners": [{"file": f"{WD}/ban_{i}.png", "tag": p["tag"], "color": sg["pill"], "text": p["text"]}
                           for i, (sg, p) in enumerate(zip(segs, S["pills"]))],
               "end": {"file": f"{WD}/card_end.png", "label": S["end_label"], "title": S["end_title"],
                       "items": [{"color": c, "text": t} for c, t in zip(plan["end_colors"], S["end_points"])]}}
        json.dump(job, open(f"{WD}/job.json", "w"), ensure_ascii=False)
        run(["node", f"{ROOT}/scripts/render_text.js", f"{WD}/job.json"])
    files = []; k = 0; XF = 0.45
    L = lambda t, p: ["-loop", "1", "-framerate", "30", "-t", str(t), "-i", p]
    for i, sg in enumerate(segs):
        s = sg["start"]; e = sg["end"] if sg["end"] is not None else dur
        p = S["pills"][i]
        if not html:
            banner(T, f"{WD}/ban_{i}.png", p["tag"], COL[sg["pill"]], p["text"])
        out = f"{WD}/p{i}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(s), "-t", str(e - s), "-i", vid, "-i", f"{WD}/ban_{i}.png",
             "-filter_complex", "[0:v]fps=30,scale=1920:1080,format=yuva420p[a];[a][1:v]overlay=0:0,format=yuv420p[v]",
             "-map", "[v]", "-map", "0:a:0"] + enc() + [out])
        files.append(out)
        fz = sg["freeze"]
        if fz:
            k += 1
            fr = f"{WD}/f{k}.png"
            run(["ffmpeg", "-v", "error", "-y", "-ss", str(e), "-i", vid, "-frames:v", "1", "-vf", "scale=1920:1080", fr])
            card = f"{WD}/card{k}.png"
            freeze_card(T, S, fr, card, k, total, fz, S["freezes"][k - 1], f"{WD}/ov{k}.png" if html else None)
            fo = f"{WD}/z{k}.mp4"; d = fz["dur"]
            run(["ffmpeg", "-v", "error", "-y"] + L(XF, fr) + L(d, card) + L(XF, fr) +
                ["-f", "lavfi", "-t", str(d), "-i", "anullsrc=r=48000:cl=stereo",
                 "-filter_complex",
                 f"[0:v]scale=1920:1080,format=yuv420p[a];[1:v]scale=1920:1080,format=yuv420p[b];"
                 f"[2:v]scale=1920:1080,format=yuv420p[c];[a][b]xfade=transition=fade:duration={XF}:offset=0[x];"
                 f"[x][c]xfade=transition=fade:duration={XF}:offset={d - XF}[v]",
                 "-map", "[v]", "-map", "3:a", "-t", str(d)] + enc() + [fo])
            files.append(fo)
    if not html:
        endcard(T, S, plan, f"{WD}/card_end.png")
    fo = f"{WD}/z_end.mp4"
    run(["ffmpeg", "-v", "error", "-y"] + L(6, f"{WD}/card_end.png") +
        ["-f", "lavfi", "-t", "6", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v", "-map", "1:a", "-t", "6"] + enc() + [fo])
    files.append(fo)
    open(f"{WD}/list.txt", "w").write("".join(f"file '{f}'\n" for f in files))
    out = f"{ROOT}/output/{name}_{lang}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{WD}/list.txt",
         "-c", "copy", "-movflags", "+faststart", out])
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
