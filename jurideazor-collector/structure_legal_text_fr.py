"""
structure_legal_text_fr.py — من مخرجات الـ OCR الفرنسي (final_page_XXX.txt) إلى JSON قانوني منظَّم
================================================================================================

نسخة فرنسية مستقلة تمامًا (لا تحتاج النسخة العربية ولا أي ملف آخر). شكل الـ JSON الناتج مطابق لشكل
النسخة العربية (document_metadata / preamble / tree / structure / articles / validation ...) كي يعمل
المحمِّل نفسه، مع إضافات تخص الفرنسية:

  - مواد بصيغة  Article 1er. — / Art. 2. — / Art. 12 bis. — / Art. 73-1. —  (suffix و sub_number)
  - تتبّع علامات الاقتباس « ... »: المادة المقتبسة داخل نص معدِّل (décret يعدّل مادة) لا تُعدّ بداية مادة
  - إزالة الواصلة آخر السطر في text (établisse- / ment) مع بقاء text_raw كما هو
  - عنوان النص يُعرَّف بحرف كبير في أول السطر (Loi n° ... du) كي لا تُلتقط الإشارات داخل التأشيرات
    (la loi n° ... du)، وتُرفض أسطر الفهرس ذات النقاط المتتابعة (.......... 562)
  - تواريخ هجرية بالنقحرة الفرنسية (Ramadhan, Chaoual, Dhou El Hidja ...) مع مطابقة تقريبية لأخطاء OCR
  - إحالات: articles 52, 53 et 54 | articles 38 à 52 | de la Constitution | de l'ordonnance n° 75-59
  - حقول إضافية للمحمِّل: document_metadata.ref_key (loi-90-11) و type.db_kind (loi ...) و db_level لكل عنوان

التشغيل:
  python structure_legal_text_fr.py
  python structure_legal_text_fr.py --input data/ocr/final_fr --out data/structured_fr
  python structure_legal_text_fr.py --input data/ocr/final_fr/final_page_012.txt   # صفحة واحدة (وضع جزئي)

المراحل: تنظيف الأسطر وإزالة ترويسة الصفحات -> تحديد حدود النصوص بالعناوين -> هيكلة كل نص
(ديباجة، titres، chapitres، مواد) -> تحقق -> JSON.

ملاحظة: كُتب المقسّم دون أمثلة OCR فرنسية حقيقية؛ اختبره أولًا على صفحاتك الفعلية (انظر unassigned_blocks.json
و processing_info.rejected_article_starts) وعدّل الأنماط في الأقسام 2 و3 عند الحاجة.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "data" / "ocr" / "final_fr"
DEFAULT_OUT = PROJECT_DIR / "data" / "structured_fr"

# =========================================================
# 1. Normalization (للمطابقة فقط؛ النص الأصلي يُحفظ كما هو)
# =========================================================

_DIRECTION = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_SPACES = str.maketrans({"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": "", "\u00ad": ""})
_APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "`": "'", "´": "'"})
_LIGS = {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}
_LEADING_JUNK = re.compile(r"^[\s\-–—•*|'\"“”«»]+")


def fold(s: str) -> str:
    """يحذف التشكيل (é -> e) مع إبقاء حالة الأحرف؛ طول النص لا يتغيّر إن كان NFC."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize_line(s: str) -> str:
    s = _DIRECTION.sub("", s).translate(_SPACES).translate(_APOS)
    for k, v in _LIGS.items():
        s = s.replace(k, v)
    s = fold(s).lower().replace("œ", "oe").replace("æ", "ae").replace("<<", "«").replace(">>", "»")
    s = _LEADING_JUNK.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def starts_upper(L: dict) -> bool:
    first = next((c for c in L["orig"] if c.isalpha()), "")
    return first.isupper()


# =========================================================
# 2. Patterns: dates, types, numbers
# =========================================================

GREG = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
        "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}
HIJRI = {"moharram": 1, "mouharram": 1, "muharram": 1, "safar": 2,
         "rabie el aouel": 3, "rabie el aoual": 3, "rabi el aouel": 3, "rabie el awal": 3,
         "rabie ethani": 4, "rabie el thani": 4, "rabie thani": 4, "rabi ethani": 4,
         "joumada el oula": 5, "joumada el oulla": 5, "djoumada el oula": 5, "joumada al oula": 5,
         "joumada ethania": 6, "joumada el thania": 6, "djoumada ethania": 6, "joumada thania": 6,
         "radjab": 7, "rajab": 7, "redjeb": 7,
         "chaabane": 8, "chaaban": 8, "chabane": 8,
         "ramadhan": 9, "ramadan": 9, "ramdhan": 9,
         "chaoual": 10, "chawal": 10, "chaoual": 10, "shawwal": 10,
         "dhou el kaada": 11, "dou el kaada": 11, "dhou el kada": 11, "dhou el qaada": 11,
         "dhou el hidja": 12, "dhou el hijja": 12, "dou el hidja": 12}

RE_DATE = re.compile(r"(?<!\w)(?P<d>\d{1,2}|1er|premier)\s+(?P<m>[a-z][a-z' ]{2,24}?)\s+(?P<y>\d{4})(?!\d)",
                     re.IGNORECASE)
RE_YEAR4 = re.compile(r"\b(?:1[0-9]{3}|20\d{2})\b")


def _month_lookup(phrase: str, year: int) -> int | None:
    table = HIJRI if year < 1700 else GREG
    if phrase in table:
        return table[phrase]
    best = difflib.get_close_matches(phrase, list(table), n=1, cutoff=0.8)
    return table[best[0]] if best else None


def find_dates(text: str) -> list[dict]:
    """كل التواريخ في النص: هجري (سنة < 1700) أو ميلادي (مع iso). الشهر يُطابَق تقريبيًا."""
    t = fold(text)
    src = text if len(t) == len(text) else t
    out = []
    for m in RE_DATE.finditer(t):
        d = 1 if m.group("d").lower() in ("1er", "premier") else int(m.group("d"))
        year = int(m.group("y"))
        if not 1 <= d <= 31 or not (1300 <= year <= 1500 or 1800 <= year <= 2100):
            continue
        month = _month_lookup(" ".join(m.group("m").lower().split()), year)
        if month is None:
            continue
        kind = "hijri" if year < 1700 else "gregorian"
        rec = {"kind": kind, "text": " ".join(src[m.start():m.end()].split()),
               "day": d, "month": month, "year": year}
        if kind == "gregorian":
            rec["iso"] = f"{year:04d}-{month:02d}-{d:02d}"
        out.append(rec)
    return out


def public_date(d: dict | None) -> dict | None:
    return {k: v for k, v in d.items() if k != "kind"} if d else None


# (الرمز, الاسم, نمط على النص الموحَّد). الأخص قبل الأعم
TYPES = [
    ("joint_ministerial_order", "Arrêté interministériel", r"arrete\s+interministeriel"),
    ("ministerial_order", "Arrêté ministériel", r"arrete\s+ministeriel"),
    ("organic_law", "Loi organique", r"loi\s+organique"),
    ("presidential_decree", "Décret présidentiel", r"decret\s+presidentiel"),
    ("executive_decree", "Décret exécutif", r"decret\s+executif"),
    ("legislative_decree", "Décret législatif", r"decret\s+legislatif"),
    ("decree", "Décret", r"decret"),
    ("law", "Loi", r"loi"),
    ("ordinance", "Ordonnance", r"ordonnance"),
    ("order", "Arrêté", r"arrete"),
    ("decision", "Décision", r"decision"),
    ("regulation", "Règlement", r"reglement"),
    ("circular", "Circulaire", r"circulaire"),
    ("instruction", "Instruction", r"instruction"),
    ("notice", "Avis", r"avis"),
    ("communique", "Communiqué", r"communique"),
]
NUMBERLESS_OK = {c for c, _, _ in TYPES} - {"law", "organic_law", "ordinance", "legislative_decree"}
# قيم legal_text.kind في المخطط، وبادئة ref_key (loi-90-11)
KIND_DB = {"law": "loi", "organic_law": "loi", "ordinance": "ordonnance",
           "legislative_decree": "decret_legislatif", "presidential_decree": "decret_presidentiel",
           "executive_decree": "decret_executif", "decree": "other", "order": "arrete",
           "ministerial_order": "arrete", "joint_ministerial_order": "arrete", "circular": "circulaire"}
KEY_PREFIX = {"law": "loi", "organic_law": "loi-organique", "ordinance": "ordonnance",
              "legislative_decree": "decret-legislatif", "presidential_decree": "decret-presidentiel",
              "executive_decree": "decret-executif", "decree": "decret", "order": "arrete",
              "ministerial_order": "arrete-ministeriel", "joint_ministerial_order": "arrete-interministeriel",
              "decision": "decision", "regulation": "reglement", "circular": "circulaire",
              "instruction": "instruction", "notice": "avis", "communique": "communique"}

_TYPE_ALT = "|".join(p for _, _, p in TYPES)
NUM = r"\d{1,4}(?:\s*[-–—]\s*\d{1,4})?"
N_TOKEN = r"(?:n\s?[°º˚]|no(?=\s*\d))"

# عنوان نص: النوع (+ كلمات) + [n° رقم] + "du" + تاريخ. يُطبَّق على النص الموحَّد (أحرف صغيرة)،
# ويُشترط حرف كبير أول السطر الأصلي (Loi n° ... وليس la loi n° ...)
TITLE_RE = re.compile(
    rf"^(?P<type>{_TYPE_ALT})"
    r"(?P<mid>(?:\s+[^\d\s]+){0,3}?)"
    rf"(?:\s*{N_TOKEN}\s*(?P<num>{NUM}))?"
    r"\s+du\s+(?=(?:\d{1,2}|1er|premier)\b)")
RE_TOC_LEADER = re.compile(r"(?:[.…·]\s*){4,}\d{1,4}")

STRONG_RE = re.compile(r"^(?:le|les)\s+(?:president|premier ministre|chef du gouvernement|ministres?|wali|"
                       r"directeur|gouverneur|haut comite|conseil|secretaire|chef)\b")
WEAK_RE = re.compile(r"^(?:vu|vus|considerant|apres)\b|^art(?:icle)?\.?\s*(?:premier|1er|1)\b")
VISA_START = re.compile(r"^(?:vu|vus|considerant|apres|sur|conformement|en application|en vertu)\b")
ENACT_RE = re.compile(r"^(?:promulgue\b[^.]{0,80}|(?:decrete|decretent|arrete|arretent|ordonne|ordonnent|"
                      r"decide|decident)\s*(?:ce qui suit)?)\s*:?\s*$")
SIGN_RE = re.compile(r"^fait\s+a\b")
ANNEX_RE = re.compile(r"^annexes?\b|^tableau\b")
HEADER_HINT = re.compile(r"JOURNAL\s+OFFICIEL|REPUBLIQUE\s+ALGERIENNE")    # بحالة الأحرف الكبيرة عمدًا
SUBJECT_RE = re.compile(r"\b(?:relati(?:f|ve)s?|portant|fixant|modifiant|completant|abrogeant|instituant|"
                        r"creant|organisant|determinant|definissant|autorisant|approuvant|ratifiant|"
                        r"ouvrant|transferant|habilitant|rendant)\b", re.IGNORECASE)

MINISTRY_RE = re.compile(r"^(?:MINISTERE|PRESIDENCE|HAUT COMITE|SECRETARIAT|CHEFFERIE|COUR |CONSEIL |"
                         r"BANQUE |WILAYA|GOUVERNEMENT)")
HEADING_VOCAB = ["lois", "ordonnances", "decrets", "arretes", "decisions", "avis", "communiques",
                 "circulaires", "instructions", "textes", "particuliers", "presidentiel", "presidentiels",
                 "executif", "executifs", "legislatifs", "reglements", "rectificatif", "erratum",
                 "sommaire", "table", "matieres", "et", "de", "du", "des", "la", "le", "les", "d", "a", "au", "aux"]
HEADING_CORE = ["lois", "ordonnances", "decrets", "arretes", "decisions", "avis", "communiques", "circulaires",
                "instructions", "textes", "sommaire", "rectificatif", "erratum"]


def _close(t: str, vocab: list[str]) -> bool:
    return any(difflib.SequenceMatcher(None, t, v).ratio() >= 0.8 for v in vocab)


def is_heading(orig: str) -> bool:
    """عنوان قسم في الجريدة: LOIS / DECRETS / ARRETES, DECISIONS ET AVIS / MINISTERE DE ..."""
    s = fold(orig).strip()
    if not s or s != s.upper():
        return False
    if MINISTRY_RE.match(s) and len(s.split()) <= 12:
        return True
    toks = [t.lower() for t in re.findall(r"[A-Z]+", s)]
    if not toks or len(toks) > 6 or len(s) > 60:
        return False
    return all(len(t) == 1 or _close(t, HEADING_VOCAB) for t in toks) and any(_close(t, HEADING_CORE) for t in toks)


def type_code_label(type_str: str) -> tuple[str, str]:
    t = " ".join(type_str.split())
    for code, label, pat in TYPES:
        if re.fullmatch(pat, t):
            return code, label
    return "unknown", "?"


# =========================================================
# 3. Patterns: structure, articles, references
# =========================================================

ORD = {"premier": 1, "premiere": 1, "1er": 1, "1ere": 1, "unique": 1, "second": 2, "seconde": 2,
       "deuxieme": 2, "2eme": 2, "troisieme": 3, "3eme": 3, "quatrieme": 4, "4eme": 4,
       "cinquieme": 5, "sixieme": 6, "septieme": 7, "huitieme": 8, "neuvieme": 9, "dixieme": 10}
_ORD_ALT = "|".join(sorted(ORD, key=len, reverse=True))
ROMAN = r"(?=[ivx])(?:x{0,3})(?:ix|iv|v?i{0,3})(?![a-z])"

HEADINGS = {"livre": ("book", 1, "Livre"), "partie": ("division", 2, "Partie"),
            "titre": ("part", 3, "Titre"), "chapitre": ("chapter", 4, "Chapitre"),
            "section": ("section", 5, "Section"), "soussection": ("subsection", 6, "Sous-section"),
            "paragraphe": ("paragraph", 7, "Paragraphe")}
HEADING_RE = re.compile(
    r"^(?P<kw>livre|partie|titre|chapitre|section|sous[- ]?section|paragraphe)\s+"
    rf"(?P<num>{_ORD_ALT}|{ROMAN}|\d{{1,3}}(?!\d)|preliminaire)(?P<mk>\s+(?:bis|ter))?"
    r"(?:\s*[:：\-–—.]\s*(?P<rest>.+)|\s+(?P<rest2>.+))?$")
HEADING_STOP_FIRST = {"de", "du", "des", "d", "a", "au", "aux", "ci", "la", "le", "les", "est", "sont", "et",
                      "ou", "qui", "que", "dans", "pour", "par", "sur", "en", "ne", "n", "s", "l"}

ARTICLE_RE = re.compile(
    rf"^(?:article|art)\.?\s*(?P<n>{_ORD_ALT}|\d{{1,4}})(?!\d)"
    r"(?P<sub>-\d{1,2})?"
    r"(?P<suffix>\s*(?:bis|ter|quater|quinquies|sexies)\b(?:\s*\d{1,2})?)?"
    r"(?P<sep>(?:\s*[.:;\-–—])+)?(?P<rest>.*)$")
REF_WORDS = {"de", "du", "des", "ci", "ci-dessus", "ci-dessous", "susvise", "susvisee", "precite", "precitee",
             "et", "ou", "a", "au", "aux", "qui", "est", "sont", "ainsi", "modifie", "modifiee", "complete",
             "completee", "vise", "visee", "precedent", "precedente", "suivant", "suivante", "alinea"}
_HEADING_PREFIX = re.compile(
    r"^[\s\-–—•*|'\"“”«»]*(?:Article|Art)\.?\s*(?:premier|unique|1er|\d+(?:-\d+)?)"
    r"(?:\s*(?:bis|ter|quater|quinquies|sexies)(?:\s*\d{1,2})?)?(?:\s*[.:;\-–—])*\s*", re.IGNORECASE)

# إشارات داخل المتن
RE_DOC_REF = re.compile(rf"\b(?P<type>{_TYPE_ALT})\s+{N_TOKEN}\s*(?P<num>{NUM})")
RE_NEXT_REF = re.compile(rf"\b{N_TOKEN}")
_ART = r"\d{1,4}(?:-\d{1,2})?(?:\s*(?:bis|ter|quater))?"
RE_ART_LIST = re.compile(rf"\b(?:articles?|art\.)\s+(?P<arts>{_ART}(?:\s*(?:,|et|a|au)\s*{_ART})*)")
RE_EXT_TAIL = re.compile(
    r"^\s*(?:alinea\s+\d+\s*)?(?:,\s*)?(?:de|du|des)\s+(?:la\s+|l'\s*|le\s+)?"
    rf"(?:(?P<const>constitution)|(?P<this>presente?\s+\w+)|(?P<type>{_TYPE_ALT})(?:\s+{N_TOKEN}\s*(?P<num>{NUM}))?)")


def roman_to_int(s: str) -> int:
    vals = {"i": 1, "v": 5, "x": 10}
    total = 0
    for i, ch in enumerate(s):
        v = vals[ch]
        total += -v if i + 1 < len(s) and vals[s[i + 1]] > v else v
    return total


def digits(s: str | None) -> str | None:
    d = re.findall(r"\d+", s or "")
    return "-".join(d) if d else None


def parse_art_list(s: str) -> list[str]:
    """"52, 53 et 54" | "38 a 52" (نطاق يُوسَّع) | "12 bis" -> ["12-bis"] | "73-1"."""
    toks = re.findall(rf"{_ART}|\b(?:a|au)\b|,|\bet\b", s)
    refs: list[str] = []
    ranged = False
    for t in toks:
        if t in ("a", "au"):
            ranged = True
            continue
        if t in (",", "et"):
            continue
        ref = re.sub(r"\s+", "-", t)
        if ranged and refs and refs[-1].isdigit() and ref.isdigit() and 0 < int(ref) - int(refs[-1]) <= 500:
            refs.extend(str(k) for k in range(int(refs[-1]) + 1, int(ref) + 1))
        else:
            refs.append(ref)
        ranged = False
    return refs


def _plain_or_str(refs: list[str]) -> list:
    return [int(r) if r.isdigit() else r for r in refs]


def extract_references(text: str) -> dict:
    n = normalize_line(text)
    internal: list[str] = []
    external = []
    for m in RE_ART_LIST.finditer(n):
        arts = parse_art_list(m.group("arts"))
        t = RE_EXT_TAIL.match(n[m.end(): m.end() + 110])
        if t and not t.group("this"):
            doc = ({"type": "constitution", "number": None} if t.group("const")
                   else {"type": type_code_label(t.group("type"))[0], "number": digits(t.group("num"))})
            external.append({"articles": _plain_or_str(arts), "document": doc})
        else:
            internal.extend(arts)
    cited, seen = [], set()
    for m in RE_DOC_REF.finditer(n):
        key = (type_code_label(m.group("type"))[0], digits(m.group("num")))
        if key not in seen:
            seen.add(key)
            cited.append({"type": key[0], "number_raw": key[1]})
    plain = sorted({int(re.match(r"\d+", r).group()) for r in internal})
    return {"internal_articles": plain, "internal_article_refs": sorted(set(internal)),
            "external_articles": external, "cited_documents": cited}


# =========================================================
# 4. Quote tracking, hyphenation
# =========================================================

_OPEN_Q, _CLOSE_Q = "«“", "»”"


def mark_quotes(lines: list[dict], max_open: int = 80) -> None:
    """
    يضع L["quoted"]=True للسطر الذي يقع داخل اقتباس « ... » أو يبدأ به. المواد والعناوين داخل
    الاقتباس (نص معدِّل يقتبس مادة) لا تُعدّ بدايات. حارس: اقتباس بلا إغلاق يُلغى بعد max_open سطرًا
    أو عند سطر التوقيع "Fait à".
    """
    depth, opened_at = 0, None
    for i, L in enumerate(lines):
        raw = L["orig"]
        lead = raw.lstrip(" \t-–—•*|")
        L["quoted"] = depth > 0 or lead[:1] in _OPEN_Q or lead.startswith("<<")
        o = sum(raw.count(c) for c in _OPEN_Q) + raw.count("<<")
        c = sum(raw.count(ch) for ch in _CLOSE_Q) + raw.count(">>")
        depth = max(0, depth + o - c)
        if depth > 0:
            if opened_at is None:
                opened_at = i
            elif i - opened_at > max_open:
                depth, opened_at, L["quote_reset"] = 0, None, True
        else:
            opened_at = None
        if SIGN_RE.match(L["norm"]):
            depth, opened_at = 0, None


_KEEP_HYPHEN_RIGHT = {"ci", "la", "là", "il", "ils", "elle", "elles", "on", "nous", "vous", "je", "tu", "moi",
                      "toi", "lui", "leur", "eux", "même", "mêmes", "dessus", "dessous", "delà", "après",
                      "avant", "être", "t", "dire", "ça"}


def join_text(lines: list[str]) -> str:
    """يدمج الأسطر في فقرة واحدة ويزيل واصلة آخر السطر (établisse- + ment) إلا في المركّبات (ci-dessus, peut-être)."""
    out = ""
    for s in lines:
        s = s.strip()
        if not s:
            continue
        if out and re.search(r"[^\W\d_]-$", out) and s[:1].islower():
            right = re.split(r"[\s,.;:)]", s, 1)[0].lower()
            out = out + s if right in _KEEP_HYPHEN_RIGHT else out[:-1] + s
        else:
            out = f"{out} {s}" if out else s
    return " ".join(out.split())


# =========================================================
# 5. Building the line stream (header removal + page tracking)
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
        text = unicodedata.normalize("NFC", f.read_text(encoding="utf-8-sig"))
        pages.append((int(m.group(1)) if m else i + 1, text))
    return sorted(pages)


def parse_header(raw: list[str]) -> dict:
    """ترويسة الصفحة: من أول سطرين غير فارغين فقط، وبحالة الأحرف الكبيرة (JOURNAL OFFICIEL ...)."""
    idx, seen = [], 0
    for i, o in enumerate(raw):
        if not o.strip():
            continue
        seen += 1
        if seen > 2:
            break
        if HEADER_HINT.search(fold(o)):
            idx.append(i)
    text = normalize_line(" ".join(raw[i] for i in idx))
    issue = re.search(rf"\b{N_TOKEN}\s*(\d{{1,3}})\b", text)
    dates = find_dates(text)
    hij = next((d for d in dates if d["kind"] == "hijri"), None)
    rest = text
    if issue:
        rest = rest.replace(issue.group(0), " ")
    for d in dates:
        rest = rest.replace(d["text"].lower(), " ")
    printed = re.search(r"(?<!\d)(\d{1,4})(?!\d)", rest)
    return {"idx": set(idx), "issue": int(issue.group(1)) if issue else None,
            "date_hijri": hij["text"] if hij else None,
            "printed_page": int(printed.group(1)) if printed else None}


def build_stream(pages: list[tuple[int, str]]) -> tuple[list[dict], dict]:
    lines: list[dict] = []
    meta: dict[int, dict] = {}
    last = {"issue": None, "date_hijri": None}
    for pno, text in pages:
        raw = text.splitlines()
        h = parse_header(raw)
        meta[pno] = {"printed_page": h["printed_page"], "issue": h["issue"] or last["issue"],
                     "date_hijri": h["date_hijri"] or last["date_hijri"], "header_found": bool(h["idx"])}
        last = {"issue": meta[pno]["issue"], "date_hijri": meta[pno]["date_hijri"]}
        for i, o in enumerate(raw):
            n = normalize_line(o)
            if not n or i in h["idx"]:
                continue
            lines.append({"orig": o.strip(), "norm": n, "page": pno,
                          "kind": "heading" if is_heading(o) else "body"})
    mark_quotes(lines)
    return lines, meta


# =========================================================
# 6. Boundary detection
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


def _window(lines: list[dict], i: int) -> str:
    return " ".join(x["norm"] for x in lines[i:i + 3] if x["kind"] == "body")


def find_candidates(lines: list[dict], min_score: float) -> list[dict]:
    out = []
    for i, l in enumerate(lines):
        if l["kind"] != "body" or l.get("quoted") or not starts_upper(l):
            continue
        window = _window(lines, i)
        m = TITLE_RE.match(window)
        if not m or RE_TOC_LEADER.search(window):     # سطر فهرس (.......... 562) ليس عنوان نص
            continue
        code, label = type_code_label(m.group("type"))

        strong = weak = None
        for j in range(i + 1, min(len(lines), i + 9)):
            if lines[j]["kind"] != "body":
                continue
            if SIGN_RE.match(lines[j]["norm"]) or TITLE_RE.match(_window(lines, j)):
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
    نهاية النص: سطر "Fait à Alger, le ..." + أسطر الموقّع القصيرة (بلا أرقام). ما يتلو ذلك حتى العنوان
    التالي لا يُنسب للنص (يذهب إلى unassigned) إلا إن كان ملحقًا.
    """
    sig = next((k for k in range(s + 1, nxt) if lines[k]["kind"] == "body" and not lines[k].get("quoted")
                and SIGN_RE.match(lines[k]["norm"])), None)
    if sig is None:
        end = nxt
        while end - 1 > s and lines[end - 1]["kind"] == "heading":
            end -= 1
        return end, None

    j = sig + 1
    if (not RE_YEAR4.search(lines[sig]["norm"]) and j < nxt and lines[j]["kind"] == "body"
            and RE_YEAR4.search(lines[j]["norm"])):
        j += 1
    signer = []
    while j < nxt and len(signer) < 4:
        L = lines[j]
        if (L["kind"] != "body" or len(L["norm"]) > 70 or re.search(r"\d", L["norm"])
                or TITLE_RE.match(_window(lines, j))):
            break
        signer.append(j)
        j += 1
    end = j
    if end < nxt and lines[end]["kind"] == "body" and ANNEX_RE.match(lines[end]["norm"]):
        end = nxt   # الملحق جزء من النص
    return end, {"line": sig, "signer": signer}


# =========================================================
# 7. Metadata extraction
# =========================================================

def parse_number(num_raw: str | None, greg_year: int | None) -> dict | None:
    """الصيغة القانونية: السنة-التسلسل (88-02). السنة تطابق آخر خانتين من السنة الميلادية."""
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


def _article_number(m: re.Match) -> int:
    n = m.group("n")
    return ORD[n] if n in ORD else int(n)


def article_stats(seg: list[dict]) -> dict:
    nums = []
    for l in seg:
        if l.get("quoted") or not starts_upper(l):
            continue
        m = ARTICLE_RE.match(l["norm"])
        if m and (m.group("sep") or m.group("n") in ORD) and not m.group("sub") and not m.group("suffix"):
            nums.append(_article_number(m))
    uniq = sorted(set(nums))
    missing = [n for n in range(1, uniq[-1] + 1) if n not in set(uniq)] if uniq and uniq[-1] <= 500 else []
    return {"count": len(uniq), "first": uniq[0] if uniq else None,
            "last": uniq[-1] if uniq else None, "missing": missing}


def extract_metadata(lines: list[dict], s: int, end: int, cand: dict, sig: dict | None,
                     page_meta: dict, section: str | None) -> dict:
    seg = [l for l in lines[s:end] if l["kind"] == "body"]
    n_title = min(cand["strong_rel"] or cand["weak_rel"] or 4, 6)
    title = seg[:max(1, n_title)]
    title_orig = " ".join(l["orig"] for l in title)

    dates = find_dates(title_orig)
    hij = next((d for d in dates if d["kind"] == "hijri"), None)
    greg = next((d for d in dates if d["kind"] == "gregorian"), None)
    number = parse_number(cand["num_raw"], greg["year"] if greg else None)

    folded = fold(title_orig)
    sm = SUBJECT_RE.search(folded)
    subject = None
    if sm:
        base = title_orig if len(folded) == len(title_orig) else folded
        subject = base[sm.start():].strip(" .،;")

    authority = None
    if cand["strong_rel"] is not None:
        pre = lines[cand["line"] + cand["strong_rel"]]["orig"]
        authority = re.sub(r"^[\s\-–—]*(?:Le|Les)\s+", "", pre).strip(" ,.;")

    signature = None
    if sig:
        sig_norm = lines[sig["line"]]["norm"]
        nxt_norm = lines[sig["line"] + 1]["norm"] if sig["line"] + 1 < len(lines) else ""
        sd = [d for d in find_dates(sig_norm) + find_dates(sig_norm + " " + nxt_norm) if d["kind"] == "gregorian"]
        signature = {"text": lines[sig["line"]]["orig"], "date": public_date(sd[0]) if sd else None,
                     "signers": [lines[k]["orig"] for k in sig["signer"]]}

    pages = sorted({l["page"] for l in seg})
    pm = page_meta.get(pages[0], {})
    arts = article_stats(seg)

    warnings = []
    if not sig:
        warnings.append("no_signature")
    if number is None and cand["type"] not in NUMBERLESS_OK:
        warnings.append("no_number")
    if number and number["reason"] in ("year_mismatch", "no_year"):
        warnings.append(f"number_{number['reason']}")
    if not hij and not greg:
        warnings.append("no_date")
    if cand["strong_rel"] is None:
        warnings.append("no_preamble")
    if arts["missing"]:
        warnings.append(f"missing_articles:{arts['missing']}")
    confidence = cand["score"] - 0.1 * ("no_signature" in warnings) - 0.1 * ("no_date" in warnings)

    return {
        "type": {"code": cand["type"], "label": cand["type_label"], "db_kind": KIND_DB.get(cand["type"], "other")},
        "number": number,
        "year": greg["year"] if greg else None,
        "date_hijri": public_date(hij),
        "date_gregorian": public_date(greg),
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
# 8. Split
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
    add_unassigned(0, first, "before_first_title (couverture / sommaire / suite d'un texte précédent ?)")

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
# 9. Line-level matchers (structure)
# =========================================================

def match_heading(L: dict) -> dict | None:
    if not starts_upper(L):
        return None
    m = HEADING_RE.match(L["norm"])
    if not m:
        return None
    rest, rest2 = m.group("rest"), m.group("rest2")
    if rest is None and rest2:
        words = rest2.split()
        if words[0].strip("«»,.:;'") in HEADING_STOP_FIRST or len(words) > 8:
            return None   # "Section 1 de la présente loi ..." = جملة في المتن
        rest = rest2
    kw = re.sub(r"[-\s]", "", m.group("kw"))
    num = m.group("num")
    if num in ORD:
        number = ORD[num]
    elif num.isdigit():
        number = int(num)
    elif re.fullmatch(ROMAN, num):
        number = roman_to_int(num)
    else:
        number = None
    num_raw = (num.upper() if re.fullmatch(ROMAN, num) else num) + (m.group("mk") or "")
    typ, level, label = HEADINGS[kw]
    return {"label": label, "type": typ, "level": level, "number_raw": num_raw, "number": number, "rest": rest}


def accept_article(m: re.Match, prev: int | None) -> tuple[bool, str]:
    if m.group("sep"):
        return True, "separator"
    rest = m.group("rest").strip()
    first = rest.split()[0].strip("«»,.:;") if rest else ""
    if first in REF_WORDS:
        return False, "reference_word"
    n = _article_number(m)
    if prev is None or n == prev + 1:
        return True, "sequence"
    return False, "no_separator_not_sequential"


def strip_article_heading(orig: str) -> str:
    return _HEADING_PREFIX.sub("", orig, count=1).strip()


# =========================================================
# 10. Preamble: visas
# =========================================================

def parse_visa(raw: str) -> dict:
    n = normalize_line(raw)
    refs = []
    for k, m in enumerate(RE_DOC_REF.finditer(n)):
        tail = RE_NEXT_REF.split(n[m.end(): m.end() + 200])[0]
        ds = find_dates(tail)
        hij = next((d for d in ds if d["kind"] == "hijri"), None)
        gd = next((d for d in ds if d["kind"] == "gregorian"), None)
        before = n[max(0, m.start() - 45): m.start()]
        if k == 0:
            role = "main"
        elif re.search(r"(?:modifie|completee?|abroge)e?s?\s+(?:et\s+\w+\s+)?par", before):
            role = "amends_main"
        elif "abrog" in before:
            role = "abrogated_by_main"
        elif re.search(r"modifi|complet", before):
            role = "amended_by_main"
        else:
            role = "related"
        refs.append({"type": type_code_label(m.group("type"))[0],
                     "number": parse_number(m.group("num"), gd["year"] if gd else None),
                     "date_hijri": public_date(hij), "date_gregorian": public_date(gd), "role": role})
    if "constitution" in n:
        am = RE_ART_LIST.search(n) or re.search(r"\barticles?\s+(?P<arts>[\d\s,et]+)", n)
        arts = parse_art_list(am.group("arts")) if am else []
        refs.append({"type": "constitution", "articles": _plain_or_str(arts)})
    return {"raw": raw, "references": refs}


# =========================================================
# 11. Main parser (آلة حالات: header -> preamble -> body -> closing -> annex)
# =========================================================

def parse_document(lines: list[dict], doc_id: str, full_text: bool) -> dict:
    mark_quotes(lines)
    n = len(lines)

    def is_struct_start(i: int) -> bool:
        L = lines[i]
        if L.get("quoted"):
            return False
        if match_heading(L):
            return True
        m = ARTICLE_RE.match(L["norm"])
        return bool(m and starts_upper(L) and (m.group("sep") or m.group("n") in ORD))

    first_struct = next((i for i in range(n) if is_struct_start(i)), n)

    # ---- الترويسة والديباجة ----
    issuer = next((i for i in range(first_struct)
                   if STRONG_RE.match(lines[i]["norm"]) and starts_upper(lines[i])), None)
    enact = None
    if issuer is not None:
        enact = next((i for i in range(issuer + 1, first_struct)
                      if ENACT_RE.match(lines[i]["norm"]) and len(lines[i]["norm"].split()) <= 10), None)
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
            if VISA_START.match(L["norm"]) and group:
                visas.append(group)
                group = []
            group.append(L)
        if group:
            visas.append(group)
        preamble_pages = sorted({L["page"] for L in lines[issuer:pre_end] if L["page"]})

    unattached = leading + [{"reason": "between_preamble_and_body", "line": L["orig"], "page": L["page"]}
                            for L in lines[pre_end:first_struct]]

    # ---- الجسم: titres / chapitres / مواد ----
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
        quoted = bool(L.get("quoted"))

        if mode == "annex":
            annex.append(L)
            continue
        if mode == "closing":
            (annex if ANNEX_RE.match(norm) else closing).append(L)
            if ANNEX_RE.match(norm):
                mode = "annex"
            continue
        if SIGN_RE.match(norm) and not quoted and (current is not None or articles):
            mode, current, title_target = "closing", None, None
            closing.append(L)
            continue

        h = None if quoted else match_heading(L)
        if h:
            while stack and stack[-1]["level"] >= h["level"]:
                stack.pop()
            node = {"id": f"{doc_id}_h{len(structure) + 1:03d}", "type": h["type"], "label": h["label"],
                    "level": h["level"], "number": h["number"], "number_raw": h["number_raw"],
                    "title": h["rest"] or "", "title_lines": 1 if h["rest"] else 0,
                    "parent_id": stack[-1]["id"] if stack else None, "source_page": L["page"]}
            structure.append(node)
            stack.append(node)
            title_target, current = node, None
            continue

        a = None if (quoted or not starts_upper(L)) else ARTICLE_RE.match(norm)
        if a:
            ok, why = accept_article(a, prev_num)
            if ok:
                num = _article_number(a)
                sub = int(a.group("sub")[1:]) if a.group("sub") else None
                suffix = " ".join(a.group("suffix").split()) if a.group("suffix") else None
                current = {"article_number": num, "suffix": suffix, "sub_number": sub,
                           "number_raw": a.group("n"), "heading_style": why,
                           "hierarchy_ids": [s["id"] for s in stack],
                           "_lines": [dict(L, orig=strip_article_heading(L["orig"]))]}
                articles.append(current)
                title_target = None
                if suffix is None and sub is None:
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
        text = join_text([l["orig"] for l in ls])
        pages = [l["page"] for l in ls if l["page"]]
        num, sub, suffix = a["article_number"], a["sub_number"], a["suffix"]
        number = f"{num}-{sub}" if sub is not None else (f"{num} {suffix}" if suffix else str(num))
        base = f"{doc_id}_art_{num}" + (f"_{sub}" if sub is not None else "") + \
               (f"_{suffix.replace(' ', '_')}" if suffix else "")
        used_ids[base] = used_ids.get(base, 0) + 1
        aid = base if used_ids[base] == 1 else f"{base}_dup{used_ids[base]}"
        out_articles.append({
            "id": aid, **a, "number": number,
            "text": text, "text_raw": raw,
            "hierarchy": [{k: by_id[h][k] for k in ("id", "type", "label", "number", "title")}
                          for h in a["hierarchy_ids"]],
            "source_pages": [min(pages), max(pages)] if pages else None,
            "references": extract_references(text),
            "issues": [],
        })

    validation = validate_articles(out_articles, full_text)

    levels = sorted({s["level"] for s in structure})
    for s in structure:
        nums = [x["article_number"] for x in out_articles
                if s["id"] in x["hierarchy_ids"] and not x["suffix"] and x["sub_number"] is None]
        s["first_article"], s["last_article"] = (min(nums), max(nums)) if nums else (None, None)
        s["db_level"] = min(4, levels.index(s["level"]) + 1)   # structural_unit.level يقبل 1..4 فقط
        del s["title_lines"]

    return {
        "header_raw": "\n".join(l["orig"] for l in header_lines),
        "preamble": {
            "issuer": re.sub(r"^[\s\-–—]*(?:Le|Les)\s+", "", lines[issuer]["orig"]).strip(" ,.;")
            if issuer is not None else None,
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
        "_stats": {"lines_total": n, "rejected": rejected,
                   "quote_resets": sum(1 for l in lines if l.get("quote_reset"))},
    }


# =========================================================
# 12. Validation
# =========================================================

def validate_articles(arts: list[dict], full_text: bool) -> dict:
    def is_extra(a: dict) -> bool:
        return bool(a["suffix"]) or a["sub_number"] is not None

    nums = [None if is_extra(a) else a["article_number"] for a in arts]
    prev: int | None = None
    missing, duplicates, suspects, out_of_order = [], [], [], []

    for i, a in enumerate(arts):
        if a["suffix"] and a["sub_number"] is not None:
            a["issues"].append({"code": "sub_and_suffix", "detail": a["number_raw"]})
        if is_extra(a):           # bis / 73-1 لا يدخل في التسلسل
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
            a["issues"].append({"code": "suspect_number", "detail": f"found={k}", "suggested_number": prev + 1})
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
        if "validation_status" not in a:
            a["validation_status"] = "needs_review" if a["issues"] else "ok"

    real = [x for x in nums if x is not None]
    flagged = sum(a["validation_status"] != "ok" for a in arts)
    return {"articles_count": len(arts), "first_article": real[0] if real else None,
            "last_article": real[-1] if real else None, "missing_numbers": missing,
            "duplicate_numbers": duplicates, "suspect_numbers": suspects,
            "out_of_order": out_of_order, "articles_needing_review": flagged,
            "status": "ok" if not flagged else "needs_review"}


# =========================================================
# 13. Output: nested tree + driver
# =========================================================

def build_tree(structure: list[dict], articles: list[dict]) -> dict:
    nodes = {s["id"]: {"id": s["id"], "type": s["type"], "label": s["label"], "number": s["number"],
                       "title": s["title"], "source_page": s["source_page"],
                       "articles": [], "children": []} for s in structure}
    root: dict = {"children": [], "articles": []}
    for s in structure:
        parent = nodes.get(s["parent_id"]) if s["parent_id"] else None
        (parent["children"] if parent else root["children"]).append(nodes[s["id"]])
    for a in articles:
        slim = {k: a[k] for k in ("id", "article_number", "suffix", "sub_number", "number", "text",
                                  "source_pages", "validation_status")}
        if a["issues"]:
            slim["issues"] = a["issues"]
        target = nodes[a["hierarchy_ids"][-1]]["articles"] if a["hierarchy_ids"] else root["articles"]
        target.append(slim)
    return root


def make_ref_key(side: dict) -> str | None:
    """loi-90-11 / decret-executif-90-123 (يطابق قيد legal_text.ref_key: a-z0-9 و-)."""
    prefix = KEY_PREFIX.get(side["type"]["code"])
    if not prefix:
        return None
    if side.get("number"):
        tail = side["number"]["canonical"]
    else:
        tail = ((side.get("date_gregorian") or {}).get("iso") or str(side.get("year") or ""))
    return re.sub(r"[^a-z0-9-]+", "-", f"{prefix}-{tail}".lower()).strip("-")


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

    meta = {"law_id": doc_id, "source_file": source_name, "language": "fr"}
    if side:
        for k in ("type", "number", "year", "date_hijri", "date_gregorian", "title", "subject",
                  "issuing_authority", "section", "source", "signature"):
            meta[k] = side.get(k)
        meta["ref_key"] = make_ref_key(side)
        meta["splitter_confidence"] = side.get("confidence")
        meta["splitter_warnings"] = side.get("warnings", [])
        src = side.get("source") or {}
        sig_date = (side.get("signature") or {}).get("date") or {}
        meta["key_dates"] = {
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
            "pipeline": "Legal Document Structuring v2 (fr)",
            "input_type": "split_text" if side else "ocr_page",
            "ocr_text_modified": False,
            "text_normalization": "text: whitespace + line-end dehyphenation | text_raw: original lines untouched",
            "lines_total": stats["lines_total"],
            "articles_count": len(parsed["articles"]),
            "structure_nodes": len(parsed["structure"]),
            "unattached_lines_count": len(parsed["unattached_lines"]),
            "quote_resets": stats["quote_resets"],
            "rejected_article_starts": stats["rejected"],
        },
    }


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def load_lines(txt: Path) -> list[dict]:
    raw = [l for l in unicodedata.normalize("NFC", txt.read_text(encoding="utf-8-sig")).splitlines() if l.strip()]
    fp = re.search(r"final_page_(\d+)", txt.name)
    page = int(fp.group(1)) if fp else None
    lines = [{"orig": o.strip(), "norm": normalize_line(o), "page": page} for o in raw]
    # صفحة OCR مفردة: أسقط ترويسة الجريدة (أول سطرين) حتى لا تدخل في النص
    return [L for i, L in enumerate(lines) if not (i < 2 and HEADER_HINT.search(fold(L["orig"])))]


def process_file(txt: Path, out_dir: Path) -> dict:
    """صفحة OCR مفردة أو نص قانوني واحد جاهز (وضع جزئي، بلا بيانات وصفية من المقسّم)."""
    doc = build_document(load_lines(txt), None, False, txt.name,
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
         "ref_key": o["doc"]["document_metadata"].get("ref_key"),
         "type": (o["doc"]["document_metadata"].get("type") or {}).get("label"),
         "pdf_pages": (o["doc"]["document_metadata"].get("source") or {}).get("pdf_pages"),
         "articles": o["doc"]["validation"]["articles_count"],
         "validation": o["doc"]["validation"]["status"]} for o in outs])
    return outs


def report(doc: dict, out: Path, label: str):
    v = doc["validation"]
    print(f"\n== {label}  ->  {out.name}")
    print(f"   id={doc['document_metadata']['law_id']}  ref_key={doc['document_metadata'].get('ref_key')}  "
          f"articles={v['articles_count']}  titres/chapitres={len(doc['structure'])}  "
          f"visas={len(doc['preamble']['visas'])}  lignes orphelines={len(doc['unattached_lines'])}")
    print(f"   validation: {v['status']}  (à revoir: {v['articles_needing_review']})")
    if v["suspect_numbers"]:
        print(f"   numéros suspects: {v['suspect_numbers']}")
    if v["missing_numbers"]:
        print(f"   numéros manquants: {v['missing_numbers']}")
    rej = doc["processing_info"]["rejected_article_starts"]
    if rej:
        print(f"   débuts d'article rejetés (considérés comme références): {len(rej)}")
    if doc["processing_info"]["quote_resets"]:
        print(f"   ! guillemets non fermés réinitialisés: {doc['processing_info']['quote_resets']}")


def main():
    ap = argparse.ArgumentParser(description="Structure French legal text(s) into preamble / tree / articles JSON")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                    help="dossier final_page_XXX.txt (défaut data/ocr/final_fr) | un fichier .txt")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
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