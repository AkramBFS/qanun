# Feature Index

Machine-generated mapping from feature IDs to code locations, tests, and demos.
Regenerate using `python tools/run.py index` (do not edit manually).

| Feature | Title | Location | Tests | Demo |
| :--- | :--- | :--- | :--- | :--- |
| F1.1 | source registry and JO index | - | - | - |
| F1.2 | polite downloader | - | - | - |
| F1.3 | PDF extraction (text or OCR) | backend/app/f1_collect/pdf_text.py:10<br>backend/app/f1_collect/pdf_text.py:33<br>backend/app/f1_collect/pdf_text.py:61 | backend/tests/f1_collect/test_pdf_text.py | make demo F=F2.1 |
| F1.4 | issue splitting | - | - | - |
| F1.5 | relevance filter | - | - | - |
| F2.1 | article segmentation | backend/app/common/models.py:6<br>backend/app/f2_structure/article_segmenter.py:39<br>backend/app/f2_structure/article_segmenter.py:68<br>backend/app/f2_structure/article_segmenter.py:123<br>backend/app/f2_structure/article_segmenter.py:362<br>backend/app/f2_structure/article_segmenter.py:521<br>backend/app/f2_structure/article_segmenter.py:672<br>backend/app/f2_structure/models.py:8<br>backend/app/f2_structure/models.py:33<br>backend/app/f2_structure/models.py:60<br>backend/app/f2_structure/models.py:87<br>backend/app/f2_structure/models.py:127<br>backend/app/f2_structure/normalize.py:29<br>backend/app/f2_structure/normalize.py:188<br>backend/app/f2_structure/patterns.py:145<br>backend/app/f2_structure/patterns.py:177<br>backend/app/f2_structure/report.py:166<br>backend/app/f2_structure/report.py:263<br>backend/app/f2_structure/report.py:290<br>backend/app/f2_structure/report.py:345 | backend/tests/f2_structure/test_normalize.py<br>backend/tests/f2_structure/test_select_headers.py<br>backend/tests/f2_structure/test_segment_lines.py<br>backend/tests/f2_structure/test_article_header.py<br>backend/tests/f2_structure/test_report.py | make demo F=F2.1 |
| F2.2 | hierarchy | backend/app/f2_structure/patterns.py:73<br>backend/app/f2_structure/patterns.py:99 | backend/tests/f2_structure/test_headings.py | make demo F=F2.1 |
| F2.3 | metadata | - | - | - |
| F2.4 | relation extraction | - | - | - |
| F2.5 | ontology tagging | - | - | - |
| F2.6 | review queue | - | - | - |
| F3.1 | amendment parsing | - | - | - |
| F3.2 | timeline application | - | - | - |
| F3.3 | as_of | - | - | - |
| F3.4 | diff | - | - | - |
| F4.1 | BM25 | - | - | - |
| F4.2 | dense | - | - | - |
| F4.3 | RRF fusion | - | - | - |
| F4.4 | ontology expansion | - | - | - |
| F4.5 | graph expansion and norm ranking | - | - | - |
| F4.6 | retrieval evaluation | - | - | - |
| F5.1 | query analysis | - | - | - |
| F5.2 | generation | - | - | - |
| F5.3 | verifier | - | - | - |
| F5.4 | rules and calculator | - | - | - |
| F5.5 | composition and confidence | - | - | - |
| F5.6 | refusal | - | - | - |
| F6.1 | ask page | frontend/src/pages/Home.jsx:4 | frontend/tests/Home.test.jsx | npm run dev |
| F6.2 | citation panel | - | - | - |
| F6.3 | Time Machine | - | - | - |
| F6.4 | Law Graph | - | - | - |
| F6.5 | Under the hood | - | - | - |
| F6.6 | evaluation dashboard | - | - | - |
| F7.1 | test set | - | - | - |
| F7.2 | runner | - | - | - |
| F7.3 | metrics | - | - | - |
| F7.4 | report tables | - | - | - |
| X1 | LLM gateway and cache | - | - | - |
| X2 | database and migrations | backend/app/common/db.py:7 | backend/tests/test_db.py | make demo F=X3 |
| X3 | config and secrets | backend/app/api/routes.py:13<br>backend/app/common/config.py:14<br>backend/app/common/config.py:43<br>backend/app/common/config.py:75<br>backend/app/main.py:8 | backend/tests/test_health.py<br>backend/tests/test_config.py | make demo F=X3 |
| X4 | logging and call counter | - | - | - |
