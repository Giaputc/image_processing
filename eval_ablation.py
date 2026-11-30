import os
os.environ.setdefault("MPLBACKEND", "Agg")
import contextlib, difflib, io, json, re, unicodedata, warnings
import cv2, easyocr, numpy as np, pandas as pd, pytesseract
from PIL import Image
from wordfreq import zipf_frequency
warnings.filterwarnings("ignore")
ROOT = "/home/phamvangiap/Projects/image-processing"
NB_PATH = os.path.join(ROOT, "ocr_colab_fixed.ipynb")
DATA_DIR = os.path.join(ROOT, "data")
SIM_TH = 0.25
nb = json.load(open(NB_PATH, encoding="utf-8"))
ns = {"display": lambda x: None, "re": re, "io": io, "pytesseract": pytesseract}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile("".join(nb["cells"][1]["source"]), "<cell1>", "exec"), ns)
ns["img"] = Image.open(os.path.join(DATA_DIR, "1.jpg")).convert("RGB")
with contextlib.redirect_stdout(io.StringIO()):
    for ci in (5, 9):
        exec(compile("".join(nb["cells"][ci]["source"]), f"<cell{ci}>", "exec"), ns)
s12 = "".join(nb["cells"][12]["source"])
s12 = s12[s12.index("# ==========================================\n# 2. CẤU HÌNH"):s12.index("# ==========================================\n# 7. CHẠY OCR")]
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(s12, "<cell12>", "exec"), ns)
ns["SHOW_IMAGES"] = False

def norm(s): return " ".join(unicodedata.normalize("NFC", str(s)).split())
def tokens(s): return re.findall(r"[A-Za-zÀ-ỹ0-9']+", norm(s))
def is_valid(w): return zipf_frequency(w.lower(), "en") >= 1.5
STRIP_PUNCT_RE = re.compile(r"[,.:;]")
HYPHEN_BAD_RE = re.compile(r"(?<!\w)-|-(?!\w)")
ALLOWED_PUNCT = set("!?'\"")
FIXES = {
    r"\bMoming\b": "Morning", r"\bctass\b": "class", r"\bsiilts\b": "skills",
    r"\bWeking\b": "Writing", r"\bComrve\b": "Course", r"\bCoureee\b": "Course",
    r"\bAcvert\b": "Advert",
}
def strip_punct(s): return STRIP_PUNCT_RE.sub(" ", str(s))
def clean_text(s):
    s = re.sub(r"[^\x00-\x7F]+", "", s)
    s = re.sub(r"[|\[\]\(\)\{\}\-\_\=\+\*\/\\~`^]", " ", s)
    return " ".join(s.split())
def post_process(text, fixes=True):
    text = re.sub(r"\b3?1?(9|10|8|7|6)\s*(AM|PM)\b", r"\1 \2", text, flags=re.IGNORECASE)
    text = re.sub(r"\ba1\s*(\d+)\s*(AM|PM)\b", r"at \1 \2", text, flags=re.IGNORECASE)
    text = re.sub(r"\ba1\b", "at", text, flags=re.IGNORECASE)
    text = re.sub(r"\b[Ll]e?\s*month\b", "1 month", text, flags=re.IGNORECASE)
    if fixes:
        for p, r in FIXES.items(): text = re.sub(p, r, text, flags=re.IGNORECASE)
    text = re.sub(r"(?<!\$)(\b\d{2,3}\.\d{2}\b)", r"$\1", text)
    return text
def garbage(s):
    s2 = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", " ", s)
    s2 = re.sub(r"https?://\S+|www\.\S+", " ", s2)
    s2 = strip_punct(s2)
    bad = [w for w in tokens(s2) if not is_valid(w)]
    for c in re.findall(r"[^\w\s'.]", s2, flags=re.UNICODE):
        if c != "-" and c not in ALLOWED_PUNCT: bad.append(c)
    bad += list(HYPHEN_BAD_RE.findall(s2))
    return len(bad), bad
def text_lines(s): return [norm(x) for x in s.splitlines() if norm(x)]
def wordset(s): return set(w.lower() for w in tokens(s))
def similarity(a, b):
    a, b = strip_punct(a), strip_punct(b)
    sa, sb = wordset(a), wordset(b)
    jac = len(sa & sb) / max(1, len(sa | sb))
    seq = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return 0.65 * jac + 0.35 * seq
def match_one_to_one(src, refs, threshold=SIM_TH):
    cand = []
    for i, s in enumerate(src):
        for j, r in enumerate(refs):
            sc = similarity(s, r)
            if sc >= threshold: cand.append((sc, i, j))
    cand.sort(reverse=True)
    assigned, used = {}, set()
    for sc, i, j in cand:
        if i in assigned or j in used: continue
        assigned[i] = (j, sc); used.add(j)
    return assigned
def intersect(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)
def rect_area(b): return max(0, b[2] - b[0]) * max(0, b[3] - b[1])

reader = easyocr.Reader(["en"], gpu=False, verbose=False)
def easyocr_line_items(im):
    det = reader.readtext(np.array(im), detail=1, paragraph=False)
    items = []
    for box, text, conf in det:
        text = norm(text)
        if not text: continue
        pts = np.asarray(box)
        items.append({"yc": float(pts[:, 1].mean()), "xmin": float(pts[:, 0].min()),
                      "xmax": float(pts[:, 0].max()), "ymin": float(pts[:, 1].min()),
                      "ymax": float(pts[:, 1].max()), "text": text})
    items.sort(key=lambda t: t["yc"])
    tol = max(12.0, 0.02 * im.height)
    lines, cur, cur_y = [], [], None
    for it in items:
        if cur_y is None or abs(it["yc"] - cur_y) <= tol:
            cur.append(it)
            cur_y = it["yc"] if cur_y is None else (cur_y * (len(cur) - 1) + it["yc"]) / len(cur)
        else:
            lines.append(cur); cur, cur_y = [it], it["yc"]
    if cur: lines.append(cur)
    out = []
    for line in lines:
        line.sort(key=lambda z: z["xmin"])
        text = norm(" ".join(z["text"] for z in line))
        bbox = (min(z["xmin"] for z in line), min(z["ymin"] for z in line),
                max(z["xmax"] for z in line), max(z["ymax"] for z in line))
        out.append((text, bbox))
    return out

paths = [os.path.join(DATA_DIR, n) for n in sorted(os.listdir(DATA_DIR)) if n.lower().endswith((".jpg", ".jpeg", ".png"))]
VARIANTS = ["current", "no_fixes", "no_post", "raw", "fair"]
pair_rows, diag_rows = [], []
per_image = {v: [] for v in VARIANTS}
totals = {v: dict(garbage_tess=0, garbage_algo=0, win_tess=0, win_algo=0, tie=0,
                  matched=0, unmatched=0, sim_t=0.0, sim_a=0.0) for v in VARIANTS}

for path in paths:
    name = os.path.basename(path)
    im = Image.open(path).convert("RGB")
    e_items = easyocr_line_items(im)
    e_lines = [x[0] for x in e_items]
    e_boxes = [x[1] for x in e_items]

    g = ns["to_gray"](im)
    inv = ns["detect_polarity"](g)
    og = cv2.bitwise_not(g) if inv else g
    full = cv2.copyMakeBorder(og, 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
    full = cv2.resize(full, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    s_tess = pytesseract.image_to_string(full, lang="eng", config="--oem 1 --psm 6")
    t_lines = text_lines(s_tess)
    t_lines_fair = text_lines("\n".join(post_process(clean_text(x), True) for x in t_lines))

    m, _ = ns["detect_mask"](og, block_size=31, C=10, min_area_px=4)
    clusters = ns["cluster_objects_graph"](m, verbose=False, min_area=4,
        mode_ratio=3.0, abs_cut_factor=1.5, jump_factor=2.5,
        enable_y_split=True, y_row_factor=1.5, source="mask")
    cimg = cv2.cvtColor(og, cv2.COLOR_GRAY2BGR)
    h, w = cimg.shape[:2]
    cluster_recs = []
    with contextlib.redirect_stdout(io.StringIO()):
        ordered = sorted(clusters, key=lambda c: (ns["_bbox_of_cluster"](c)[1], ns["_bbox_of_cluster"](c)[0]))
        for idx, cluster in enumerate(ordered, start=1):
            x0, y0, x1, y1 = ns["_bbox_of_cluster"](cluster)
            pad = 3
            crop = cimg[max(0, y0-pad):min(h, y1+pad+1), max(0, x0-pad):min(w, x1+pad+1)]
            if crop is None or crop.size == 0: continue
            dbg = {}
            raw, conf = ns["ocr_crop"](crop, lang="eng", debug_out=dbg)
            cl = clean_text(raw)
            cluster_recs.append({"idx": idx, "bbox": (x0, y0, x1, y1), "raw": raw,
                "conf": conf, "current": post_process(cl, True),
                "no_fixes": post_process(cl, False), "no_post": cl, "raw_v": raw})

    a_variants = {v: text_lines("\n".join(r[v] for r in cluster_recs if r[v]))
                  for v in ["current", "no_fixes", "no_post", "raw"]}
    matches = {}
    for v in VARIANTS:
        tref = t_lines_fair if v == "fair" else t_lines
        aref = a_variants["current"] if v == "fair" else a_variants[v]
        matches[v] = (match_one_to_one(e_lines, tref), match_one_to_one(e_lines, aref))

    mt_c, ma_c = matches["current"]
    mt_n, ma_n = matches["no_fixes"]
    for i, e in enumerate(e_lines):
        if i not in mt_c or i not in ma_c or i not in mt_n or i not in ma_n: continue
        jt, st = mt_c[i]; ja, sa = ma_c[i]; ja_n, sa_n = ma_n[i]
        t, a = t_lines[jt], a_variants["current"][ja]
        a_n = a_variants["no_fixes"][ja_n]
        gt, _ = garbage(t); ga, _ = garbage(a); ga_n, bad_n = garbage(a_n)
        pair_rows.append({"image": name, "easy": e, "tess": t, "algo_current": a,
            "algo_no_fixes": a_n, "garbage_algo_current": ga, "garbage_algo_no_fixes": ga_n,
            "bad_no_fixes": ",".join(bad_n), "changed": ga != ga_n})

    for v in VARIANTS:
        tref = t_lines_fair if v == "fair" else t_lines
        aref = a_variants["current"] if v == "fair" else a_variants[v]
        mt, ma = matches[v]
        gtot = gtot_a = wt = wa = tie = unmatched = 0
        sl_t, sl_a = [], []
        for i, e in enumerate(e_lines):
            if i not in mt or i not in ma:
                unmatched += 1; continue
            jt, st = mt[i]; ja, sa = ma[i]
            gt, _ = garbage(tref[jt]); ga, _ = garbage(aref[ja])
            gtot += gt; gtot_a += ga; sl_t.append(st); sl_a.append(sa)
            if gt < ga: wt += 1
            elif ga < gt: wa += 1
            else: tie += 1
        rec = totals[v]
        rec["garbage_tess"] += gtot; rec["garbage_algo"] += gtot_a
        rec["win_tess"] += wt; rec["win_algo"] += wa; rec["tie"] += tie
        rec["matched"] += len(sl_t); rec["unmatched"] += unmatched
        rec["sim_t"] += sum(sl_t); rec["sim_a"] += sum(sl_a)
        per_image[v].append({"image": name, "matched": len(sl_t), "unmatched": unmatched,
            "garbage_tess": gtot, "garbage_algo": gtot_a, "win_tess": wt,
            "win_algo": wa, "tie": tie})

    for i, e in enumerate(e_lines):
        if i not in mt_c or i not in ma_c: continue
        ja, _ = ma_c[i]
        a = a_variants["current"][ja]
        if len(e) >= 12 and len(a) / len(e) < 0.65:
            eb = e_boxes[i]; ea = rect_area(eb)
            ov = [r for r in cluster_recs if intersect(eb, r["bbox"]) > 0]
            cov = min(1.0, sum(intersect(eb, r["bbox"]) for r in ov) / max(1, ea))
            ew = set(w.lower() for w in tokens(e)); raw_words = set()
            for r in ov: raw_words |= set(w.lower() for w in tokens(r["raw"]))
            recall = len(ew & raw_words) / max(1, len(ew))
            cause = "cluster_crop_missing" if cov < 0.70 else ("tess_crop_misread" if recall < 0.70 else "postprocess_or_split")
            diag_rows.append({"image": name, "easy": e, "algo": a,
                "len_easy": len(e), "len_algo": len(a), "bbox_coverage": round(cov, 3),
                "raw_token_recall": round(recall, 3),
                "overlap_clusters": "; ".join(f"#{r['idx']}:{r['bbox']}:{r['raw'].strip()[:70]!r}" for r in ov)[:500],
                "cause": cause})

for v in VARIANTS:
    rec = totals[v]; n = max(1, rec["matched"])
    rec["mean_sim_tess"] = round(rec["sim_t"] / n, 4)
    rec["mean_sim_algo"] = round(rec["sim_a"] / n, 4)
    rec.pop("sim_t"); rec.pop("sim_a")
json.dump(totals, open(os.path.join(ROOT, "ablation_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
pd.DataFrame(pair_rows).to_csv(os.path.join(ROOT, "ablation_pair_diff.csv"), index=False, encoding="utf-8-sig")
pd.DataFrame(diag_rows).to_csv(os.path.join(ROOT, "ablation_missing_diag.csv"), index=False, encoding="utf-8-sig")
pd.concat([pd.DataFrame(df).assign(variant=v) for v, df in per_image.items()], ignore_index=True).to_csv(
    os.path.join(ROOT, "ablation_per_image.csv"), index=False, encoding="utf-8-sig")
print("===== ABLATION SUMMARY =====")
print(json.dumps(totals, ensure_ascii=False, indent=2))
pdf = pd.DataFrame(pair_rows); ch = pdf[pdf["changed"]]
print("\n===== CAP DOI GARBAGE DO fixes =====")
print(f"so cap doi: {len(ch)} / {len(pdf)}")
print(ch[["image","algo_current","algo_no_fixes","garbage_algo_current","garbage_algo_no_fixes"]].to_string(index=False))
dd = pd.DataFrame(diag_rows)
print("\n===== CHAN DOAN DOAN NGAT =====")
print(f"so doan ngan: {len(dd)}")
print(dd[["image","easy","algo","bbox_coverage","raw_token_recall","cause"]].head(30).to_string(index=False))
