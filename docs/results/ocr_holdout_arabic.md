# Arabic OCR on Held-Out Pages (F1.3, week 3 correction 2)

Question from the week 3 feedback: does the OCR configuration chosen on two tuning pages still hold on other pages? It is tested here on two pages that were never used to choose it: JO No. 1 (1990) p. 4 and JO No. 57 (1990) p. 5.

## Setup

- Configuration: the one already chosen in `data/manifests/ocr.chosen.json` (`d200_denoise_clahe_x1.5_psm3`), unchanged. The pipeline default model is `ara`; `ara_best` is shown for comparison only.
- Engine: Tesseract 5.4.0.20240606. Model, PDF and output hashes are in `data/ocr_reference/holdout/manifest.json` (written at OCR time, when the outputs were named `<page>.<model>.txt`; they were renamed `<page>.<model>.ocr.txt` here, content unchanged).
- OCR was run once, on 2026-12-01, and the outputs were frozen (`*.ocr.txt`) before any scoring. Nothing was tuned on these pages.
- Pages: `data/raw/A1990001.pdf` page 4 and `data/raw/A1990057.pdf` page 5 (1-based PDF pages), chosen because they are dense in article numbers, dates and amounts.
- Reference: one file per page listing every number printed on the page, one per line, in reading order (`*.numbers.txt`). Numbers written in words are not included.
- Metrics, from `app.f1_collect.ocr_metrics`: number recall (share of printed numbers found in the OCR output, each occurrence counted), number precision (share of OCR numbers that are in the list) and digit CER (edit distance on the digit sequence divided by its length).
- Command: `python tools/ocr_holdout_score.py`

## How the reference lists were made

The two lists were first drafted by an AI coding agent (Claude Code) reading the page images. Three differences from that draft were fixed before scoring: an unreadable `2?` resolved to `28`, and `307` followed by `1` merged into the single token `1/307` as printed. On 2026-12-04, Anas (member D) checked every number of both lists against the page images, row by row, and corrected the order of two rows on JO 57 p. 5 (order does not change the scores). The lists were not read by a second, independent person.

## Results

| page | model | numbers | found | number recall | number precision | digit CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Tuning pages (JO 17/1990 pp. 2 and 5), for comparison | ara | 129 | - | 0.981 | 0.995 | 0.140 |
| JO 1/1990 p. 4 | **ara** | 43 | 36 | **0.837** | 0.923 | **0.181** |
| JO 57/1990 p. 5 | **ara** | 47 | 30 | **0.638** | 0.714 | **0.304** |
| **Held-out, both pages** | **ara** | **90** | **66** | **0.733** | - | - |
| JO 1/1990 p. 4 | ara_best | 43 | 35 | 0.814 | 0.897 | 0.167 |
| JO 57/1990 p. 5 | ara_best | 47 | 30 | 0.638 | 0.750 | 0.339 |

Numbers missing from the OCR output (chosen model `ara`):

- JO 1/1990 p. 4: 12, 1988, 2, 20 (printed `20٪`), 28, 4, 88.
- JO 57/1990 p. 5: 1/307, 11, 12, 12, 14, 1800, 1800, 1837, 2, 2, 242, 243, 25, 257, 257, 28, 333.

## Conclusion

The chosen configuration does not hold outside its tuning pages. Number recall falls from 0.98 on the tuning pages to 0.84 and 0.64 on the two held-out pages (66 of 90 numbers, 0.73), and the digit error rate rises from 0.14 to 0.18 and 0.30. `ara_best` is not better. The tuning score was therefore optimistic: it measured the pages the configuration was chosen on.

This agrees with the earlier trial (`docs/results/ocr_trial_arabic.md`, 19 of 30 numbers, different method): numbers taken from Arabic OCR must not reach an answer without a human check. Lost numbers include article numbers, law numbers and amounts, exactly the values a legal answer cites.

## Limits

- Two pages only, from two issues of 1990.
- Each list was checked by one person; a second independent reading would make the reference stronger.
- Only numbers are measured, not the words (no CER or WER, because the full pages were not typed).
