"""
structure_legal_text.py — من مخرجات الـ OCR (final_page_XXX.txt) إلى ملف JSON قانوني منظَّم
=========================================================================================

ملف واحد مكتفٍ بنفسه (لا يحتاج أي ملف آخر). يقرأ مجلد final_page_XXX.txt ويكتب JSON يحوي:
  - document_metadata : النوع، الرقم، العنوان، الموضوع، الجهة، التواريخ الأساسية (key_dates)، المصدر
  - preamble          : الجهة، التأشيرات كمراجع منظّمة، صيغة الإصدار
  - tree              : شجرة متداخلة (باب > فصل > ...) وفي كل عنوان مواده
  - structure/articles: القوائم المسطّحة الكاملة (نص المادة، صفحتها، إشاراتها، حالة التحقق)
  - validation        : فجوات/تكرار/أرقام مشتبه بها مع اقتراح (دون تعديل نص OCR)

التشغيل (من مجلد المشروع):
  python structure_legal_text.py
  python structure_legal_text.py --input data/ocr/final --out data/structured
  python structure_legal_text.py --input data/ocr/final/final_page_012.txt     # صفحة واحدة (وضع جزئي)

المراحل داخل الملف: تنظيف الأسطر وإزالة ترويسة الصفحات -> تحديد حدود النصوص القانونية بالعناوين
-> هيكلة كل نص (ديباجة، أبواب، فصول، مواد) -> تحقق -> JSON.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "data" / "ocr" / "final"
DEFAULT_OUT = PROJECT_DIR / "data" / "structured"

# =========================================================
# 1. Text normalization (للمطابقة فقط؛ النص الأصلي يُحفظ كما هو)
# =========================================================

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")       # تشكيل + تطويل
_DIRECTION = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")  # علامات الاتجاه الخفية
_UNIFY = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي"})
_LEADING_JUNK = re.compile(r"^[\s\-–—•*|'\"“”«»]+")


def normalize_line(s: str) -> str:
    s = _DIRECTION.sub("", s).translate(_DIGITS)
    s = _DIACRITICS.sub("", s).translate(_UNIFY)
    s = _LEADING_JUNK.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


# =========================================================
# 2. Patterns
# =========================================================

# كل الأنماط أدناه تُطبَّق على النص بعد normalize_line (أ/إ/آ -> ا ، ى -> ي)
GREG = {"جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "افريل": 4, "ابريل": 4,
        "ماي": 5, "مايو": 5, "جوان": 6, "يونيو": 6, "جويلية": 7, "يوليو": 7, "اوت": 8,
        "غشت": 8, "اغسطس": 8, "سبتمبر": 9, "شتنبر": 9, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
HIJRI = {"محرم": 1, "صفر": 2, "ربيع الاول": 3, "ربيع الثاني": 4, "ربيع الاخر": 4,
         "جمادي الاولي": 5, "جمادي الثانية": 6, "جمادي الاخرة": 6, "رجب": 7, "شعبان": 8,
         "رمضان": 9, "شوال": 10, "ذو القعدة": 11, "ذو الحجة": 12}


def _alt(table: dict) -> str:
    return "|".join(r"\s+".join(map(re.escape, k.split()))
                    for k in sorted(table, key=len, reverse=True))


RE_HIJRI = re.compile(rf"(?P<d>\d{{1,2}}|اول)\s+(?P<m>{_alt(HIJRI)})\s+عام\s+(?P<y>\d{{4}})")
RE_GREG = re.compile(rf"(?P<d>\d{{1,2}}|اول)\s+(?P<m>{_alt(GREG)})\s+(?:سنة\s*)?\W{{0,2}}(?P<y>\d{{4}})")
RE_YEAR_SANA = re.compile(r"سنة\W{0,3}\d{4}")

# (الرمز, الاسم بالعربية, نمط). الترتيب مهم: الأخص قبل الأعم (قرار وزاري مشترك قبل قرار)
TYPES = [
    ("joint_ministerial_order", "قرار وزاري مشترك", r"قرار\s+وزاري\s+مشترك"),
    ("ministerial_order", "قرار وزاري", r"قرار\s+وزاري"),
    ("organic_law", "قانون عضوي", r"قانون\s+عضوي"),
    ("presidential_decree", "مرسوم رئاسي", r"مرسوم\s+رئاسي"),
    ("executive_decree", "مرسوم تنفيذي", r"مرسوم\s+تنفيذي"),
    ("legislative_decree", "مرسوم تشريعي", r"مرسوم\s+تشريعي"),
    ("decree", "مرسوم", r"مرسوم"),
    ("law", "قانون", r"قانون"),
    ("ordinance", "أمر", r"امر"),
    ("order", "قرار", r"قرار"),
    ("decision", "مقرر", r"مقرر"),
    ("regulation", "نظام", r"نظام"),
    ("circular", "منشور", r"منشور"),
    ("instruction", "تعليمة", r"تعليمة"),
]
NUMBERLESS_OK = {"order", "ministerial_order", "joint_ministerial_order", "decision"}

# رقم النص: "90 - 11" ويتحمل غياب الشرطة أو وجودها في آخر الرقم بسبب خلط OCR
NUM = r"\d{1,4}(?:\s*[-–—]?\s*\d{1,4})?(?:\s*[-–—])?"
TITLE_RE = re.compile(
    rf"^(?P<type>{'|'.join(p for _, _, p in TYPES)})"
    rf"(?P<mid>(?:\s+[^\d\s]+){{0,3}}?)"
    rf"(?:\s*رقم\s*(?P<num>{NUM}))?"
    rf"\s+مؤرخ\s+في\b"          # "مؤرخ" نكرة = عنوان؛ "المؤرخ" معرّفة = إشارة مرجعية
)

ROLES = r"(?:رئيس|وزير|وزراء|الوزير|والي|مدير|محافظ|المجلس|الامين|الهيئة|السلطة|اللجنة)"
STRONG_RE = re.compile(rf"^ان\s+{ROLES}")                      # "إن رئيس الجمهورية"
WEAK_RE = re.compile(r"^(?:و?بناء\s+علي|و?بمقتضي|المادة\s+(?:الاولي|1)\b)")
SIGN_RE = re.compile(r"^حرر\b")                                # "حرر بالجزائر في ..."
ANNEX_RE = re.compile(r"^(?:ال)?ملحق|^جدول")
HEADER_HINT = re.compile(r"العدد\s*\d+|الجريد\w*\s+الرسمي\w*\s+للجمهوري")
SUBJECT_RE = re.compile(r"(?:يتعلق|يتضمن|يحدد|يعدل|يتمم|يلغي|يرخص|يصادق|يقضي|يؤسس|ينشئ|يعين|ينظم|يخص|يوافق|يفوض)")

HEADING_VOCAB = ["قوانين", "اوامر", "مراسيم", "قرارات", "مقررات", "اراء", "مناشير", "اعلانات",
                 "بلاغات", "مداولات", "نصوص", "خاصة", "رئاسية", "تنفيذية", "تشريعية", "وزارية"]

ARTICLE_WORDS = {"الاولي": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5,
                 "السادسة": 6, "السابعة": 7, "الثامنة": 8, "التاسعة": 9, "العاشرة": 10}
RE_ARTICLE = re.compile(r"^المادة\s+(?:(?P<w>" + "|".join(ARTICLE_WORDS) + r")|(?P<n>\d{1,3}))(?!\d)")


def type_code_label(type_str: str) -> tuple[str, str]:
    for code, label, pat in TYPES:
        if re.fullmatch(pat, type_str):
            return code, label
    return "unknown", "?"


def is_heading(norm: str) -> bool:
    """عنوان قسم في الجريدة: "قوانين" / "مراسيم" / "قرارات، مقررات، آراء" ..."""
    tokens = re.findall(r"\w+", norm)
    if not tokens or len(tokens) > 5 or len(norm) > 40:
        return False

    def known(t: str) -> bool:
        return len(t) == 1 or any(difflib.SequenceMatcher(None, t, v).ratio() >= 0.8
                                  for v in HEADING_VOCAB)
    return all(known(t) for t in tokens)


# =========================================================
# 3. Building the line stream (header removal + page tracking)
# =========================================================

def read_pages(inputs: list[Path]) -> list[tuple[int, str]]:
    files: list[Path] = []
    for p in inputs:
        files += sorted(p.glob("final_page_*.txt")) if p.is_dir() else [p]
    if not files:
        raise FileNotFoundError("لا توجد ملفات final_page_*.txt في المسار المعطى")
    pages = []
    for i, f in enumerate(files):
        m = re.search(r"(\d+)", f.stem)
        pages.append((int(m.group(1)) if m else i + 1, f.read_text(encoding="utf-8")))
    return sorted(pages)


def parse_header(norms: list[str]) -> dict:
    """ترويسة الصفحة: تُقرأ من أول سطرين غير فارغين فقط (حتى لا نبتلع جملة من المتن)."""
    idx, seen = [], 0
    for i, n in enumerate(norms):
        if not n:
            continue
        seen += 1
        if seen > 2:
            break
        if HEADER_HINT.search(n):
            idx.append(i)
    text = " ".join(norms[i] for i in idx)
    issue = re.search(r"العدد\s*(\d{1,3})", text)
    hij = RE_HIJRI.search(text)
    rest = text
    for m in (issue, hij):
        if m:
            rest = rest.replace(m.group(0), " ")
    printed = re.search(r"(?<!\d)(\d{1,4})(?!\d)", rest)
    return {"idx": set(idx), "issue": int(issue.group(1)) if issue else None,
            "date_hijri": hij.group(0) if hij else None,
            "printed_page": int(printed.group(1)) if printed else None}


def build_stream(pages: list[tuple[int, str]]) -> tuple[list[dict], dict]:
    lines: list[dict] = []
    meta: dict[int, dict] = {}
    last = {"issue": None, "date_hijri": None}
    for pno, text in pages:
        raw = text.splitlines()
        norms = [normalize_line(r) for r in raw]
        h = parse_header(norms)
        meta[pno] = {
            "printed_page": h["printed_page"],
            "issue": h["issue"] or last["issue"],
            "date_hijri": h["date_hijri"] or last["date_hijri"],
            "header_found": bool(h["idx"]),
        }
        last = {"issue": meta[pno]["issue"], "date_hijri": meta[pno]["date_hijri"]}
        for i, (o, n) in enumerate(zip(raw, norms)):
            if not n or i in h["idx"]:
                continue
            lines.append({"orig": o.strip(), "norm": n, "page": pno,
                          "kind": "heading" if is_heading(n) else "body"})
    return lines, meta


# =========================================================
# 4. Boundary detection
# =========================================================

def has_context(lines: list[dict], i: int) -> bool:
    """هل يسبق السطر ما يدل على بداية نص جديد؟ (بداية الملف / عنوان قسم / توقيع نص سابق)"""
    if i == 0:
        return True
    seen, j = 0, i - 1
    while j >= 0 and seen < 4:
        if lines[j]["kind"] == "heading" or SIGN_RE.match(lines[j]["norm"]):
            return True
        if lines[j]["kind"] == "body":
            seen += 1
        j -= 1
    return all(l["kind"] == "heading" for l in lines[:i])


def find_candidates(lines: list[dict], min_score: float) -> list[dict]:
    out = []
    for i, l in enumerate(lines):
        if l["kind"] != "body":
            continue
        window = " ".join(x["norm"] for x in lines[i:i + 3] if x["kind"] == "body")
        m = TITLE_RE.match(window)
        if not m:
            continue
        code, label = type_code_label(m.group("type"))

        strong = weak = None
        for j in range(i + 1, min(len(lines), i + 9)):
            if lines[j]["kind"] != "body":
                continue
            # الديباجة تسبق أي توقيع أو عنوان آخر؛ ما بعدهما يخص نصًا تاليًا
            if SIGN_RE.match(lines[j]["norm"]) or TITLE_RE.match(
                    " ".join(x["norm"] for x in lines[j:j + 3] if x["kind"] == "body")):
                break
            if STRONG_RE.match(lines[j]["norm"]):
                strong = j - i
                break
            if weak is None and WEAK_RE.match(lines[j]["norm"]):
                weak = j - i
        ctx = has_context(lines, i)

        score = 0.5
        score += 0.2 if m.group("num") else (0.1 if code in NUMBERLESS_OK else 0.0)
        score += 0.2 if strong else (0.1 if weak else 0.0)
        score += 0.1 if ctx else 0.0
        accepted = bool(strong or weak or ctx) and score >= min_score
        out.append({"line": i, "page": l["page"], "type": code, "type_label": label,
                    "num_raw": m.group("num"), "window": window, "strong_rel": strong,
                    "weak_rel": weak, "context": ctx, "score": round(score, 2),
                    "accepted": accepted, "text": l["orig"]})
    return out


def trim_segment(lines: list[dict], s: int, nxt: int):
    """
    نهاية النص: سطر التوقيع "حرر بالجزائر في ..." + سطور الموقّع القصيرة (بلا أرقام).
    ما يتلو ذلك حتى العنوان التالي لا يُنسب للنص (يذهب إلى unassigned) إلا إن كان ملحقًا.
    """
    sig = next((k for k in range(s + 1, nxt)
                if lines[k]["kind"] == "body" and SIGN_RE.match(lines[k]["norm"])), None)
    if sig is None:
        end = nxt
        while end - 1 > s and lines[end - 1]["kind"] == "heading":
            end -= 1
        return end, None

    j = sig + 1
    # التاريخ قد يمتد إلى السطر التالي
    if (not RE_YEAR_SANA.search(lines[sig]["norm"]) and j < nxt and lines[j]["kind"] == "body"
            and RE_YEAR_SANA.search(lines[j]["norm"])):
        j += 1
    signer = []
    while j < nxt and len(signer) < 4:
        L = lines[j]
        if (L["kind"] != "body" or len(L["norm"]) > 45 or re.search(r"\d", L["norm"])
                or STRONG_RE.match(L["norm"])):
            break
        signer.append(j)
        j += 1
    end = j
    if end < nxt and lines[end]["kind"] == "body" and ANNEX_RE.match(lines[end]["norm"]):
        end = nxt  # الملحق جزء من النص
    return end, {"line": sig, "signer": signer}


# =========================================================
# 5. Metadata extraction
# =========================================================

def _date(m: re.Match, table: dict, with_year: bool = True) -> dict:
    day = 1 if m.group("d") == "اول" else int(m.group("d"))
    month = table[" ".join(m.group("m").split())]
    year = int(m.group("y"))
    d = {"text": m.group(0), "day": day, "month": month, "year": year}
    if table is GREG and 1 <= day <= 31:
        d["iso"] = f"{year:04d}-{month:02d}-{day:02d}"
    return d


def parse_number(num_raw: str | None, greg_year: int | None) -> dict | None:
    """الصيغة القانونية: السنة - التسلسل (88-02). السنة تطابق آخر خانتين من السنة الميلادية."""
    if not num_raw:
        return None
    d = re.findall(r"\d+", num_raw)
    if not d:
        return None
    if len(d) == 1:
        return {"canonical": d[0], "reason": "single"}
    a, b, reason = d[0], d[1], "no_year"
    if greg_year:
        yy = greg_year % 100
        if int(a) == yy:
            reason = "ok"
        elif int(b) == yy:
            a, b, reason = b, a, "swapped"
        else:
            reason = "year_mismatch"
    return {"canonical": f"{a}-{b}", "year2": a, "serial": b, "reason": reason}


def article_stats(seg: list[dict]) -> dict:
    nums = []
    for l in seg:
        m = RE_ARTICLE.match(l["norm"])
        if m:
            nums.append(ARTICLE_WORDS[m.group("w")] if m.group("w") else int(m.group("n")))
    uniq = sorted(set(nums))
    missing = [n for n in range(1, uniq[-1] + 1) if n not in set(uniq)] if uniq and uniq[-1] <= 500 else []
    return {"count": len(uniq), "first": uniq[0] if uniq else None,
            "last": uniq[-1] if uniq else None, "missing": missing}


def extract_metadata(lines: list[dict], s: int, end: int, cand: dict, sig: dict | None,
                     page_meta: dict, section: str | None) -> dict:
    seg = [l for l in lines[s:end] if l["kind"] == "body"]
    n_title = min(cand["strong_rel"] or 3, 3)
    title = seg[:max(1, n_title)]
    title_norm = " ".join(l["norm"] for l in title)
    title_orig = " ".join(l["orig"] for l in title)

    hij = RE_HIJRI.search(title_norm)
    greg = RE_GREG.search(title_norm, hij.end() if hij else 0) or RE_GREG.search(title_norm)
    greg_d = _date(greg, GREG) if greg else None
    number = parse_number(cand["num_raw"], greg_d["year"] if greg_d else None)

    sm = SUBJECT_RE.search(title_orig)
    subject = title_orig[sm.start():].strip(" .،") if sm else None

    authority = None
    if cand["strong_rel"] is not None:
        pre = lines[cand["line"] + cand["strong_rel"]]["orig"]
        authority = re.sub(r"^[\s\-–—]*[إأا]ن\s+", "", pre).strip(" ،,.")

    signature = None
    if sig:
        sig_norm = lines[sig["line"]]["norm"]
        nxt_norm = lines[sig["line"] + 1]["norm"] if sig["line"] + 1 < len(lines) else ""
        sg = RE_GREG.search(sig_norm) or RE_GREG.search(sig_norm + " " + nxt_norm)
        signature = {"text": lines[sig["line"]]["orig"],
                     "date": _date(sg, GREG) if sg else None,
                     "signers": [lines[k]["orig"] for k in sig["signer"]]}

    pages = sorted({l["page"] for l in seg})
    start_page = pages[0]
    pm = page_meta.get(start_page, {})
    arts = article_stats(seg)

    warnings = []
    if not sig:
        warnings.append("no_signature")
    if number is None and cand["type"] not in NUMBERLESS_OK:
        warnings.append("no_number")
    if number and number["reason"] in ("year_mismatch", "no_year"):
        warnings.append(f"number_{number['reason']}")
    if not hij and not greg_d:
        warnings.append("no_date")
    if cand["strong_rel"] is None:
        warnings.append("no_preamble")
    if arts["missing"]:
        warnings.append(f"missing_articles:{arts['missing']}")
    confidence = cand["score"] - 0.1 * ("no_signature" in warnings) - 0.1 * ("no_date" in warnings)

    return {
        "type": {"code": cand["type"], "label": cand["type_label"]},
        "number": number,
        "year": greg_d["year"] if greg_d else None,
        "date_hijri": _date(hij, HIJRI) if hij else None,
        "date_gregorian": greg_d,
        "title": title_orig,
        "subject": subject,
        "issuing_authority": authority,
        "signature": signature,
        "section": section,
        "source": {
            "gazette_issue": pm.get("issue"),
            "gazette_date_hijri": pm.get("date_hijri"),
            "pdf_pages": [pages[0], pages[-1]],
            "printed_pages": [page_meta.get(pages[0], {}).get("printed_page"),
                              page_meta.get(pages[-1], {}).get("printed_page")],
        },
        "articles": arts,
        "n_lines": len(seg),
        "boundary_score": cand["score"],
        "confidence": round(max(0.0, min(1.0, confidence)), 2),
        "warnings": warnings,
    }


# =========================================================
# 6. Split
# =========================================================

def split_gazette(pages: list[tuple[int, str]], min_score: float = 0.7) -> dict:
    lines, page_meta = build_stream(pages)
    cands = find_candidates(lines, min_score)
    starts = [c for c in cands if c["accepted"]]

    texts, unassigned = [], []

    def add_unassigned(a: int, b: int, reason: str):
        body = [l for l in lines[a:b] if l["kind"] == "body"]
        if body:
            unassigned.append({"reason": reason, "pages": sorted({l["page"] for l in body}),
                               "lines": [l["orig"] for l in body]})

    first = starts[0]["line"] if starts else len(lines)
    add_unassigned(0, first, "before_first_title (تتمة نص من صفحات سابقة؟)")

    for k, c in enumerate(starts):
        s = c["line"]
        nxt = starts[k + 1]["line"] if k + 1 < len(starts) else len(lines)
        end, sig = trim_segment(lines, s, nxt)
        section = next((lines[j]["orig"] for j in range(s, -1, -1) if lines[j]["kind"] == "heading"), None)
        meta = extract_metadata(lines, s, end, c, sig, page_meta, section)
        meta["text_lines"] = [l["orig"] for l in lines[s:end] if l["kind"] == "body"]
        meta["line_pages"] = [l["page"] for l in lines[s:end] if l["kind"] == "body"]
        texts.append(meta)
        add_unassigned(end, nxt, "after_signature_or_between_texts")

    return {"texts": texts, "unassigned": unassigned, "candidates": cands, "pages": page_meta}


# =========================================================
# 1. Patterns (تُطبَّق على النص الموحَّد: أ/إ/آ -> ا ، ى -> ي)
# =========================================================

ORD = {"الاولي": 1, "الاول": 1, "الثانية": 2, "الثاني": 2, "الثالثة": 3, "الثالث": 3,
       "الرابعة": 4, "الرابع": 4, "الخامسة": 5, "الخامس": 5, "السادسة": 6, "السادس": 6,
       "السابعة": 7, "السابع": 7, "الثامنة": 8, "الثامن": 8, "التاسعة": 9, "التاسع": 9,
       "العاشرة": 10, "العاشر": 10}
_ORD_ALT = "|".join(sorted(ORD, key=len, reverse=True))

# المستويات من الأعلى إلى الأدنى
HEADINGS = {"الكتاب": ("book", 1), "الجزء": ("division", 2), "الباب": ("part", 3),
            "الفصل": ("chapter", 4), "القسم": ("section", 5), "الفرع": ("subsection", 6),
            "المبحث": ("topic", 5), "المطلب": ("subtopic", 6)}
HEADING_RE = re.compile(
    rf"^(?P<kw>{'|'.join(HEADINGS)})\s+(?P<num>{_ORD_ALT}|\d{{1,3}}|التمهيدي)(?P<mk>\s+مكرر)?"
    r"(?:\s*[:：\-–]\s*(?P<rest>.+)|\s+(?P<rest2>.+))?$")
HEADING_STOP_FIRST = {"من", "في", "و", "هذا", "هذه", "اعلاه", "ادناه", "المذكور", "المذكورة",
                      "يتضمن", "يحدد", "تطبق", "يطبق", "الي", "علي"}

ARTICLE_RE = re.compile(
    rf"^المادة\s+(?:(?P<w>{_ORD_ALT})|(?P<n>\d{{1,4}}))(?!\d)(?P<suffix>\s+مكرر(?:\s+\d+)?)?"
    r"(?P<sep>\s*[:：\-–.؛،,;ء])?(?P<rest>.*)$")
# كلمات تدل على أن "المادة N" في أول السطر إشارة مرجعية لا بداية مادة
REF_WORDS = {"من", "اعلاه", "ادناه", "المذكورة", "المذكوره", "السالفة", "السابقة", "و", "او",
             "الي", "وما", "بعدها"}
ENACT_RE = re.compile(r"^(?:يصدر|يرسم|يقرر|يقرران|يرسمان|يامر)\b")
ANNEX_RE = re.compile(r"^(?:ال)?ملحق|^جدول")

# أنماط الأنواع للإشارات (المعرَّفة): "المرسوم الرئاسي" = ال + نمط النوع مع ال قبل كل كلمة لاحقة
_TYPE_DEF = "|".join(p.replace(r"\s+", r"\s+(?:ال)?") for _, _, p in TYPES)
RE_DOC_REF = re.compile(rf"(?:لل|ال|ل)?(?P<type>{_TYPE_DEF})\s+رقم\s*(?P<num>{NUM})")
RE_ART_REF = re.compile(r"(?:المادة|المواد)\s+(?P<arts>\d{1,4}(?:\s*(?:و|،|,)\s*\d{1,4})*)")
RE_EXT_TAIL = re.compile(
    rf"^\s*(?:مكرر\s*\d*\s*)?من\s+(?:ال)?(?:(?P<const>دستور)|(?P<type>{_TYPE_DEF})"
    rf"(?:\s+رقم\s*(?P<num>{NUM}))?)")


def type_code(type_str: str) -> str:
    plain = " ".join(w[2:] if w.startswith("ال") and len(w) > 2 else w for w in type_str.split())
    for code, _, pat in TYPES:
        if re.fullmatch(pat, plain):
            return code
    return "unknown"


def digits(s: str | None) -> str | None:
    d = re.findall(r"\d+", s or "")
    return "-".join(d) if d else None


# =========================================================
# 2. Loading
# =========================================================

def load_lines(txt: Path) -> tuple[list[dict], dict | None, bool]:
    """يعيد (الأسطر مع صفحاتها، بيانات المقسّم إن وُجدت، هل النص كامل)."""
    raw = [l for l in txt.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    meta, pages = None, None
    side = txt.with_suffix(".json")
    if side.exists():
        meta = json.loads(side.read_text(encoding="utf-8"))
        pages = meta.get("line_pages")
    fp = re.search(r"final_page_(\d+)", txt.name)
    default_page = int(fp.group(1)) if fp else None
    if not pages or len(pages) != len(raw):
        if pages:
            print(f"  ! عدد أسطر الصفحات لا يطابق النص في {txt.name}؛ استُخدمت صفحة افتراضية")
        pages = [default_page] * len(raw)
    lines = [{"orig": o.strip(), "norm": normalize_line(o), "page": p} for o, p in zip(raw, pages)]
    if meta is None:  # صفحة OCR مفردة: أسقط ترويسة الجريدة (أول سطرين) حتى لا تدخل في النص
        lines = [L for i, L in enumerate(lines) if not (i < 2 and HEADER_HINT.search(L["norm"]))]
    return lines, meta, meta is not None


# =========================================================
# 3. Line-level matchers
# =========================================================

def match_heading(norm: str) -> dict | None:
    m = HEADING_RE.match(norm)
    if not m:
        return None
    rest = m.group("rest")
    rest2 = m.group("rest2")
    if rest is None and rest2:
        words = rest2.split()
        if words[0].strip("،,.:") in HEADING_STOP_FIRST or len(words) > 8:
            return None  # "الفصل الاول من الباب الثاني يتناول ..." = جملة في المتن
        rest = rest2
    kw = m.group("kw")
    num = m.group("num")
    return {"label": kw, "type": HEADINGS[kw][0], "level": HEADINGS[kw][1],
            "number_raw": num + (m.group("mk") or ""),
            "number": ORD.get(num) if num in ORD else (int(num) if num.isdigit() else None),
            "rest": rest}


def accept_article(m: re.Match, prev: int | None) -> tuple[bool, str]:
    if m.group("sep"):
        return True, "separator"
    rest = m.group("rest").strip()
    first = rest.split()[0].strip("،,.:;") if rest else ""
    if first in REF_WORDS:
        return False, "reference_word"
    n = ORD[m.group("w")] if m.group("w") else int(m.group("n"))
    if prev is None or n == prev + 1:
        return True, "sequence"
    return False, "no_separator_not_sequential"


_HEADING_PREFIX = re.compile(
    r"^[\s\-–—•*|'\"“”«»]*المادة\s+\S+(?:\s+مكرر(?:\s+\d+)?)?\s*[:：\-–.؛،,;ء]?\s*")


def strip_article_heading(orig: str) -> str:
    return _HEADING_PREFIX.sub("", orig, count=1).strip()


# =========================================================
# 4. Preamble: visas, references
# =========================================================

def parse_visa(raw: str) -> dict:
    n = normalize_line(raw)
    refs = []
    for k, m in enumerate(RE_DOC_REF.finditer(n)):
        tail = n[m.end(): m.end() + 160].split("رقم")[0]
        hij, greg = RE_HIJRI.search(tail), RE_GREG.search(tail)
        gd = _date(greg, GREG) if greg else None
        role = "main" if k == 0 else (
            "amended_by_main" if re.search(r"المعدل|المتمم", n[max(0, m.start() - 40): m.start()])
            else "related")
        refs.append({"type": type_code(m.group("type")),
                     "number": parse_number(m.group("num"), gd["year"] if gd else None),
                     "date_hijri": _date(hij, HIJRI) if hij else None,
                     "date_gregorian": gd, "role": role})
    if "الدستور" in n:
        am = re.search(r"(?:المواد|المادة)\s+([\d\sو،,]+)", n)
        refs.append({"type": "constitution",
                     "articles": [int(x) for x in re.findall(r"\d+", am.group(1))] if am else []})
    return {"raw": raw, "references": refs}


def extract_references(text: str) -> dict:
    n = normalize_line(text)
    internal, external = [], []
    for m in RE_ART_REF.finditer(n):
        arts = [int(x) for x in re.findall(r"\d+", m.group("arts"))]
        t = RE_EXT_TAIL.match(n[m.end(): m.end() + 90])
        if t:
            doc = ({"type": "constitution", "number": None} if t.group("const")
                   else {"type": type_code(t.group("type")), "number": digits(t.group("num"))})
            external.append({"articles": arts, "document": doc})
        else:
            internal.extend(arts)
    cited, seen = [], set()
    for m in RE_DOC_REF.finditer(n):
        key = (type_code(m.group("type")), digits(m.group("num")))
        if key not in seen:
            seen.add(key)
            cited.append({"type": key[0], "number_raw": key[1]})
    return {"internal_articles": sorted(set(internal)), "external_articles": external,
            "cited_documents": cited}


# =========================================================
# 5. Main parser (آلة حالات: header -> preamble -> body -> closing -> annex)
# =========================================================

def parse_document(lines: list[dict], doc_id: str, full_text: bool) -> dict:
    n = len(lines)

    def is_struct_start(i: int) -> bool:
        if match_heading(lines[i]["norm"]):
            return True
        m = ARTICLE_RE.match(lines[i]["norm"])
        return bool(m and (m.group("sep") or m.group("w")))

    first_struct = next((i for i in range(n) if is_struct_start(i)), n)

    # ---- الترويسة والديباجة ----
    issuer = next((i for i in range(first_struct) if STRONG_RE.match(lines[i]["norm"])), None)
    enact = None
    if issuer is not None:
        enact = next((i for i in range(issuer + 1, first_struct)
                      if ENACT_RE.match(lines[i]["norm"]) and len(lines[i]["norm"].split()) <= 8), None)
    header_end = issuer if issuer is not None else first_struct
    pre_end = (enact + 1) if enact is not None else first_struct
    header_lines = lines[:header_end]
    leading: list[dict] = []
    if issuer is None and not full_text:   # صفحة وسطى: ما قبل أول مادة هو تتمة لمادة سابقة
        leading = [{"reason": "continuation_from_previous_page", "line": L["orig"], "page": L["page"]}
                   for L in header_lines]
        header_lines = []

    visas, preamble_pages = [], []
    if issuer is not None:
        group: list[dict] = []
        for L in lines[issuer + 1: enact if enact is not None else first_struct]:
            if re.match(r"^[\s]*[-–—•]", L["orig"]) and group:
                visas.append(group)
                group = []
            group.append(L)
        if group:
            visas.append(group)
        preamble_pages = sorted({L["page"] for L in lines[issuer:pre_end] if L["page"]})

    unattached = leading + [{"reason": "between_preamble_and_body", "line": L["orig"], "page": L["page"]}
                            for L in lines[pre_end:first_struct]]

    # ---- الجسم: أبواب ومواد ----
    structure: list[dict] = []
    stack: list[dict] = []
    articles: list[dict] = []
    rejected: list[dict] = []
    title_target: dict | None = None
    current: dict | None = None
    prev_num: int | None = None
    closing: list[dict] = []
    annex: list[dict] = []
    mode = "body"

    for i in range(first_struct, n):
        L = lines[i]
        norm = L["norm"]

        if mode == "annex":
            annex.append(L)
            continue
        if mode == "closing":
            (annex if ANNEX_RE.match(norm) else closing).append(L)
            if ANNEX_RE.match(norm):
                mode = "annex"
            continue
        if SIGN_RE.match(norm) and (current is not None or articles):
            mode, current, title_target = "closing", None, None
            closing.append(L)
            continue

        h = match_heading(norm)
        if h:
            while stack and stack[-1]["level"] >= h["level"]:
                stack.pop()
            node = {"id": f"{doc_id}_h{len(structure) + 1:03d}", "type": h["type"], "label": h["label"],
                    "level": h["level"], "number": h["number"], "number_raw": h["number_raw"],
                    "title": h["rest"] or "", "title_lines": 1 if h["rest"] else 0,
                    "parent_id": stack[-1]["id"] if stack else None,
                    "source_page": L["page"]}
            structure.append(node)
            stack.append(node)
            title_target, current = node, None
            continue

        a = ARTICLE_RE.match(norm)
        if a:
            ok, why = accept_article(a, prev_num)
            if ok:
                num = ORD[a.group("w")] if a.group("w") else int(a.group("n"))
                suffix = a.group("suffix").strip() if a.group("suffix") else None
                current = {"article_number": num, "suffix": suffix,
                           "number_raw": a.group("w") or a.group("n"), "heading_style": why,
                           "hierarchy_ids": [s["id"] for s in stack],
                           "_lines": [dict(L, orig=strip_article_heading(L["orig"]))]}
                articles.append(current)
                title_target = None
                if suffix is None:
                    prev_num = num
                continue
            rejected.append({"line": L["orig"], "page": L["page"], "reason": why})

        # استمرار: نص مادة، أو وصف عنوان، أو سطر يتيم
        if current is not None:
            current["_lines"].append(L)
        elif title_target is not None and title_target["title_lines"] < 3 and len(L["orig"]) <= 70:
            title_target["title"] = (title_target["title"] + " " + L["orig"]).strip()
            title_target["title_lines"] += 1
        else:
            unattached.append({"reason": "text_before_first_article", "line": L["orig"], "page": L["page"]})

    # ---- بناء المواد ----
    by_id = {s["id"]: s for s in structure}
    used_ids: dict[str, int] = {}
    out_articles = []
    for a in articles:
        ls = a.pop("_lines")
        raw = "\n".join(l["orig"] for l in ls).strip()
        text = " ".join(raw.split())
        pages = [l["page"] for l in ls if l["page"]]
        base = f"{doc_id}_art_{a['article_number']}" + (f"_{a['suffix'].replace(' ', '_')}" if a["suffix"] else "")
        used_ids[base] = used_ids.get(base, 0) + 1
        aid = base if used_ids[base] == 1 else f"{base}_dup{used_ids[base]}"
        out_articles.append({
            "id": aid, **a,
            "text": text, "text_raw": raw,
            "hierarchy": [{k: by_id[h][k] for k in ("id", "type", "label", "number", "title")}
                          for h in a["hierarchy_ids"]],
            "source_pages": [min(pages), max(pages)] if pages else None,
            "references": extract_references(text),
            "issues": [],
        })

    validation = validate_articles(out_articles, full_text)

    for s in structure:
        nums = [x["article_number"] for x in out_articles if s["id"] in x["hierarchy_ids"] and not x["suffix"]]
        s["first_article"], s["last_article"] = (min(nums), max(nums)) if nums else (None, None)
        del s["title_lines"]

    return {
        "header_raw": "\n".join(l["orig"] for l in header_lines),
        "preamble": {
            "issuer": re.sub(r"^[\s\-–—]*[إأا]ن\s+", "", lines[issuer]["orig"]).strip(" ،,.") if issuer is not None else None,
            "visas": [{"index": k + 1, "page": g[0]["page"], **parse_visa(" ".join(l["orig"] for l in g))}
                      for k, g in enumerate(visas)],
            "enacting_formula": lines[enact]["orig"] if enact is not None else None,
            "text": "\n".join(l["orig"] for l in lines[issuer:pre_end]) if issuer is not None else "",
            "source_pages": preamble_pages,
            "validation_status": "ok" if (issuer is not None and enact is not None) else "needs_review",
        },
        "structure": structure,
        "articles": out_articles,
        "closing": {"text": "\n".join(l["orig"] for l in closing),
                    "lines": [l["orig"] for l in closing]} if closing else None,
        "annex_text": "\n".join(l["orig"] for l in annex) or None,
        "unattached_lines": unattached,
        "validation": validation,
        "_stats": {"lines_total": n, "rejected": rejected},
    }


# =========================================================
# 6. Validation (بدل "pending")
# =========================================================

def validate_articles(arts: list[dict], full_text: bool) -> dict:
    nums = [a["article_number"] if not a["suffix"] else None for a in arts]
    prev: int | None = None
    missing, duplicates, suspects, out_of_order = [], [], [], []

    for i, a in enumerate(arts):
        if a["suffix"]:           # "مكرر" لا يدخل في التسلسل
            continue
        k = a["article_number"]
        nxt = next((x for x in nums[i + 1:] if x is not None), None)
        if prev is None:
            if full_text and k != 1:
                a["issues"].append({"code": "first_article_not_1", "detail": f"first={k}"})
            prev = k
        elif k == prev + 1:
            prev = k
        elif k == prev:
            a["issues"].append({"code": "duplicate_number", "detail": str(k)})
            duplicates.append(k)
        elif nxt is not None and nxt == prev + 2:
            a["issues"].append({"code": "suspect_number", "detail": f"found={k}",
                                "suggested_number": prev + 1})
            suspects.append({"found": k, "suggested": prev + 1, "article_id": a["id"]})
            prev = prev + 1
        elif k > prev + 1:
            gap = list(range(prev + 1, k))
            a["issues"].append({"code": "gap_before", "detail": f"missing={gap}"})
            missing.extend(gap)
            prev = k
        else:
            a["issues"].append({"code": "out_of_order", "detail": f"{k} after {prev}"})
            out_of_order.append(k)
        if not a["text"]:
            a["issues"].append({"code": "empty_text"})
        elif len(a["text"]) < 15:
            a["issues"].append({"code": "short_text", "detail": a["text"]})
        a["validation_status"] = "needs_review" if a["issues"] else "ok"

    for a in arts:
        if a["suffix"]:
            a["validation_status"] = "ok"
        a.setdefault("validation_status", "ok")

    real = [x for x in nums if x is not None]
    flagged = sum(a["validation_status"] != "ok" for a in arts)
    return {"articles_count": len(arts), "first_article": real[0] if real else None,
            "last_article": real[-1] if real else None, "missing_numbers": missing,
            "duplicate_numbers": duplicates, "suspect_numbers": suspects,
            "out_of_order": out_of_order, "articles_needing_review": flagged,
            "status": "ok" if not flagged else "needs_review"}


# =========================================================
# 7. Output: nested tree + driver
# =========================================================

def build_tree(structure: list[dict], articles: list[dict]) -> dict:
    """
    شجرة متداخلة: الباب يحوي الفصول، والفصل يحوي مواده.
    المواد التي لا تحت أي عنوان تبقى في articles على مستوى الجذر.
    (articles المسطّحة تبقى هي المرجع الكامل؛ الشجرة تحمل نسخة مختصرة لتسهيل القراءة.)
    """
    nodes = {s["id"]: {"id": s["id"], "type": s["type"], "label": s["label"], "number": s["number"],
                       "title": s["title"], "source_page": s["source_page"],
                       "articles": [], "children": []} for s in structure}
    root: dict = {"children": [], "articles": []}
    for s in structure:
        parent = nodes.get(s["parent_id"]) if s["parent_id"] else None
        (parent["children"] if parent else root["children"]).append(nodes[s["id"]])
    for a in articles:
        slim = {k: a[k] for k in ("id", "article_number", "suffix", "text", "source_pages",
                                  "validation_status")}
        if a["issues"]:
            slim["issues"] = a["issues"]
        target = nodes[a["hierarchy_ids"][-1]]["articles"] if a["hierarchy_ids"] else root["articles"]
        target.append(slim)
    return root


def build_document(lines: list[dict], side: dict | None, full_text: bool, source_name: str,
                   fallback_id: str) -> dict:
    if side and side.get("number"):
        doc_id = f"{side['type']['code']}_{side['number']['canonical'].replace('-', '_')}"
    elif side:
        iso = ((side.get("date_gregorian") or {}).get("iso") or str(side.get("year") or "")).replace("-", "_")
        doc_id = f"{side['type']['code']}_{iso}".strip("_")
    else:
        doc_id = fallback_id

    parsed = parse_document(lines, doc_id, full_text)
    stats = parsed.pop("_stats")

    meta = {"law_id": doc_id, "source_file": source_name, "language": "ar"}
    if side:
        for k in ("type", "number", "year", "date_hijri", "date_gregorian", "title", "subject",
                  "issuing_authority", "section", "source", "signature"):
            meta[k] = side.get(k)
        meta["splitter_confidence"] = side.get("confidence")
        meta["splitter_warnings"] = side.get("warnings", [])
        src = side.get("source") or {}
        sig_date = (side.get("signature") or {}).get("date") or {}
        meta["key_dates"] = {   # التواريخ الأساسية في مكان واحد
            "text_date_hijri": (side.get("date_hijri") or {}).get("text"),
            "text_date_gregorian": (side.get("date_gregorian") or {}).get("iso"),
            "signature_date_gregorian": sig_date.get("iso"),
            "gazette_issue": src.get("gazette_issue"),
            "gazette_date_hijri": src.get("gazette_date_hijri"),
        }
    else:
        meta["note"] = "no splitter metadata (single OCR page, partial mode)"

    return {
        "document_metadata": meta,
        "header_raw": parsed.pop("header_raw"),
        "preamble": parsed.pop("preamble"),
        "tree": build_tree(parsed["structure"], parsed["articles"]),
        **parsed,
        "processing_info": {
            "pipeline": "Legal Document Structuring v2",
            "input_type": "split_text" if side else "ocr_page",
            "ocr_text_modified": False,
            "text_normalization": "whitespace_only (text_raw keeps original line breaks)",
            "lines_total": stats["lines_total"],
            "articles_count": len(parsed["articles"]),
            "structure_nodes": len(parsed["structure"]),
            "unattached_lines_count": len(parsed["unattached_lines"]),
            "rejected_article_starts": stats["rejected"],
        },
    }


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def process_file(txt: Path, out_dir: Path) -> dict:
    """نص واحد (من المقسّم) أو صفحة OCR مفردة."""
    lines, side, full_text = load_lines(txt)
    doc = build_document(lines, side, full_text, txt.name,
                         re.sub(r"\W+", "_", txt.stem).strip("_") or "document")
    out = out_dir / f"{txt.stem}_structured.json"
    write_json(out, doc)
    return {"doc": doc, "out": out}


def process_gazette(pages_dir: Path, out_dir: Path) -> list[dict]:
    """من مجلد final_page_XXX.txt إلى JSON لكل نص قانوني، بأمر واحد (تقسيم ثم هيكلة)."""
    pages = read_pages([pages_dir])
    result = split_gazette(pages)
    outs = []
    if not result["texts"]:
        # لم يُعثر على عنوان نص قانوني (مثلًا شوّهه OCR): نعالج كل الصفحات كوثيقة واحدة بوضع جزئي
        print("تنبيه: لم يُعثر على عنوان نص قانوني؛ سيُعالَج كل المحتوى كوثيقة واحدة بلا بيانات وصفية.")
        stream, _ = build_stream(pages)
        body = [l for l in stream if l["kind"] == "body"]
        doc = build_document(body, None, False, f"{pages_dir.name} / all pages", "document_01")
        out = out_dir / "01_document.json"
        write_json(out, doc)
        outs.append({"doc": doc, "out": out})
    for i, t in enumerate(result["texts"], 1):
        lines = [{"orig": o.strip(), "norm": normalize_line(o), "page": p}
                 for o, p in zip(t["text_lines"], t["line_pages"])]
        side = {k: v for k, v in t.items() if k not in ("text_lines", "line_pages")}
        doc = build_document(lines, side, True, f"{pages_dir.name} / text {i}", f"text_{i:02d}")
        out = out_dir / f"{i:02d}_{doc['document_metadata']['law_id']}.json"
        write_json(out, doc)
        outs.append({"doc": doc, "out": out})
    if result["unassigned"]:
        write_json(out_dir / "unassigned_blocks.json", result["unassigned"])
    write_json(out_dir / "index.json", [
        {"file": o["out"].name, "law_id": o["doc"]["document_metadata"]["law_id"],
         "type": (o["doc"]["document_metadata"].get("type") or {}).get("label"),
         "pdf_pages": (o["doc"]["document_metadata"].get("source") or {}).get("pdf_pages"),
         "articles": o["doc"]["validation"]["articles_count"],
         "validation": o["doc"]["validation"]["status"]} for o in outs])
    return outs


def report(doc: dict, out: Path, label: str):
    v = doc["validation"]
    print(f"\n== {label}  ->  {out.name}")
    print(f"   id={doc['document_metadata']['law_id']}  مواد={v['articles_count']}  "
          f"عناوين={len(doc['structure'])}  تأشيرات={len(doc['preamble']['visas'])}  "
          f"أسطر يتيمة={len(doc['unattached_lines'])}")
    print(f"   التحقق: {v['status']}  (تحتاج مراجعة: {v['articles_needing_review']})")
    if v["suspect_numbers"]:
        print(f"   أرقام مشتبه بها: {v['suspect_numbers']}")
    if v["missing_numbers"]:
        print(f"   أرقام مفقودة: {v['missing_numbers']}")
    rej = doc["processing_info"]["rejected_article_starts"]
    if rej:
        print(f"   بدايات مواد مرفوضة (عُدّت إشارات مرجعية): {len(rej)}")


def main():
    ap = argparse.ArgumentParser(description="Structure legal text(s) into preamble / tree / articles JSON")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                    help="مجلد final_page_XXX.txt (الافتراضي data/ocr/final) | ملف .txt واحد")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):   # كي لا تفشل الطباعة العربية في طرفية ويندوز
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not args.input.exists():
        raise FileNotFoundError(f"المسار غير موجود: {args.input}")

    if args.input.is_dir() and list(args.input.glob("final_page_*.txt")):
        print(f"وضع الجريدة: تقسيم ثم هيكلة من {args.input}")
        for o in process_gazette(args.input, args.out):
            report(o["doc"], o["out"], o["doc"]["document_metadata"]["source_file"])
        print(f"\nالفهرس: {args.out / 'index.json'}")
        return

    files = sorted(args.input.glob("*.txt")) if args.input.is_dir() else [args.input]
    if not files:
        raise FileNotFoundError(f"لا توجد ملفات .txt في {args.input}")
    for f in files:
        r = process_file(f, args.out)
        report(r["doc"], r["out"], f.name)


if __name__ == "__main__":
    main()

    