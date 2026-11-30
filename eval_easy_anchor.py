"""Đánh giá Tess vs Algo bằng cách căn câu qua EasyOCR anchor."""
import os
os.environ.setdefault("MPLBACKEND", "Agg")

import contextlib
import difflib
import io
import json
import re
import unicodedata
import warnings

import cv2
import easyocr
import numpy as np
import pandas as pd
import pytesseract
from PIL import Image
from wordfreq import zipf_frequency

warnings.filterwarnings("ignore")

ROOT = "/home/phamvangiap/Projects/image-processing"
NB_PATH = os.path.join(ROOT, "ocr_colab_fixed.ipynb")
DATA_DIR = os.path.join(ROOT, "data")
OUT_CSV = os.path.join(ROOT, "eval_easy_anchor.csv")
OUT_JSON = os.path.join(ROOT, "eval_easy_anchor_summary.json")
SIM_TH = 0.25

# ------------------------------------------------------------------
# Load pipeline functions từ notebook
# ------------------------------------------------------------------
nb = json.load(open(NB_PATH, encoding="utf-8"))
ns = {"display": lambda x: None, "re": re, "io": io, "pytesseract": pytesseract}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile("".join(nb["cells"][1]["source"]), "<cell1>", "exec"), ns)

ns["img"] = Image.open(os.path.join(DATA_DIR, "1.jpg")).convert("RGB")
with contextlib.redirect_stdout(io.StringIO()):
    for ci in (5, 9):
        exec(compile("".join(nb["cells"][ci]["source"]), f"<cell{ci}>", "exec"), ns)

s12 = "".join(nb["cells"][12]["source"])
s12 = s12[
    s12.index("# ==========================================\n# 2. CẤU HÌNH") :
    s12.index("# ==========================================\n# 7. CHẠY OCR")
]
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(s12, "<cell12>", "exec"), ns)
ns["SHOW_IMAGES"] = False


# ------------------------------------------------------------------
# Tiện ích chung
# ------------------------------------------------------------------
def norm(s):
    return " ".join(unicodedata.normalize("NFC", str(s)).split())


def tokens(s):
    return re.findall(r"[A-Za-zÀ-ỹ0-9']+", norm(s))


def is_valid(w):
    return zipf_frequency(w.lower(), "en") >= 1.5


STRIP_PUNCT_RE = re.compile(r"[,.:;]")
HYPHEN_BAD_RE = re.compile(r"(?<!\w)-|-(?!\w)")


def strip_punct(s):
    """Ca 3 OCR deu sai , . : ; -> bo het truoc khi cham."""
    return STRIP_PUNCT_RE.sub(" ", str(s))


ALLOWED_PUNCT = set("!?'\"")


def garbage(s):
    # Loai email/URL truoc de @ va . khong bi phat oan
    s2 = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", " ", s)
    s2 = re.sub(r"https?://\S+|www\.\S+", " ", s2)
    s2 = strip_punct(s2)

    bad = [w for w in tokens(s2) if not is_valid(w)]
    for c in re.findall(r"[^\w\s'.]", s2, flags=re.UNICODE):
        if c != "-" and c not in ALLOWED_PUNCT:
            bad.append(c)
    # Chi cho phep '-' o giua 2 tu; '-' dau/cuoi cau la rac
    bad += list(HYPHEN_BAD_RE.findall(s2))
    return len(bad), bad


def text_lines(s):
    return [norm(x) for x in s.splitlines() if norm(x)]


def wordset(s):
    return set(w.lower() for w in tokens(s))


def similarity(a, b):
    """Độ sát nghĩa: token Jaccard + edit ratio, đã bỏ , . : ;."""
    a, b = strip_punct(a), strip_punct(b)
    sa, sb = wordset(a), wordset(b)
    jac = len(sa & sb) / max(1, len(sa | sb))
    seq = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return 0.65 * jac + 0.35 * seq


# ------------------------------------------------------------------
# EasyOCR -> gom box thành từng dòng/câu
# ------------------------------------------------------------------
reader = easyocr.Reader(["en"], gpu=False, verbose=False)


def easyocr_lines(im):
    det = reader.readtext(np.array(im), detail=1, paragraph=False)
    items = []
    for box, text, conf in det:
        text = norm(text)
        if not text:
            continue
        pts = np.asarray(box)
        items.append((float(pts[:, 1].mean()), float(pts[:, 0].min()), text))

    items.sort(key=lambda t: t[0])
    tol = max(12.0, 0.02 * im.height)
    lines, cur, cur_y = [], [], None

    for yc, xmin, text in items:
        if cur_y is None or abs(yc - cur_y) <= tol:
            cur.append((xmin, text))
            cur_y = yc if cur_y is None else (cur_y * (len(cur) - 1) + yc) / len(cur)
        else:
            lines.append(" ".join(t for _, t in sorted(cur, key=lambda z: z[0])))
            cur, cur_y = [(xmin, text)], yc
    if cur:
        lines.append(" ".join(t for _, t in sorted(cur, key=lambda z: z[0])))
    return [norm(x) for x in lines if norm(x)]


def match_one_to_one(src, refs, threshold=SIM_TH):
    """Gán mỗi câu nguồn đúng 1 câu đích, không dùng lại câu đích."""
    cand = []
    for i, s in enumerate(src):
        for j, r in enumerate(refs):
            sc = similarity(s, r)
            if sc >= threshold:
                cand.append((sc, i, j))
    cand.sort(reverse=True)
    assigned, used_ref = {}, set()
    for sc, i, j in cand:
        if i in assigned or j in used_ref:
            continue
        assigned[i] = (j, sc)
        used_ref.add(j)
    return assigned


# ------------------------------------------------------------------
# Chạy trên từng ảnh
# ------------------------------------------------------------------
paths = [
    os.path.join(DATA_DIR, n)
    for n in sorted(os.listdir(DATA_DIR))
    if n.lower().endswith((".jpg", ".jpeg", ".png"))
]

rows = []
summary_rows = []

for path in paths:
    name = os.path.basename(path)
    im = Image.open(path).convert("RGB")

    # EasyOCR anchor
    e_lines = easyocr_lines(im)

    # Tesseract full-image baseline
    g = ns["to_gray"](im)
    inv = ns["detect_polarity"](g)
    og = cv2.bitwise_not(g) if inv else g
    full = cv2.copyMakeBorder(og, 15, 15, 15, 15, cv2.BORDER_CONSTANT, value=255)
    full = cv2.resize(full, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    s_tess = pytesseract.image_to_string(full, lang="eng", config="--oem 1 --psm 6")
    t_lines = text_lines(s_tess)

    # Thuật toán của bạn
    m, _ = ns["detect_mask"](og, block_size=31, C=10, min_area_px=4)
    clusters = ns["cluster_objects_graph"](
        m, verbose=False, min_area=4,
        mode_ratio=3.0, abs_cut_factor=1.5, jump_factor=2.5,
        enable_y_split=True, y_row_factor=1.5, source="mask",
    )
    cimg = cv2.cvtColor(og, cv2.COLOR_GRAY2BGR)
    h, w = cimg.shape[:2]
    with contextlib.redirect_stdout(io.StringIO()):
        res = ns["ocr_clusters_mask"](clusters, cimg, h, w, lang="eng")
    s_algo = "\n".join(r["text"] for r in res if r["text"])
    a_lines = text_lines(s_algo)

    # Căn câu qua EasyOCR
    t_match = match_one_to_one(e_lines, t_lines)
    a_match = match_one_to_one(e_lines, a_lines)

    g_t_total = g_a_total = 0
    win_t = win_a = tie = unmatched = 0
    sim_t_list, sim_a_list = [], []

    for i, e in enumerate(e_lines):
        if i not in t_match or i not in a_match:
            unmatched += 1
            continue
        jt, st = t_match[i]
        ja, sa = a_match[i]
        t, a = t_lines[jt], a_lines[ja]
        gt, bad_t = garbage(t)
        ga, bad_a = garbage(a)
        g_t_total += gt
        g_a_total += ga
        sim_t_list.append(st)
        sim_a_list.append(sa)
        winner = "Tess" if gt < ga else ("Algo" if ga < gt else "Tie")
        if winner == "Tess":
            win_t += 1
        elif winner == "Algo":
            win_a += 1
        else:
            tie += 1
        rows.append({
            "image": name,
            "easy_raw": e,
            "tess_raw": t,
            "algo_raw": a,
            "easy": strip_punct(e),
            "tess": strip_punct(t),
            "algo": strip_punct(a),
            "sim_tess": round(st, 4),
            "sim_algo": round(sa, 4),
            "garbage_tess": gt,
            "garbage_algo": ga,
            "winner": winner,
            "bad_tess": ",".join(bad_t),
            "bad_algo": ",".join(bad_a),
        })

    summary_rows.append({
        "image": name,
        "easy_sentences": len(e_lines),
        "matched": len(sim_t_list),
        "unmatched": unmatched,
        "garbage_tess": g_t_total,
        "garbage_algo": g_a_total,
        "win_tess": win_t,
        "win_algo": win_a,
        "tie": tie,
        "mean_sim_tess": round(float(np.mean(sim_t_list)), 4) if sim_t_list else 0,
        "mean_sim_algo": round(float(np.mean(sim_a_list)), 4) if sim_a_list else 0,
    })
    print(
        f"{name}: easy={len(e_lines)} matched={len(sim_t_list)} "
        f"unmatched={unmatched} garbage={g_t_total} vs {g_a_total} "
        f"win(T/A/tie)={win_t}/{win_a}/{tie}",
        flush=True,
    )

df = pd.DataFrame(rows)
sum_df = pd.DataFrame(summary_rows)
df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
sum_df.to_csv(OUT_JSON.replace(".json", "_per_image.csv"), index=False, encoding="utf-8-sig")

summary = {
    "threshold": SIM_TH,
    "images": len(paths),
    "easy_sentences": int(sum_df.easy_sentences.sum()),
    "matched_pairs": int(sum_df.matched.sum()),
    "unmatched": int(sum_df.unmatched.sum()),
    "garbage_tess": int(sum_df.garbage_tess.sum()),
    "garbage_algo": int(sum_df.garbage_algo.sum()),
    "win_tess": int(sum_df.win_tess.sum()),
    "win_algo": int(sum_df.win_algo.sum()),
    "tie": int(sum_df.tie.sum()),
    "mean_sim_tess": round(float(np.average(sum_df.mean_sim_tess, weights=sum_df.matched)), 4),
    "mean_sim_algo": round(float(np.average(sum_df.mean_sim_algo, weights=sum_df.matched)), 4),
}
json.dump(summary, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("\n===== SUMMARY =====")
print(json.dumps(summary, ensure_ascii=False, indent=2))
print("\n===== PER IMAGE =====")
print(sum_df.to_string(index=False))
print(f"\nSaved: {OUT_CSV}, {OUT_JSON}")
