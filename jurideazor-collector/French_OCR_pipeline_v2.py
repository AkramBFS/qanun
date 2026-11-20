"""
French OCR pipeline v2 — وضع الإنتاج (كل الصفحات، بأفضل إعداد، بأقل استهلاك)
============================================================================

نسخة فرنسية من arabic_ocr_pipeline_v2.py. الإعداد المعتمد (merged__tesseract__merge_fixnums):
  4 نسخ معالجة (deskew_gray, clahe, denoise_clahe, denoise_clahe_x1.5)
  + Tesseract (fra / oem1 / psm3) على كل منطقة (header, left, right)
  + دمج الأسطر بين النسخ + مصحّح أرقام النصوص القانونية (n° 90-11)

الفروق عن النسخة العربية:
  - اللغة: fra (قابلة للتغيير بـ --lang، مثل fra+eng)
  - اتجاه القراءة يسار->يمين: الكلمات داخل السطر من اليسار، والمناطق: header ثم left ثم right
  - التطبيع: NFC، توحيد الفواصل العليا وNBSP والربطات (ﬁ ...)، وإزالة الواصلة الاختيارية
  - مصحّح الأرقام: "n° 90-11" مع السنة الميلادية بعد التاريخ ("correspondant au 21 avril 1990")،
    ويصحّح O/I/l داخل الأرقام. لا يُعدَّل إلا إذا سبقته كلمة نص قانوني (loi, décret ...)
    كي لا يمسّ ترويسة الجريدة "N° 17"
  - مقارنة المقتبسات: Article 73-1 / art. 12 bis
  - صفحة المقارنة HTML: اتجاه LTR وخط لاتيني
  - المخرجات افتراضيًا في data/ocr/final_fr كي لا تختلط بالمخرجات العربية

ما يوفّر الاستهلاك (كما في النسخة العربية):
  الذاكرة: صفحة واحدة في الذاكرة كل مرة، ترسم رمادية مباشرة إلى numpy، والنسخ تُحرَّر فورًا
  القرص: لكل صفحة ملف واحد final_page_XXX.txt + تقارير خفيفة تُكتب تدريجيًا
  الاستئناف: الصفحات المنجزة تُتخطّى عند إعادة التشغيل، و --overwrite لإعادتها

أمثلة:
  python french_ocr_pipeline_v2.py                      # كل صفحات PDF
  python french_ocr_pipeline_v2.py --pages 2-           # من الصفحة 2 إلى النهاية
  python french_ocr_pipeline_v2.py --pages 2,5,7-9
  python french_ocr_pipeline_v2.py --pages 12 --overwrite --layout-debug
  python french_ocr_pipeline_v2.py --pages 1 --compare  # صورة الصفحة + النص في ملف HTML واحد

المقارنة البصرية (--compare): لكل صفحة ملف compare/page_XXX.html يضم صورة الصفحة بجانب النص
مقسّمًا إلى كتل (En-tête، Colonne gauche، Colonne droite). الضغط على سطر يُظلّل موضعه على الصورة
والعكس، والأسطر ضعيفة الثقة أو الاتفاق مظلّلة بالأحمر/البرتقالي.

المخرجات في data/ocr/final_fr (تُغذّي split_gazette.py: --input data/ocr/final_fr)

النص المرجعي (اختياري) في مجلد truth بجوار السكربت:
  page_002_header.txt , page_002_left.txt , page_002_right.txt
"""

from __future__ import annotations

import argparse
import base64
import csv
import difflib
import gc
import html
import json
import os
import re
import shutil
import time
import unicodedata
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pymupdf
import pytesseract

# =========================================================
# 1. Configuration
# =========================================================

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_PDF = PROJECT_DIR / "Loi n° 90-11 relative aux relations de travail.PDF"
DEFAULT_OUT = PROJECT_DIR / "data" / "ocr" / "final_fr"
DEFAULT_TRUTH = PROJECT_DIR / "truth"
WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

DEFAULT_LANG = "fra"
VARIANTS = ["deskew_gray", "clahe", "denoise_clahe", "denoise_clahe_x1.5"]
REGION_ORDER = ["header", "left", "right", "full"]   # ترتيب القراءة الفرنسي (يسار -> يمين)


# =========================================================
# 2. Image preprocessing (OpenCV) — لا يعتمد على اللغة
# =========================================================

def render_gray(doc, page_no: int, dpi: int) -> np.ndarray:
    """رسم الصفحة رمادية مباشرة إلى numpy (ثلث ذاكرة RGB، ودون PNG/PIL)."""
    pix = doc[page_no - 1].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    buf = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)
    arr = buf[:, :pix.width].copy()
    del buf, pix
    return arr


def _rotate(img: np.ndarray, angle: float, border: int = 255) -> np.ndarray:
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=border)


def estimate_skew(gray: np.ndarray, max_angle: float = 5.0) -> float:
    """زاوية الميل بطريقة projection profile (أعلى تباين لمجاميع الصفوف)."""
    scale = 800 / max(gray.shape[1], 1)
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    _, binary = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    def score(angle: float) -> float:
        return float(np.var(_rotate(binary, angle, border=0).sum(axis=1)))

    best = max(np.arange(-max_angle, max_angle + 0.01, 0.25), key=score)
    return float(max(np.arange(best - 0.25, best + 0.26, 0.05), key=score))


def deskew(gray: np.ndarray) -> tuple[np.ndarray, float]:
    angle = estimate_skew(gray)
    if abs(angle) < 0.1:
        return gray, 0.0
    return _rotate(gray, angle), angle


def denoise(gray: np.ndarray, h: int = 7) -> np.ndarray:
    return cv2.fastNlMeansDenoising(gray, None, h=h, templateWindowSize=7, searchWindowSize=21)


def clahe(gray: np.ndarray, clip: float = 2.0, grid: int = 8) -> np.ndarray:
    return cv2.createCLAHE(clipLimit=clip, tileGridSize=(grid, grid)).apply(gray)


def upscale(img: np.ndarray, scale: float = 1.5) -> np.ndarray:
    return cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


# =========================================================
# 3. Layout: header + columns
# =========================================================

def detect_layout(gray: np.ndarray) -> dict:
    """
    الخط الفاصل العمودي بين العمودين (morphological opening بنواة رأسية طويلة).
    أعلى الخط = بداية الجسم؛ ما فوقه ترويسة + عنوان الصفحة.
    البديل: فجوة بيضاء في المنتصف بعد حذف الخطوط الرأسية، ثم صفحة بعمود واحد (full).
    (الكشف هندسي بحت ويصلح للفرنسية كما للعربية؛ تحقّق منه بـ --layout-debug على صفحة فرنسية.)
    """
    h, w = gray.shape
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(3, h // 300)))
    open_k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(10, int(h * 0.25))))
    vertical = cv2.morphologyEx(cv2.morphologyEx(binary, cv2.MORPH_CLOSE, close_k),
                                cv2.MORPH_OPEN, open_k)

    lo, hi = int(w * 0.30), int(w * 0.70)
    col = (vertical[:, lo:hi] > 0).sum(axis=0).astype(np.float64)

    if col.size and col.max() >= 0.25 * h:
        peak = int(np.argmax(col)) + lo
        near = np.where(col >= 0.5 * col.max())[0] + lo
        near = near[np.abs(near - peak) <= max(6, int(w * 0.01))]
        x0, x1 = int(near.min()), int(near.max())
        rows = np.where((vertical[:, x0:x1 + 1] > 0).any(axis=1))[0]
        top = max(0, int(rows.min()) - max(2, int(0.003 * h)))
        return {"method": "vertical_rule", "split_x_ratio": float((x0 + x1) // 2) / w,
                "body_top_ratio": top / h, "body_bottom_ratio": float(rows.max()) / h}

    no_lines = cv2.subtract(binary, vertical)
    band = no_lines[int(h * 0.2): int(h * 0.92), :]
    profile = band.sum(axis=0).astype(np.float64)
    k = max(5, w // 200)
    profile = np.convolve(profile, np.ones(k) / k, mode="same")
    empty = profile[lo:hi] <= 0.05 * profile.max()
    best_len = best_start = cur_len = cur_start = 0
    for i, e in enumerate(empty):
        if e:
            if cur_len == 0:
                cur_start = i
            cur_len += 1
            if cur_len > best_len:
                best_len, best_start = cur_len, cur_start
        else:
            cur_len = 0
    if best_len >= w * 0.015:
        return {"method": "gap", "split_x_ratio": float(lo + best_start + best_len // 2) / w,
                "body_top_ratio": None, "body_bottom_ratio": None}
    return {"method": "none", "split_x_ratio": None, "body_top_ratio": None,
            "body_bottom_ratio": None}


def split_regions(img: np.ndarray, layout: dict) -> dict[str, np.ndarray]:
    """views (لا نسخ). النسب تجعلها صالحة لكل النسخ بما فيها المكبَّرة."""
    if layout["split_x_ratio"] is None:
        return {"full": img}
    h, w = img.shape[:2]
    x = int(layout["split_x_ratio"] * w)
    margin = max(4, int(0.004 * w))
    top = int((layout["body_top_ratio"] or 0) * h)
    regions: dict[str, np.ndarray] = {}
    if top > 0.05 * h:
        regions["header"] = img[:top, :]
    else:
        top = 0
    regions["left"] = img[top:, :max(1, x - margin)]
    regions["right"] = img[top:, x + margin:]
    return regions


def save_layout_debug(path: Path, gray: np.ndarray, layout: dict):
    dbg = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    h, w = gray.shape
    if layout["split_x_ratio"] is not None:
        x = int(layout["split_x_ratio"] * w)
        cv2.line(dbg, (x, 0), (x, h), (0, 0, 255), 4)
        if layout["body_top_ratio"]:
            y = int(layout["body_top_ratio"] * h)
            cv2.line(dbg, (0, y), (w, y), (255, 0, 0), 4)
    cv2.imwrite(str(path), cv2.resize(dbg, None, fx=0.3, fy=0.3, interpolation=cv2.INTER_AREA))


# =========================================================
# 4. Tesseract
# =========================================================

class TesseractEngine:
    def __init__(self, cmd: str | None):
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        elif os.name == "nt" and Path(WINDOWS_TESSERACT).exists():
            pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT

    def run_lines(self, img: np.ndarray, lang: str, oem: int, psm: int) -> list[dict]:
        """أسطر مع الموضع الرأسي (نسبة من ارتفاع الصورة) لتمكين الدمج بين النسخ."""
        data = pytesseract.image_to_data(img, lang=lang, config=f"--oem {oem} --psm {psm}",
                                         output_type=pytesseract.Output.DICT)
        h_img = img.shape[0]
        rows: dict[tuple, list] = {}
        for i, txt in enumerate(data["text"]):
            txt = txt.strip()
            if not txt:
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            x, y, w, h = (int(data[k][i]) for k in ("left", "top", "width", "height"))
            rows.setdefault(key, []).append((x, y, x + w, y + h, txt, float(data["conf"][i])))
        lines = []
        for key in sorted(rows):
            ws = rows[key]
            confs = [b[5] for b in ws if b[5] >= 0]
            y1, y2 = min(b[1] for b in ws), max(b[3] for b in ws)
            lines.append({
                "y": (y1 + y2) / 2 / h_img,
                "h": (y2 - y1) / h_img,
                "x1": min(b[0] for b in ws),
                "x2": max(b[2] for b in ws),
                "text": " ".join(b[4] for b in sorted(ws, key=lambda b: b[0])),  # يسار->يمين
                "conf": (float(np.mean(confs)) / 100) if confs else None,
            })
        return lines


# =========================================================
# 5. Text utilities: normalization, law-number fixer
# =========================================================

_APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "`": "'", "´": "'"})
_SPACES = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": "", "\u00ad": ""})
_LIGATURES = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}


def normalize(text: str) -> str:
    """للمقارنة فقط (لا يُطبَّق على النص المحفوظ): NFC، فواصل عليا موحّدة، NBSP، ربطات، مسافات."""
    text = unicodedata.normalize("NFC", text).translate(_APOS).translate(_SPACES)
    for lig, rep in _LIGATURES.items():
        text = text.replace(lig, rep)
    return re.sub(r"[ \t]+", " ", text).strip()


def normalize_cer(text: str, strip_accents: bool = False) -> str:
    """
    للمقارنة الحرفية: أحرف صغيرة وحذف الترقيم. الأحرف المشكّلة (é/è/ê...) تبقى افتراضيًا
    لأن خطأ التشكيل في الفرنسية خطأ حقيقي؛ مرّر strip_accents=True لمقارنة متسامحة.
    """
    t = normalize(text).casefold().replace("œ", "oe").replace("æ", "ae")
    if strip_accents:
        t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^\w\s]|_", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# "n° 90-11" (مع أخطاء OCR الشائعة: N° / nº / no / O أو I أو l بدل الأرقام)
_OCR_DIGIT = str.maketrans({"O": "0", "I": "1", "l": "1", "|": "1"})
_TOK = r"[0-9OIl|]{1,3}"
RE_LAW_FIX = re.compile(
    rf"\b([nN])\s?(?:[°º˚]|o(?=\s*\d))\.?\s*({_TOK})(?!\w)\s*[-–—]?\s*({_TOK})(?!\w)")
RE_ACT = re.compile(r"\b(?:loi|ordonnance|d[ée]crets?|arr[êe]t[ée]s?|d[ée]cision|circulaire|"
                    r"instruction|code)\b", re.IGNORECASE)
RE_NEXT_ACT = re.compile(r"\b[nN]\s?[°º˚]")
RE_GREG_YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")   # السنة الميلادية (الهجرية 13xx/14xx لا تطابق)


def _following_year(text: str, pos: int) -> int | None:
    """أول سنة ميلادية بعد الرقم وقبل رقم النص التالي (n° ...)."""
    seg = RE_NEXT_ACT.split(text[pos: pos + 300])[0]
    m = RE_GREG_YEAR.search(seg)
    return int(m.group(1)) if m else None


def fix_law_numbers(text: str) -> tuple[str, list[dict]]:
    """
    الصيغة الصحيحة "السنة-التسلسل" (n° 88-02) وتطابق آخر خانتين من السنة الميلادية التي
    تلي التاريخ في البند نفسه. إن ظهر الرقمان معكوسين نعيد ترتيبهما، ونصحّح O/I/l إلى أرقام.
    لا يُعدَّل شيء إلا إذا سبقت الرقم (خلال 60 حرفًا) كلمة نص قانوني: loi, ordonnance, décret,
    arrêté ... وبذلك لا تُمسّ ترويسة الجريدة "N° 17 ...".
    """
    log: list[dict] = []

    def repl(m: re.Match) -> str:
        a_raw, b_raw = m.group(2), m.group(3)
        if not (re.search(r"\d", a_raw) and re.search(r"\d", b_raw)):
            return m.group(0)
        if not RE_ACT.search(text[max(0, m.start() - 60): m.start()]):
            return m.group(0)
        a, b = a_raw.translate(_OCR_DIGIT), b_raw.translate(_OCR_DIGIT)
        year = _following_year(text, m.end())
        reason = "no_year_found"
        if year is not None:
            yy = year % 100
            if int(a) == yy:
                reason = "ok"
            elif int(b) == yy:
                a, b, reason = b, a, "swapped"
            else:
                reason = "year_mismatch"
        new = f"{m.group(1)}° {a}-{b}"
        log.append({"before": m.group(0), "after": new, "year": year, "reason": reason,
                    "changed": new != m.group(0)})
        return new

    return RE_LAW_FIX.sub(repl, text), log


# =========================================================
# 6. Line-level merge across variants
# =========================================================

def _sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, normalize_cer(a), normalize_cer(b)).ratio()


def _coalesce(lines: list[dict], tol: float) -> list[dict]:
    """يدمج أجزاء السطر الواحد التي قسّمها المحرك إلى عدة أسطر (من اليسار إلى اليمين)."""
    out: list[dict] = []
    for l in sorted(lines, key=lambda l: l["y"]):
        if out and abs(l["y"] - out[-1]["y"]) <= tol:
            p = out[-1]
            parts = sorted([p, l], key=lambda z: z["x1"])
            confs = [z["conf"] for z in parts if z["conf"] is not None]
            out[-1] = {"y": (p["y"] + l["y"]) / 2, "h": max(p["h"], l["h"]),
                       "x1": min(p["x1"], l["x1"]), "x2": max(p["x2"], l["x2"]),
                       "text": " ".join(z["text"] for z in parts),
                       "conf": float(np.mean(confs)) if confs else None}
        else:
            out.append(dict(l))
    return out


def merge_lines(sources: dict, min_single_conf: float = 0.5) -> tuple[list[dict], list[dict]]:
    """
    sources: {(variant, config): [lines]} لنفس المنطقة.
    3 مرشحين فأكثر: الأقرب لبقية المرشحين (medoid) | مرشحان: الأعلى ثقة |
    مرشح واحد: يُحتفظ به إن كانت ثقته كافية (وبذلك تُسترجع الأسطر التي فاتت نسخًا أخرى).
    """
    heights = [l["h"] for ls in sources.values() for l in ls if l["h"] > 0]
    if not heights:
        return [], []
    tol = 0.5 * float(np.median(heights))

    cand = []
    for key, ls in sources.items():
        for l in _coalesce(ls, tol):
            cand.append((l["y"], key, l))
    cand.sort(key=lambda t: t[0])

    clusters: list[dict] = []
    for y, key, l in cand:
        if clusters and abs(y - clusters[-1]["y"]) <= tol and all(k != key for k, _ in clusters[-1]["items"]):
            c = clusters[-1]
            c["items"].append((key, l))
            c["y"] = float(np.mean([z["y"] for _, z in c["items"]]))
        else:
            clusters.append({"y": y, "items": [(key, l)]})

    n_src = len(sources)
    merged, review = [], []
    for c in clusters:
        items = c["items"]
        texts = [l["text"] for _, l in items]
        confs = [(l["conf"] if l["conf"] is not None else 0.0) for _, l in items]
        if len(items) == 1:
            if confs[0] < min_single_conf or len(re.findall(r"\w", texts[0])) < 2:
                review.append({"y": round(c["y"], 4), "issue": "dropped_low_conf_single",
                               "text": texts[0], "conf": round(confs[0], 3)})
                continue
            idx, agreement = 0, 1.0
        elif len(items) == 2:
            idx = int(np.argmax(confs))
            agreement = _sim(texts[0], texts[1])
        else:
            sims = [[_sim(a, b) if i != j else 0.0 for j, b in enumerate(texts)]
                    for i, a in enumerate(texts)]
            idx = int(np.argmax([sum(s) + 0.01 * confs[i] for i, s in enumerate(sims)]))
            agreement = float(sum(sims[idx]) / (len(items) - 1))
        entry = {"y": round(c["y"], 4), "h": round(float(np.median([l["h"] for _, l in items])), 4),
                 "text": texts[idx], "conf": confs[idx],
                 "votes": len(items), "sources": n_src, "agreement": round(agreement, 3)}
        merged.append(entry)
        if len(items) < n_src or confs[idx] < 0.6 or agreement < 0.85:
            review.append({**entry, "issue": "low_agreement_or_conf"})
    return merged, review


# =========================================================
# 7. Optional evaluation against ground truth
# =========================================================

RE_NUMBER = re.compile(r"\d+")
RE_ARTICLE = re.compile(r"\b(?:articles?|art\.?)\s*(\d+(?:\s*(?:bis|ter|quater)\b|-\d+)?)", re.IGNORECASE)
RE_LAW_PAIR = re.compile(r"\b[nN]\s?[°º˚]\s*(\d{1,3})(?!\d)\s*[-–—]?\s*(\d{1,3})(?!\d)")


def edit_distance(a, b) -> int:
    try:
        from rapidfuzz.distance import Levenshtein
        return Levenshtein.distance(a, b)
    except ImportError:
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]


def _recall(ref_items: list, hyp_items: list) -> float:
    if not ref_items:
        return 1.0
    return sum((Counter(ref_items) & Counter(hyp_items)).values()) / len(ref_items)


def _entities(text: str) -> dict:
    t = normalize(text)
    return {"numbers": RE_NUMBER.findall(t),
            "articles": [re.sub(r"\s+", "-", a.lower()) for a in RE_ARTICLE.findall(t)],
            "law_pairs": [f"{int(a)}-{int(b)}" for a, b in RE_LAW_PAIR.findall(t)]}


def compare_with_truth(text: str, truth: str) -> dict:
    r, h = normalize_cer(truth), normalize_cer(text)
    ref_e, hyp_e = _entities(truth), _entities(text)
    return {"cer": round(edit_distance(r, h) / max(len(r), 1), 4),
            "wer": round(edit_distance(r.split(), h.split()) / max(len(r.split()), 1), 4),
            "numbers_recall": round(_recall(ref_e["numbers"], hyp_e["numbers"]), 4),
            "articles_recall": round(_recall(ref_e["articles"], hyp_e["articles"]), 4),
            "law_numbers_recall": round(_recall(ref_e["law_pairs"], hyp_e["law_pairs"]), 4)}


# =========================================================
# 7b. Visual comparison: page image + OCR text blocks (ملف HTML واحد مستقل)
# =========================================================

REGION_LABELS = {"header": "En-tête · Header", "left": "Colonne gauche · Left column",
                 "right": "Colonne droite · Right column", "full": "Page entière · Full page"}


def region_boxes(layout: dict, h: int, w: int) -> dict[str, tuple]:
    """حدود كل منطقة كنسب (x0, y0, x1, y1) من الصفحة؛ نفس حساب split_regions تمامًا."""
    if layout["split_x_ratio"] is None:
        return {"full": (0.0, 0.0, 1.0, 1.0)}
    x = int(layout["split_x_ratio"] * w)
    margin = max(4, int(0.004 * w))
    top = int((layout["body_top_ratio"] or 0) * h)
    boxes: dict[str, tuple] = {}
    if top > 0.05 * h:
        boxes["header"] = (0.0, 0.0, 1.0, top / h)
    else:
        top = 0
    boxes["left"] = (0.0, top / h, max(1, x - margin) / w, 1.0)
    boxes["right"] = ((x + margin) / w, top / h, 1.0, 1.0)
    return boxes


def encode_preview(gray: np.ndarray, width: int) -> str:
    """JPEG رمادي مصغَّر (base64) للتضمين في HTML. الإحداثيات نسب، فلا تتأثر بالتصغير."""
    h, w = gray.shape[:2]
    small = cv2.resize(gray, None, fx=width / w, fy=width / w, interpolation=cv2.INTER_AREA) if w > width else gray
    ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 72])
    return base64.b64encode(buf.tobytes()).decode("ascii")


def line_flag(m: dict) -> str:
    conf = m.get("conf") or 0.0
    agr = m.get("agreement")
    if conf < 0.6 or (agr is not None and agr < 0.8):
        return "bad"
    if conf < 0.8 or (agr is not None and agr < 0.9) or (m.get("votes") and m["votes"] < m.get("sources", 0)):
        return "warn"
    return ""


_COMPARE_CSS = """
:root{--bg:#f4f5f7;--card:#fff;--ink:#1c2230;--mut:#667085;--line:#e4e7ec;--acc:#2563eb;--warn:#d97706;--bad:#dc2626}
@media (prefers-color-scheme:dark){:root{--bg:#0e1117;--card:#171b24;--ink:#e7eaf1;--mut:#9aa3b2;--line:#2a3140;--acc:#79a6ff}}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,"Segoe UI",Tahoma,sans-serif;display:flex;flex-direction:column}
header{padding:8px 14px;border-bottom:1px solid var(--line);background:var(--card);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header h1{font-size:15px;margin:0}
.chip{font-size:12px;padding:2px 9px;border-radius:999px;border:1px solid var(--line);color:var(--mut)}
.chip.warn{color:var(--warn);border-color:var(--warn)} .chip.bad{color:var(--bad);border-color:var(--bad)}
.ctl{display:flex;gap:10px;align-items:center;margin-inline-start:auto;font-size:12px;color:var(--mut);flex-wrap:wrap}
.ctl label{cursor:pointer;display:flex;gap:4px;align-items:center}
main{flex:1;display:grid;grid-template-columns:1fr 1fr;min-height:0}
.pane{overflow:auto;min-height:0}
#imgpane{background:#2a2e37;padding:10px}
#stage{position:relative;width:100%;margin:0 auto}
#stage img{display:block;width:100%;height:auto;background:#fff}
.box{position:absolute}
.region{border:2px dashed var(--acc);pointer-events:none;border-radius:3px}
.region span{position:absolute;top:-1px;inset-inline-start:0;font-size:11px;background:var(--acc);color:#fff;padding:0 6px;border-radius:0 0 4px 0;opacity:.9}
body.hide-regions .region{display:none}
.lbox{border:2px solid transparent;border-radius:2px;cursor:pointer}
body.show-all .lbox{border-color:rgba(37,99,235,.55)}
body.show-flag .lbox.warn{border-color:rgba(217,119,6,.95);background:rgba(217,119,6,.14)}
body.show-flag .lbox.bad{border-color:rgba(220,38,38,.95);background:rgba(220,38,38,.18)}
.lbox:hover{border-color:var(--acc)}
.lbox.active{border-color:#fff!important;background:rgba(37,99,235,.30)!important;outline:2px solid var(--acc)}
#textpane{padding:10px 14px}
.block{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:0 0 12px;overflow:hidden}
.block>h2{margin:0;padding:6px 10px;font-size:13px;display:flex;align-items:center;gap:8px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--card);z-index:1}
.block>h2 button{margin-inline-start:auto;font-size:11px;cursor:pointer;border:1px solid var(--line);background:transparent;color:var(--mut);border-radius:6px;padding:1px 8px}
.ln{display:flex;gap:8px;align-items:baseline;padding:2px 10px;cursor:pointer;border-inline-start:3px solid transparent}
.ln:hover{background:rgba(37,99,235,.07)}
.ln.active{background:rgba(37,99,235,.16);border-inline-start-color:var(--acc)}
.ln.warn{border-inline-start-color:var(--warn)} .ln.bad{border-inline-start-color:var(--bad);background:rgba(220,38,38,.06)}
.ln .n{color:var(--mut);font-size:11px;min-width:2.4em}
.ln .t{flex:1;direction:ltr;text-align:left;font-size:15px;line-height:1.7;font-family:Georgia,"Times New Roman","Noto Serif",serif;white-space:pre-wrap}
.ln .m{font-size:10.5px;color:var(--mut);white-space:nowrap}
.pill{font-size:10.5px;padding:0 6px;border-radius:999px;border:1px solid var(--acc);color:var(--acc)}
.empty{padding:10px;color:var(--mut)}
@media (max-width:900px){main{grid-template-columns:1fr;grid-template-rows:55vh 1fr}}
"""

_COMPARE_JS = """
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const ip=$('#imgpane'), tp=$('#textpane'), stage=$('#stage');
function reveal(pane, el, horiz){
  const pr=pane.getBoundingClientRect(), er=el.getBoundingClientRect();
  pane.scrollTop += (er.top-pr.top) - pane.clientHeight/2 + er.height/2;
  if(horiz) pane.scrollLeft += (er.left-pr.left) - pane.clientWidth/2 + er.width/2;
}
function activate(id, from){
  $$('.active').forEach(e=>e.classList.remove('active'));
  const t=document.getElementById('t-'+id), b=document.getElementById('b-'+id);
  if(!t||!b) return;
  t.classList.add('active'); b.classList.add('active');
  if(from!=='text') reveal(tp,t,false);
  if(from!=='img') reveal(ip,b,true);
}
$$('.ln').forEach(e=>e.addEventListener('click',()=>activate(e.dataset.id,'text')));
$$('.lbox').forEach(e=>e.addEventListener('click',()=>activate(e.dataset.id,'img')));
$$('.copy').forEach(btn=>btn.addEventListener('click',e=>{
  e.stopPropagation();
  const txt=[...btn.closest('.block').querySelectorAll('.t')].map(x=>x.textContent).join('\\n');
  navigator.clipboard.writeText(txt); btn.textContent='✓'; setTimeout(()=>btn.textContent='copy',900);
}));
$('#z').addEventListener('input',e=>{stage.style.width=e.target.value+'%'});
[['#c-reg','hide-regions',true],['#c-all','show-all',false],['#c-flag','show-flag',false]].forEach(([id,cls,inv])=>{
  const c=$(id), apply=()=>document.body.classList.toggle(cls, inv ? !c.checked : c.checked);
  c.addEventListener('change',apply); apply();
});
"""


def build_compare_html(page_no: int, img_b64: str, info: dict, regions: list[dict]) -> str:
    """regions: [{name, box:(x0,y0,x1,y1), lines:[{box:(x0,y0,x1,y1), text, raw, conf, votes, sources, agreement, flag}]}]"""
    pct = lambda v: f"{max(0.0, min(1.0, v)) * 100:.3f}%"
    boxes, blocks = [], []
    n_flag = n_bad = n_lines = 0
    for reg in regions:
        x0, y0, x1, y1 = reg["box"]
        label = html.escape(REGION_LABELS.get(reg["name"], reg["name"]))
        boxes.append(f'<div class="box region" style="left:{pct(x0)};top:{pct(y0)};'
                     f'width:{pct(x1 - x0)};height:{pct(y1 - y0)}"><span>{label}</span></div>')
        rows = []
        for i, ln in enumerate(reg["lines"]):
            lid = f"{reg['name'][0]}{i}"
            bx0, by0, bx1, by1 = ln["box"]
            fl = ln["flag"]
            n_lines += 1
            n_flag += fl != ""
            n_bad += fl == "bad"
            boxes.append(f'<div class="box lbox {fl}" id="b-{lid}" data-id="{lid}" style="left:{pct(bx0)};'
                         f'top:{pct(by0)};width:{pct(bx1 - bx0)};height:{pct(by1 - by0)}"></div>')
            meta = []
            if ln.get("conf") is not None:
                meta.append(f'{ln["conf"] * 100:.0f}%')
            if ln.get("votes"):
                meta.append(f'{ln["votes"]}/{ln["sources"]}')
            pill = ""
            if ln["text"] != ln["raw"]:
                pill = f'<span class="pill" title="{html.escape(ln["raw"], quote=True)}">fixed</span>'
            rows.append(f'<div class="ln {fl}" id="t-{lid}" data-id="{lid}"><span class="n">{i + 1}</span>'
                        f'<span class="t" dir="ltr">{html.escape(ln["text"])}</span>{pill}'
                        f'<span class="m">{" · ".join(meta)}</span></div>')
        body = "".join(rows) if rows else '<div class="empty">No text detected in this block.</div>'
        blocks.append(f'<section class="block"><h2>{label}<span class="chip">{len(reg["lines"])} lines</span>'
                      f'<button class="copy">copy</button></h2>{body}</section>')

    chips = [f'<span class="chip">layout: {html.escape(str(info["method"]))}</span>',
             f'<span class="chip">skew: {info["angle"]}°</span>',
             f'<span class="chip">{n_lines} lines</span>',
             f'<span class="chip {"bad" if n_bad else "warn" if n_flag else ""}">to review: {n_flag}'
             f'{f" ({n_bad} low)" if n_bad else ""}</span>']
    page = f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page {page_no:03d} — image vs OCR</title><style>{_COMPARE_CSS}</style></head>
<body class="show-flag">
<header><h1>Page {page_no:03d}</h1>{"".join(chips)}
<div class="ctl"><label>zoom <input id="z" type="range" min="40" max="200" value="100"></label>
<label><input id="c-reg" type="checkbox" checked> regions</label>
<label><input id="c-all" type="checkbox"> all lines</label>
<label><input id="c-flag" type="checkbox" checked> flagged lines</label></div></header>
<main>
<section class="pane" id="imgpane"><div id="stage"><img alt="page {page_no}" src="data:image/jpeg;base64,{img_b64}">{"".join(boxes)}</div></section>
<section class="pane" id="textpane">{"".join(blocks)}</section>
</main><script>{_COMPARE_JS}</script></body></html>"""
    return page


def write_compare_index(compare_dir: Path):
    files = sorted(compare_dir.glob("page_*.html"))
    items = "".join(f'<li><a href="{f.name}">{f.stem.replace("_", " ")}</a></li>' for f in files)
    (compare_dir / "index.html").write_text(
        f'<!doctype html><meta charset="utf-8"><title>OCR comparison</title>'
        f'<body style="font:16px system-ui;margin:2rem"><h1>Image vs OCR — {len(files)} page(s)</h1>'
        f'<ul style="columns:4;line-height:2">{items}</ul></body>', encoding="utf-8")


# =========================================================
# 8. One page (كل شيء يُحرَّر قبل الانتقال للصفحة التالية)
# =========================================================

def process_page(doc, page_no: int, tess: TesseractEngine, args, out_dir: Path) -> dict:
    t0 = time.time()
    tess_kw = {"lang": args.lang, "oem": 1, "psm": 3}
    config_name = f"{args.lang}_oem1_psm3"

    gray0 = render_gray(doc, page_no, args.dpi)
    g, angle = deskew(gray0)
    del gray0
    layout = detect_layout(g)
    page_h, page_w = g.shape[:2]
    preview = encode_preview(g, args.compare_width) if args.compare else None   # قبل تحرير g
    if args.layout_debug:
        dbg_dir = out_dir / "layout_debug"
        dbg_dir.mkdir(exist_ok=True)
        save_layout_debug(dbg_dir / f"page_{page_no:03d}.png", g, layout)

    sources: dict[str, dict] = {}   # region -> {(variant, config): lines}  (نصوص فقط)

    def run_variant(vname: str, img: np.ndarray):
        for col, cimg in split_regions(img, layout).items():
            sources.setdefault(col, {})[(vname, config_name)] = tess.run_lines(cimg, **tess_kw)

    need = set(args.variants)
    if "deskew_gray" in need:
        run_variant("deskew_gray", g)

    if need & {"clahe", "denoise_clahe", "denoise_clahe_x1.5"}:
        g_c = clahe(g)
        g = None                                   # لم نعد نحتاج الصفحة المصحَّحة
        if "clahe" in need:
            run_variant("clahe", g_c)
        if need & {"denoise_clahe", "denoise_clahe_x1.5"}:
            g_d = denoise(g_c)
            g_c = None
            if "denoise_clahe" in need:
                run_variant("denoise_clahe", g_d)
            if "denoise_clahe_x1.5" in need:
                g_u = upscale(g_d, 1.5)
                g_d = None
                run_variant("denoise_clahe_x1.5", g_u)
                g_u = None
    g = g_c = None

    # ---- دمج ثم تصحيح أرقام النصوص لكل منطقة ----
    parts, review, fixes, region_rows = [], [], [], []
    compare_regions: list[dict] = []
    boxes = region_boxes(layout, page_h, page_w) if args.compare else {}
    for col in [c for c in REGION_ORDER if c in sources]:
        srcs = sources[col]
        if len(srcs) >= 2:
            merged, rev = merge_lines(srcs)
        else:                                       # نسخة واحدة: لا تصويت ولا حذف
            only = next(iter(srcs.values()))
            merged = [{"y": l["y"], "h": l["h"], "text": l["text"], "conf": l["conf"] or 0.0}
                      for l in sorted(only, key=lambda l: l["y"])]
            rev = []
        text = "\n".join(m["text"] for m in merged)
        fixed, log = fix_law_numbers(text)
        parts.append(fixed)

        if args.compare:
            fixed_lines = fixed.split("\n")
            if len(fixed_lines) != len(merged):   # التصحيح غيّر عدد الأسطر (نادر): اعرض النص قبله
                fixed_lines = [m["text"] for m in merged]
            rx0, ry0, rx1, ry1 = boxes[col]
            rh = ry1 - ry0
            clines = []
            for m, ftxt in zip(merged, fixed_lines):
                hh = max(m.get("h") or 0.015, 0.008) * 1.2          # نسبة من ارتفاع المنطقة
                cy = ry0 + m["y"] * rh                               # مركز السطر كنسبة من الصفحة
                clines.append({"box": (rx0, cy - hh * rh / 2, rx1, cy + hh * rh / 2),
                               "text": ftxt, "raw": m["text"], "conf": m["conf"],
                               "votes": m.get("votes"), "sources": m.get("sources"),
                               "agreement": m.get("agreement"), "flag": line_flag(m)})
            compare_regions.append({"name": col, "box": boxes[col], "lines": clines})

        confs = [m["conf"] for m in merged if m["conf"] is not None]
        row = {"page": page_no, "region": col, "lines": len(merged),
               "mean_conf": round(float(np.mean(confs)), 3) if confs else "",
               "review_items": len(rev),
               "law_number_fixes": sum(1 for f in log if f["changed"])}
        truth_file = args.truth_dir / f"page_{page_no:03d}_{col}.txt" if args.truth_dir else None
        if truth_file is not None and truth_file.exists():
            row.update(compare_with_truth(fixed, truth_file.read_text(encoding="utf-8")))
        region_rows.append(row)

        for it in rev:
            review.append({"page": page_no, "region": col, **it})
        for f in log:
            if f["reason"] != "ok" or f["changed"]:
                review.append({"page": page_no, "region": col, "issue": f"law_number:{f['reason']}",
                               "text": f"{f['before']}  ->  {f['after']}"})
                fixes.append({"region": col, **f})

    # ---- ملف المقارنة (صورة + نص) ثم الملف النهائي؛ وجود final = اكتمال الصفحة ----
    if args.compare:
        cdir = out_dir / "compare"
        cdir.mkdir(exist_ok=True)
        ctmp = cdir / f"page_{page_no:03d}.tmp"
        ctmp.write_text(build_compare_html(page_no, preview, {"method": layout["method"],
                                                               "angle": round(angle, 3)},
                                           compare_regions), encoding="utf-8")
        os.replace(ctmp, cdir / f"page_{page_no:03d}.html")
        preview = None

    # ---- الكتابة: ملف نهائي واحد (عبر ملف مؤقت كي لا يبقى ملف ناقص عند الانقطاع) ----
    final = out_dir / f"final_page_{page_no:03d}.txt"
    tmp = final.with_suffix(".tmp")
    tmp.write_text("\n\n".join(parts), encoding="utf-8")
    os.replace(tmp, final)

    seconds = round(time.time() - t0, 1)
    for r in region_rows:
        r["seconds"] = seconds
    return {"layout": layout, "angle": round(angle, 3), "rows": region_rows,
            "review": review, "fixes": fixes, "seconds": seconds}


# =========================================================
# 9. Light reports (تُكتب تدريجيًا، لا تُجمَّع في الذاكرة)
# =========================================================

REPORT_COLS = ["page", "region", "lines", "mean_conf", "review_items", "law_number_fixes",
               "cer", "wer", "numbers_recall", "articles_recall", "law_numbers_recall", "seconds"]


def append_reports(out_dir: Path, page_no: int, res: dict):
    csv_path = out_dir / "pages_report.csv"
    new = not csv_path.exists()
    with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=REPORT_COLS)
        if new:
            w.writeheader()
        w.writerows(res["rows"])

    with open(out_dir / "pages_meta.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"page": page_no, "layout": res["layout"], "skew_angle": res["angle"],
                            "seconds": res["seconds"], "law_number_log": res["fixes"]},
                           ensure_ascii=False) + "\n")

    if res["review"]:
        rv_path = out_dir / "review_needed.md"
        new = not rv_path.exists()
        with open(rv_path, "a", encoding="utf-8") as f:
            if new:
                f.write("# Lignes à relire manuellement\n\n"
                        "Raison : accord faible entre les variantes, confiance basse, "
                        "ou numéro de texte incohérent avec l'année.\n\n")
            for it in res["review"]:
                f.write(f"- p{it['page']}/{it['region']} y={it.get('y', '')} [{it['issue']}]: {it['text']}\n")


# =========================================================
# 10. Main
# =========================================================

def parse_pages(spec: str, n_pages: int) -> list[int]:
    """all | 2- | 3-5 | 2,5,7-9"""
    spec = spec.strip().lower()
    if spec == "all":
        return list(range(1, n_pages + 1))
    pages: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            pages.extend(range(int(a), (int(b) if b else n_pages) + 1))
        elif part:
            pages.append(int(part))
    bad = [p for p in pages if not 1 <= p <= n_pages]
    if bad:
        print(f"تخطّي صفحات خارج النطاق (1..{n_pages}): {bad}")
    return [p for p in dict.fromkeys(pages) if 1 <= p <= n_pages]


def main():
    ap = argparse.ArgumentParser(description="French OCR — production run (all pages, best pipeline)")
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--pages", default="all", help="all | 2- | 3-5 | 2,5,7-9 (ترقيم PDF يبدأ من 1)")
    ap.add_argument("--lang", default=DEFAULT_LANG,
                    help="لغة Tesseract (الافتراضي fra؛ يمكن fra+eng إن وُجدت كلمات إنجليزية)")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--variants", nargs="+", default=VARIANTS, choices=VARIANTS,
                    help="الافتراضي: النسخ الأربع. تقليلها يسرّع ويضعف الدمج")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--truth-dir", type=Path, default=DEFAULT_TRUTH)
    ap.add_argument("--tesseract-cmd", default=os.environ.get("TESSERACT_CMD"))
    ap.add_argument("--overwrite", action="store_true", help="أعد معالجة الصفحات المنجزة")
    ap.add_argument("--compare", action="store_true",
                    help="اكتب compare/page_XXX.html لكل صفحة: صورة الصفحة بجانب النص (كتل) للمقارنة")
    ap.add_argument("--compare-width", type=int, default=1600,
                    help="عرض صورة المقارنة بالبكسل (أكبر = أوضح وأثقل؛ ~300-500KB للصفحة)")
    ap.add_argument("--layout-debug", action="store_true",
                    help="احفظ صورة صغيرة لكل صفحة تُظهر الفاصل (تستهلك مساحة)")
    args = ap.parse_args()

    if not args.pdf.exists():
        raise FileNotFoundError(f"PDF not found: {args.pdf}")
    if not (args.tesseract_cmd or shutil.which("tesseract") or Path(WINDOWS_TESSERACT).exists()):
        raise RuntimeError("Tesseract غير موجود. مرر --tesseract-cmd أو عيّن TESSERACT_CMD.")

    tess = TesseractEngine(args.tesseract_cmd)
    installed = pytesseract.get_languages(config="")
    missing = [lg for lg in args.lang.split("+") if lg not in installed]
    if missing:
        raise RuntimeError(f"بيانات اللغة غير مثبتة في Tesseract: {missing} "
                           f"(مثلًا {missing[0]}.traineddata). المثبّت: {installed}")

    args.out.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(args.pdf)
    try:
        pages = parse_pages(args.pages, len(doc))

        def is_done(p: int) -> bool:
            if not (args.out / f"final_page_{p:03d}.txt").exists():
                return False
            return not args.compare or (args.out / "compare" / f"page_{p:03d}.html").exists()

        todo = [p for p in pages if args.overwrite or not is_done(p)]
        print(f"PDF: {args.pdf.name} ({len(doc)} صفحة) | لغة: {args.lang} | مطلوب {len(pages)} "
              f"| سيُعالَج {len(todo)} | متخطّى (منجز) {len(pages) - len(todo)}")
        print(f"Output: {args.out}")

        done, failed, t_start = 0, [], time.time()
        for i, p in enumerate(todo, 1):
            try:
                res = process_page(doc, p, tess, args, args.out)
                append_reports(args.out, p, res)
                done += 1
                lines = {r["region"]: r["lines"] for r in res["rows"]}
                avg = (time.time() - t_start) / i
                eta = avg * (len(todo) - i) / 60
                print(f"[{i}/{len(todo)}] page {p:>3}  {res['layout']['method']:<13} lines={lines} "
                      f"review={len(res['review'])}  {res['seconds']}s  ETA≈{eta:.1f} د")
            except Exception as ex:   # صفحة فاشلة لا توقف البقية
                failed.append(p)
                with open(args.out / "errors.log", "a", encoding="utf-8") as f:
                    f.write(f"page {p}: {type(ex).__name__}: {ex}\n")
                print(f"[{i}/{len(todo)}] page {p:>3}  FAILED: {ex}")
            finally:
                gc.collect()

        if args.compare and (args.out / "compare").exists():
            write_compare_index(args.out / "compare")
            print(f"\nالمقارنة: افتح {args.out / 'compare' / 'index.html'} في المتصفح")
        print(f"\nتم: {done} صفحة | فشل: {len(failed)} {failed if failed else ''}")
        print(f"التقارير: {args.out / 'pages_report.csv'} ، {args.out / 'review_needed.md'}")
        if failed:
            print("أعد تشغيل الأمر نفسه لإعادة محاولة الفاشلة (المنجز يُتخطّى). التفاصيل: errors.log")
    finally:
        doc.close()


if __name__ == "__main__":
    main()