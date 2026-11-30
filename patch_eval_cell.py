import json

nb_path = "/home/phamvangiap/Projects/image-processing/ocr_colab_fixed.ipynb"
nb = json.load(open(nb_path, encoding="utf-8"))

NEW = r'''# ============================================================
# ĐÁNH GIÁ: EASYOOCR LÀM ANCHOR -> CĂN CÂU -> SO SÁNH ĐỘ SẠCH
# ============================================================
# EasyOCR chỉ làm câu tham chiếu. Cả Tesseract và thuật toán đều được căn
# về cùng 1 câu EasyOCR rồi mới so sánh số token rác bằng wordfreq.
import subprocess, re, io, unicodedata, difflib, warnings
import numpy as np
import cv2
import pandas as pd
import easyocr
from PIL import Image

warnings.filterwarnings("ignore")
subprocess.run(["pip", "install", "-q", "easyocr", "wordfreq"], check=False)

try:
    from wordfreq import zipf_frequency
    def is_valid_word(w):
        return zipf_frequency(w.lower(), "en") >= 1.5
    print("Dùng wordfreq làm từ điển ngữ nghĩa.")
except Exception:
    def is_valid_word(w):
        return bool(re.fullmatch(r"[A-Za-zÀ-ỹ]{2,}", w))
    print("Không có wordfreq -> dùng fallback độ dài/chữ cái.")

try:
    from google.colab import files
    up = files.upload()
    items = [(n, Image.open(io.BytesIO(b)).convert("RGB")) for n, b in up.items()]
except Exception:
    items = [("current", img.copy())]

try:
    import torch
    use_gpu = torch.cuda.is_available()
except Exception:
    use_gpu = False
reader = easyocr.Reader(["en"], gpu=use_gpu, verbose=False)

SHOW_IMAGES = False
LANG = "eng"
SIM_TH = 0.25
STRIP_PUNCT_RE = re.compile(r"[,.:;]")
HYPHEN_BAD_RE = re.compile(r"(?<!\w)-|-(?!\w)")
ALLOWED_PUNCT = set("!?'\"")
rows = []

def _strip_punct(s):
    return STRIP_PUNCT_RE.sub(" ", str(s))

def _norm(s):
    return " ".join(unicodedata.normalize("NFC", str(s)).split())

def _tokens(s):
    return re.findall(r"[A-Za-zÀ-ỹ0-9']+", _norm(s))

def _wordset(s):
    return set(w.lower() for w in _tokens(s))

def _garbage(s):
    s2 = re.sub(r"\b[\w.+-]+@[\w.-]+\.\w+\b", " ", s)
    s2 = re.sub(r"https?://\S+|www\.\S+", " ", s2)
    s2 = _strip_punct(s2)
    bad = [w for w in _tokens(s2) if not is_valid_word(w)]
    for c in re.findall(r"[^\w\s'.]", s2, flags=re.UNICODE):
        if c != "-" and c not in ALLOWED_PUNCT:
            bad.append(c)
    bad += list(HYPHEN_BAD_RE.findall(s2))
    return len(bad), bad

def _lines(s):
    return [_norm(x) for x in s.splitlines() if _norm(x)]

def _similarity(a, b):
    a, b = _strip_punct(a), _strip_punct(b)
    sa, sb = _wordset(a), _wordset(b)
    jac = len(sa & sb) / max(1, len(sa | sb))
    seq = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return 0.65 * jac + 0.35 * seq

def _easyocr_lines(im):
    det = reader.readtext(np.array(im), detail=1, paragraph=False)
    items = []
    for box, text, conf in det:
        text = _norm(text)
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
    return [_norm(x) for x in lines if _norm(x)]

def _match_one_to_one(src, refs, threshold=SIM_TH):
    cand = []
    for i, s in enumerate(src):
        for j, r in enumerate(refs):
            sc = _similarity(s, r)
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

for name, im in items:
    e_lines = _easyocr_lines(im)

    g = to_gray(im)
    inv = detect_polarity(g)
    og = cv2.bitwise_not(g) if inv else g

    m, _ = detect_mask(og, block_size=31, C=10, min_area_px=4)
    clusters = cluster_objects_graph(
        m, verbose=False, min_area=4,
        mode_ratio=3.0, abs_cut_factor=1.5, jump_factor=2.5,
        enable_y_split=True, y_row_factor=1.5, source="mask")

    cimg = cv2.cvtColor(og, cv2.COLOR_GRAY2BGR)
    h, w = cimg.shape[:2]
    res = ocr_clusters_mask(clusters, cimg, h, w, lang=LANG)
    s_algo = "\n".join(r["text"] for r in res if r["text"])

    full = cv2.copyMakeBorder(og, 15, 15, 15, 15,
                              cv2.BORDER_CONSTANT, value=255)
    full = cv2.resize(full, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    s_tess = pytesseract.image_to_string(
        full, lang=LANG, config="--oem 1 --psm 6")

    t_lines, a_lines = _lines(s_tess), _lines(s_algo)
    t_match = _match_one_to_one(e_lines, t_lines)
    a_match = _match_one_to_one(e_lines, a_lines)

    win_t = win_a = tie = unmatched = 0
    g_tess_total = g_algo_total = 0

    for i, e in enumerate(e_lines):
        if i not in t_match or i not in a_match:
            unmatched += 1
            continue
        jt, st = t_match[i]
        ja, sa = a_match[i]
        t, a = t_lines[jt], a_lines[ja]
        ga, bad_t = _garbage(t)
        gb, bad_a = _garbage(a)
        g_tess_total += ga
        g_algo_total += gb

        if ga < gb:
            winner, win_t = "Tess", win_t + 1
        elif gb < ga:
            winner, win_a = "Algo", win_a + 1
        else:
            winner, tie = "Tie", tie + 1

        rows.append({
            "image": name,
            "sentence_easy_raw": e[:70],
            "sentence_tess_raw": t[:70],
            "sentence_algo_raw": a[:70],
            "sentence_easy": _strip_punct(e)[:70],
            "sentence_tess": _strip_punct(t)[:70],
            "sentence_algo": _strip_punct(a)[:70],
            "sim_tess": round(st, 4),
            "sim_algo": round(sa, 4),
            "garbage_tess": ga,
            "garbage_algo": gb,
            "winner": winner,
        })

    rows.append({
        "image": name,
        "sentence_easy": "TỔNG",
        "sentence_tess": "",
        "sentence_algo": "",
        "sim_tess": "",
        "sim_algo": "",
        "garbage_tess": g_tess_total,
        "garbage_algo": g_algo_total,
        "winner": ("Tess" if g_tess_total < g_algo_total else
                   ("Algo" if g_algo_total < g_tess_total else "Tie")),
    })
    print(f"{name}: Easy={len(e_lines)} | căn được {len(e_lines)-unmatched} | "
          f"không căn được {unmatched} | Tess thắng {win_t} | Algo thắng {win_a} | "
          f"Hòa {tie} | rác {g_tess_total} vs {g_algo_total}")

df_eval = pd.DataFrame(rows)
display(df_eval)
print("\nTỔNG HỢP:")
print(df_eval[df_eval["sentence_easy"] == "TỔNG"][
    ["image", "garbage_tess", "garbage_algo", "winner"]])
'''

nb["cells"][13]["source"] = NEW.splitlines(keepends=True)
json.dump(nb, open(nb_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Patched cell 13")
