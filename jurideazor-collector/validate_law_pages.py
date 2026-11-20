import json
import csv
import re
from pathlib import Path
from collections import defaultdict

# =====================================================
# 1. Project paths
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

OCR_DIR = BASE_DIR / "data" / "ocr" / "final"
STRUCTURED_DIR = BASE_DIR / "data" / "structured"

JSON_FILES = [
    STRUCTURED_DIR / "01_law_90_11.json",
    STRUCTURED_DIR / "02_law_90_11.json",
]

REPORT_DIR = BASE_DIR / "data" / "validation"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

# =====================================================
# 2. Helper functions
# =====================================================

def load_json(path):
    """Read a JSON file without modifying it."""
    if not path.exists():
        print(f"[WARNING] File not found: {path}")
        return None

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception as error:
        print(f"[ERROR] Cannot read {path.name}: {error}")
        return None

def get_value(data, possible_keys):
    """Return the first available value from possible keys."""
    if not isinstance(data, dict):
        return None

    for key in possible_keys:
        if key in data and data[key] is not None:
            return data[key]

    return None

def normalize_article_number(value):
    """Convert article number to a comparable string."""
    if value is None:
        return None

    return str(value).strip()

def extract_page_numbers(article):
    """
    Extract source page numbers from an article.
    Supports source_pages, source_page and page.
    """
    pages = get_value(
        article,
        ["source_pages", "pages", "page_numbers"]
    )

    if pages is None:
        pages = get_value(
            article,
            ["source_page", "page"]
        )

    if pages is None:
        return []

    if not isinstance(pages, list):
        pages = [pages]

    result = []

    for page in pages:
        try:
            number = int(page)
            if number > 0 and number not in result:
                result.append(number)
        except (ValueError, TypeError):
            continue

    return sorted(result)

def get_article_number(article):
    """Find the article number using common JSON field names."""
    value = get_value(
        article,
        [
            "article_number",
            "number",
            "article_id",
            "id",
            "numero"
        ]
    )

    return normalize_article_number(value)

def get_article_text(article):
    """Find the article's original text."""
    value = get_value(
        article,
        [
            "original_text",
            "raw_text",
            "text",
            "content",
            "body"
        ]
    )

    if isinstance(value, str):
        return value.strip()

    return ""

# =====================================================
# 3. Extract articles from the legal tree
# =====================================================

articles_by_number = {}
duplicate_articles = []
articles_without_number = []
articles_without_text = []
articles_without_pages = []

node_counts = {
    "part": 0,
    "chapter": 0,
    "section": 0,
    "subsection": 0
}

node_labels = {
    "part": [],
    "chapter": [],
    "section": [],
    "subsection": []
}

def identify_node_type(node):
    """Identify structural node type."""
    value = get_value(
        node,
        ["node_type", "type", "level"]
    )

    if value:
        value = str(value).strip().lower()

        aliases = {
            "part": "part",
            "باب": "part",
            "chapter": "chapter",
            "فصل": "chapter",
            "section": "section",
            "قسم": "section",
            "subsection": "subsection",
            "فرع": "subsection"
        }

        for key, result in aliases.items():
            if value == key or value.startswith(key):
                return result

    return None

def get_node_label(node):
    return get_value(
        node,
        ["title", "label", "name", "number", "node_number"]
    )

def walk_tree(obj):
    """
    Recursively traverse the JSON tree.
    Collect articles and count structural nodes.
    """
    if isinstance(obj, list):
        for item in obj:
            walk_tree(item)
        return

    if not isinstance(obj, dict):
        return

    # Count structural nodes
    node_type = identify_node_type(obj)

    if node_type in node_counts:
        node_counts[node_type] += 1

        label = get_node_label(obj)
        if label is not None:
            node_labels[node_type].append(str(label))

    # Collect articles stored in this node
    node_articles = obj.get("articles", [])

    if isinstance(node_articles, list):
        for article in node_articles:
            if not isinstance(article, dict):
                continue

            number = get_article_number(article)
            text = get_article_text(article)
            pages = extract_page_numbers(article)

            if not number:
                articles_without_number.append(article)
                continue

            if not text:
                articles_without_text.append(number)

            if not pages:
                articles_without_pages.append(number)

            if number in articles_by_number:
                duplicate_articles.append(number)

                # Merge page references without changing source JSON
                existing_pages = articles_by_number[number]["pages"]

                for page in pages:
                    if page not in existing_pages:
                        existing_pages.append(page)

                existing_pages.sort()

                # Keep an available text if the first occurrence was empty
                if not articles_by_number[number]["text"] and text:
                    articles_by_number[number]["text"] = text

            else:
                articles_by_number[number] = {
                    "number": number,
                    "text": text,
                    "pages": pages,
                    "source_file": None
                }

    # Continue recursively through nested structures
    for key, value in obj.items():
        if isinstance(value, (dict, list)):
            walk_tree(value)

# =====================================================
# 4. Load structured JSON files
# =====================================================

loaded_documents = []

for json_path in JSON_FILES:
    data = load_json(json_path)

    if data is None:
        continue

    loaded_documents.append(data)

    tree = data.get("tree")

    if tree is not None:
        walk_tree(tree)
    else:
        print(
            f"[WARNING] No 'tree' field found in {json_path.name}"
        )

# =====================================================
# 5. Read OCR pages
# =====================================================

ocr_files = sorted(
    OCR_DIR.glob("final_page_*.txt"),
    key=lambda path: int(
        re.search(r"final_page_(\d+)", path.stem).group(1)
    )
)

ocr_pages = {}

for path in ocr_files:
    match = re.search(r"final_page_(\d+)", path.stem)

    if not match:
        continue

    page_number = int(match.group(1))

    ocr_pages[page_number] = path

# =====================================================
# 6. Count articles on every page
# =====================================================

page_articles = defaultdict(list)

for article_number, article in articles_by_number.items():
    for page in article["pages"]:
        page_articles[page].append(article_number)

page_results = []

for page_number in sorted(ocr_pages.keys()):
    article_numbers = sorted(
        set(page_articles.get(page_number, [])),
        key=lambda value: (
            int(re.match(r"\d+", value).group())
            if re.match(r"\d+", value)
            else 999999,
            value
        )
    )

    page_results.append({
        "page": page_number,
        "file": ocr_pages[page_number].name,
        "articles_count": len(article_numbers),
        "articles": ", ".join(article_numbers)
    })

# =====================================================
# 7. Detect page references outside OCR files
# =====================================================

known_pages = set(ocr_pages.keys())
referenced_pages = set()

for article in articles_by_number.values():
    referenced_pages.update(article["pages"])

pages_without_ocr = sorted(referenced_pages - known_pages)

# =====================================================
# 8. Preamble information
# =====================================================

preamble_found = False
preamble_entries_count = 0

for document in loaded_documents:
    preamble = document.get("preamble")

    if preamble:
        preamble_found = True

        if isinstance(preamble, dict):
            visas = preamble.get("visas", [])
            if isinstance(visas, list):
                preamble_entries_count += len(visas)

        elif isinstance(preamble, list):
            preamble_entries_count += len(preamble)

# =====================================================
# 9. Calculate totals
# =====================================================

total_pages = len(ocr_pages)
total_articles = len(articles_by_number)

total_article_page_occurrences = sum(
    result["articles_count"] for result in page_results
)

unique_duplicate_numbers = sorted(set(duplicate_articles))

missing_article_numbers = []

# This is only a numerical gap check, not proof of missing legal articles.
numeric_articles = []

for number in articles_by_number:
    match = re.match(r"^\s*(\d+)\s*$", number)

    if match:
        numeric_articles.append(int(match.group(1)))

if numeric_articles:
    existing_numbers = set(numeric_articles)

    for number in range(min(existing_numbers), max(existing_numbers) + 1):
        if number not in existing_numbers:
            missing_article_numbers.append(number)

# =====================================================
# 10. Export page-by-page CSV
# =====================================================

csv_path = REPORT_DIR / "articles_per_page.csv"

with open(csv_path, "w", encoding="utf-8-sig", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "page",
            "file",
            "articles_count",
            "articles"
        ]
    )

    writer.writeheader()
    writer.writerows(page_results)

# =====================================================
# 11. Export JSON report
# =====================================================

report = {
    "project": "Jurideazor",
    "summary": {
        "total_ocr_pages": total_pages,
        "total_unique_articles": total_articles,
        "total_article_page_occurrences": total_article_page_occurrences,
        "duplicate_article_numbers": unique_duplicate_numbers,
        "possible_missing_article_numbers": missing_article_numbers,
        "articles_without_number": len(articles_without_number),
        "articles_without_text": sorted(set(articles_without_text)),
        "articles_without_source_pages": sorted(set(articles_without_pages)),
        "pages_referenced_without_ocr_file": pages_without_ocr,
        "total_parts_or_doors": node_counts["part"],
        "total_chapters": node_counts["chapter"],
        "total_sections": node_counts["section"],
        "total_subsections": node_counts["subsection"],
        "preamble_found": preamble_found,
        "preamble_visa_entries": preamble_entries_count
    },
    "pages": page_results,
    "structure": {
        "parts_or_doors": node_labels["part"],
        "chapters": node_labels["chapter"],
        "sections": node_labels["section"],
        "subsections": node_labels["subsection"]
    }
}

json_report_path = REPORT_DIR / "validation_report.json"

with open(json_report_path, "w", encoding="utf-8") as file:
    json.dump(report, file, ensure_ascii=False, indent=4)

# =====================================================
# 12. Print final report
# =====================================================

print("\n" + "=" * 65)
print("             JURIDEAZOR - VALIDATION REPORT")
print("=" * 65)

print("\nPAGE-BY-PAGE ARTICLE COUNT")
print("-" * 65)

for result in page_results:
    print(
        f"Page {result['page']:03d} | "
        f"{result['articles_count']:>2} articles | "
        f"{result['file']}"
    )

    if result["articles"]:
        print(f"             Articles: {result['articles']}")

print("\n" + "=" * 65)
print("                    FINAL TOTALS")
print("=" * 65)

print(f"Total OCR pages              : {total_pages}")
print(f"Total unique articles        : {total_articles}")
print(f"Article-page occurrences    : {total_article_page_occurrences}")
print(f"Duplicate article numbers   : {len(unique_duplicate_numbers)}")
print(f"Possible missing numbers    : {len(missing_article_numbers)}")
print(f"Articles without text       : {len(set(articles_without_text))}")
print(f"Articles without source page: {len(set(articles_without_pages))}")
print(f"Pages referenced without OCR: {len(pages_without_ocr)}")

print(f"\nTotal doors / parts          : {node_counts['part']}")
print(f"Total chapters               : {node_counts['chapter']}")
print(f"Total sections               : {node_counts['section']}")
print(f"Total subsections            : {node_counts['subsection']}")

print(f"\nPreamble found               : {'Yes' if preamble_found else 'No'}")
print(f"Preamble visa entries        : {preamble_entries_count}")

print("\n" + "-" * 65)
print("REPORT FILES")
print(f"CSV : {csv_path}")
print(f"JSON: {json_report_path}")
print("=" * 65)

print("\nNOTE:")
print("A numerical gap does not automatically mean a missing legal article.")
print("Always compare it with the original legal document.")