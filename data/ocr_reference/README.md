# OCR Reference Pages (`data/ocr_reference/`)

Hand-typed ground-truth reference pages used by `python tools/run.py ocr-eval` to measure OCR accuracy (CER, WER, number recall, digit CER) and select preprocessing parameters objectively.

## Transcription Rules

1. **Type exactly as printed**: Transcribe the text character-for-character as **printed** on the PDF page, line by line, in normal logical reading order (right to left, top to bottom).
2. **Never copy from OCR or text layers**: Never copy-paste from an OCR draft or from an embedded PDF text layer (doing so introduces bias toward existing errors).
3. **Keep digits as printed**: Keep digits exactly as printed on the page (Western `0-9` or Arabic-Indic `٠-٩`).
4. **Do not add diacritics**: Type only the diacritics actually printed; never add tashkeel from memory.
5. **Do not correct errors**: Do not fix spelling, punctuation, spacing quirks, or anything that looks like a printing error on the original page.
6. **Unreadable characters**: Write `?` for any character you truly cannot read.
7. **Headers and footers**: Skip running page headers and footers **only** if you skip them consistently across every reference page, and explicitly record that choice in the first row of the sign-off table below.
8. **File naming**: Name each file `<pdf stem>_p<3-digit page>.txt` (UTF-8), where `p<NNN>` is the 1-based PDF page number (for example, `A1990017_p003.txt` for page 3 of `data/raw/A1990017.pdf`).
9. **Page selection**: Choose pages dense in legal numbers (article numbers, law numbers, dates, durations/quantities); provide **at least 2 pages**, ideally **3 pages from different issues**.
10. **Double-check sign-off**: A second team member must re-read each transcribed text file directly against the rendered page image and sign off in the table below.

## Reference Sign-Off Table

| file | typed by | checked by | date | notes |
| A1990017_p002.txt | AkramBFS | AnasGT | 2026-11-25 | LGTM |
| A1990017_p005.txt| AkramBFS | AnasGT | 2026-11-25 | LGTM |

## Held-Out Number Lists (`holdout/`)

`holdout/` holds the week 3 correction 2 check: for each held-out page, a list of every printed number (`*.numbers.txt`, one per line, reading order) and the OCR output frozen once with the chosen variant (`*.ara.ocr.txt`, `*.ara_best.ocr.txt`). These pages are never used to choose a variant, and `ocr-eval` does not read this folder. Score them with `python tools/ocr_holdout_score.py`; method and results are in `docs/results/ocr_holdout_arabic.md`.

| file | drafted by | checked by | date | notes |
| A1990001_p004.numbers.txt | AI agent (Claude Code) | AnasGT | 2026-12-04 | checked against the page image, no change |
| A1990057_p005.numbers.txt | AI agent (Claude Code) | AnasGT | 2026-12-04 | `28` and `1/307` fixed before scoring; order of two rows fixed in review |
