# Arabic OCR Trial (F1.3, task C6)

Method note: scores and comparisons were prepared with an AI coding agent (Claude Code), which read each page image beside its OCR output, then re-checked in a second pass on zoomed crops of the 11 numbers marked wrong (all 11 confirmed in the scan). Member D (Anas) then reviewed all 30 verdicts against the page images and OCR text and agreed with them (2026-11-27).

## Setup

- Files: `data/raw/A1990001.pdf` (JO No. 1, 3 January 1990, 48 pages, sha256 `fcc957bd48ff...`) and `data/raw/A1990057.pdf` (JO No. 57, 31 December 1990, 158 pages, sha256 `52a7ad574195...`), downloaded from `https://www.joradp.dz/FTP/jo-arabe/1990/` on 2026-11-27. Both have no text layer (`get_text()` returns 0 characters on page 1).
- Code: the card's Cell 3 run locally instead of on Colab (same steps: `get_pixmap(dpi=300)`, `pytesseract.image_to_string(img, lang="ara")`, pages 1-3).
- Engine: Tesseract 5.4.0 (UB-Mannheim Windows build) with `ara.traineddata` from `tesseract-ocr/tessdata_fast`. Colab installs Tesseract from apt (an older 4.x version), so Colab output may differ slightly.
- Time: 1.2 to 2.5 seconds per page on CPU.
- "Numbers correct out of 5": five printed numbers chosen on each page (article numbers, law numbers, dates, amounts, page numbers), compared digit by digit with the image.

## Summary table

| file | page | score (1-5) | numbers correct / 5 | remarks |
| --- | ---: | ---: | ---: | --- |
| A1990001.pdf | 1 | 3 | 3 | Cover. Checked: 1410 ok, 1990 ok, 89 - 24 ok, 89 - 26 -> `89:- 6`, 88 - 02 -> `8 -02`. Masthead becomes junk; subscription table (100/200/300/550 د.ج) is lost entirely. The two index columns are merged line by line. |
| A1990001.pdf | 2 | 2 | 3 | Checked: 89 - 24 ok, 1404 ok, 88 - 05 ok, 1984 -> `4` (title), 84 - 17 -> `17-4` (article 2). Many lines dropped, including the line `المادة الاولى : تعدل المادة 67` and `يصدر القانون التالي نصه`. Line 25 invents `15364` for 1984. Header `العدد 1` -> `العدد 7`. |
| A1990001.pdf | 3 | 3 | 3 | Checked: 89 - 25 ok, 88 - 02 ok, article 14 ok, 31 ديسمبر -> `1 ديسمبر`, 22 جمادى -> `2 جمادى`. Columns read in the right order. Some lines dropped (e.g. `3 - مشروع القانون المتضمن ضبط الميزانية للسنة`). |
| A1990057.pdf | 1 | 2 | 3 | Cover. Checked: issue 57 ok, 1411 ok, 90 - 36 ok, 90 - 37 -> `0 - 37` (the scan itself prints this 90 with a damaged 0 that looks like `9Q`), date `31 ديسمبر سنة 1990م` -> `1 دتسمدر سئة 0 آم`. Years 1991 merged with page numbers 1834/1984 into `1. 114` and `001. 164`. |
| A1990057.pdf | 2 | 3 | 3 | Checked: 90 - 36 ok, 1404 ok, article 3 ok, `20%` -> `7/220`, page number 1834 -> `114`. Dropped: `بناء على الدستور ... المادتان رقم 115` and `ديسمبر سنة 1989 من أموال الخزينة ...`. |
| A1990057.pdf | 3 | 3 | 4 | Checked: article 8 - 18 ok, `(10) سنوات` ok, `5.000 دج` ok, article 25 ok, `10 دنانير` -> `0 دنانير`. Running header inserted mid-page as `الغدد 87` (should be العدد 57). Dropped: `89 - 26 المؤرخ في 31 ديسمبر سنة 1989` and the line of article 12. |

Total: 19 of 30 checked numbers correct (63%).

## (c) Word order

Inside a line, Arabic word order is preserved (right-to-left reading order is kept in the output). Problems are at the layout level: on the index pages the two columns are merged line by line, and on A1990057 page 3 the running header is placed in the middle of the text.

## (d) Concrete OCR errors

1. Numbers lose their leading digits, most often at the start of a line: `31 ديسمبر` -> `1 ديسمبر`, `22 جمادى` -> `2 جمادى`, `14 جمادى` -> `4 جمادى`, `1410 الموافق` -> `0 الموافق`, `1984 المعدل` -> `4 المعدل`. It also happens mid-line: `تبلغ 10 دنانير` -> `تبلغ 0 دنانير` (A1990057 p.3), `سنة 1990 بالعمليات` -> `سنة 0 بالعمليات` (A1990001 p.3). The damaged number looks plausible, so nothing signals the error.
2. Whole lines are silently dropped, including an article heading: on A1990001 page 2 the line `المادة الاولى : تعدل المادة 67 من القانون رقم` is missing from the output.
3. Symbols and amounts are corrupted: `20%` -> `7/220` (A1990057 p.2), and `1984` -> `15364` (A1990001 p.2).

Smaller letter errors (mostly dot confusions between ب/ن/ي/ف/ق) also appear: `النسخة` -> `السبخة` and `العدد الأول` -> `العددن الآول` (A1990001 p.1), `بالنسبة` -> `بالنسية`, `الضرائب` -> `الضرائي`, `بدفع` -> `بدقع` (A1990057 pp.2-3).

## Conclusion

Arabic OCR is not usable on its own for statutory text: about one printed number in three is wrong and whole lines (even article headings) disappear without warning, although the body wording of most lines is readable. Numbers are critical because article numbers, dates, durations and amounts are exactly what a legal answer cites, and a wrong digit (`31` -> `1`, `20%` -> `7/220`) changes the rule while still looking valid. OCR output from these scans should therefore be flagged `ocr_low_quality` and checked by a human, or replaced by the French text layer or a verified transcription, before any number from it is used in an answer.
