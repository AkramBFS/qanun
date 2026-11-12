# Feature Index

Machine-generated mapping from feature IDs to code locations, tests, and demos.
Regenerate using `python tools/run.py index` (do not edit manually).

| Feature | Title | Location | Tests | Demo |
| :--- | :--- | :--- | :--- | :--- |
| F1.1 | source registry and JO index | frontend/src/components/pages/AtelierPages.jsx:12 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F1.2 | polite downloader | - | - | - |
| F1.3 | PDF extraction (text or OCR) | backend/app/f1_collect/pdf_text.py:10<br>backend/app/f1_collect/pdf_text.py:33<br>backend/app/f1_collect/pdf_text.py:61<br>frontend/src/components/pane/WorkbenchTabs.jsx:789 | backend/tests/f1_collect/test_pdf_text.py<br>frontend/tests/WorkbenchTabs.test.jsx | make demo F=F2.1<br>npm run dev |
| F1.4 | issue splitting | - | - | - |
| F1.5 | relevance filter | - | - | - |
| F2.1 | article segmentation | backend/app/common/models.py:6<br>backend/app/f2_structure/article_segmenter.py:39<br>backend/app/f2_structure/article_segmenter.py:68<br>backend/app/f2_structure/article_segmenter.py:123<br>backend/app/f2_structure/article_segmenter.py:362<br>backend/app/f2_structure/article_segmenter.py:521<br>backend/app/f2_structure/article_segmenter.py:672<br>backend/app/f2_structure/loader.py:32<br>backend/app/f2_structure/loader.py:49<br>backend/app/f2_structure/loader.py:66<br>backend/app/f2_structure/loader.py:83<br>backend/app/f2_structure/loader.py:113<br>backend/app/f2_structure/loader.py:402<br>backend/app/f2_structure/loader.py:444<br>backend/app/f2_structure/models.py:8<br>backend/app/f2_structure/models.py:33<br>backend/app/f2_structure/models.py:60<br>backend/app/f2_structure/models.py:87<br>backend/app/f2_structure/models.py:127<br>backend/app/f2_structure/normalize.py:29<br>backend/app/f2_structure/normalize.py:188<br>backend/app/f2_structure/patterns.py:145<br>backend/app/f2_structure/patterns.py:177<br>backend/app/f2_structure/report.py:166<br>backend/app/f2_structure/report.py:263<br>backend/app/f2_structure/report.py:290<br>backend/app/f2_structure/report.py:345 | backend/tests/f2_structure/test_normalize.py<br>backend/tests/f2_structure/test_select_headers.py<br>backend/tests/f2_structure/test_segment_lines.py<br>backend/tests/f2_structure/test_loader.py<br>backend/tests/f2_structure/test_article_header.py<br>backend/tests/f2_structure/test_report.py | make demo F=F2.1<br>make demo F=X2 |
| F2.2 | hierarchy | backend/app/f2_structure/patterns.py:73<br>backend/app/f2_structure/patterns.py:99 | backend/tests/f2_structure/test_headings.py | make demo F=F2.1 |
| F2.3 | metadata | backend/app/f2_structure/manifest.py:53<br>backend/app/f2_structure/manifest.py:89<br>backend/app/f2_structure/manifest.py:120<br>backend/app/f2_structure/manifest.py:181<br>backend/app/f2_structure/manifest.py:233<br>backend/app/f2_structure/manifest.py:280 | backend/tests/f2_structure/test_manifest.py | make demo F=X2 |
| F2.4 | relation extraction | - | - | - |
| F2.5 | ontology tagging | - | - | - |
| F2.6 | review queue | frontend/src/components/pages/AtelierPages.jsx:373 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F3.1 | amendment parsing | - | - | - |
| F3.2 | timeline application | - | - | - |
| F3.3 | as_of | frontend/src/components/pages/BibliothequePage.jsx:12 | frontend/tests/BibliothequePage.test.jsx | npm run dev |
| F3.4 | diff | frontend/src/components/pane/WorkbenchTabs.jsx:475 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F4.1 | BM25 | - | - | - |
| F4.2 | dense | - | - | - |
| F4.3 | RRF fusion | frontend/src/components/turn/TurnOutcomes.jsx:279 | frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F4.4 | ontology expansion | - | - | - |
| F4.5 | graph expansion and norm ranking | - | - | - |
| F4.6 | retrieval evaluation | - | - | - |
| F5.1 | query analysis | - | - | - |
| F5.2 | generation | - | - | - |
| F5.3 | verifier | frontend/src/components/pane/WorkbenchTabs.jsx:677 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F5.4 | rules and calculator | frontend/src/components/turn/DerivationLadder.jsx:6<br>frontend/src/components/turn/DerivationLadder.jsx:44<br>frontend/src/components/turn/TurnOutcomes.jsx:6 | frontend/tests/DerivationLadder.test.jsx<br>frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F5.5 | composition and confidence | frontend/src/components/turn/AnswerSheet.jsx:107 | frontend/tests/AnswerSheet.test.jsx | npm run dev |
| F5.6 | refusal | frontend/src/components/turn/TurnOutcomes.jsx:141 | frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F6.1 | ask page | frontend/src/common/ErrorBoundary.jsx:5<br>frontend/src/common/useDismissableLayer.js:63<br>frontend/src/components/ask/AskSurface.jsx:9<br>frontend/src/components/ask/AskSurface.jsx:485<br>frontend/src/components/primitives/Icons.jsx:1<br>frontend/src/components/primitives/Primitives.jsx:5<br>frontend/src/components/primitives/Primitives.jsx:48<br>frontend/src/components/primitives/Primitives.jsx:123<br>frontend/src/components/primitives/Primitives.jsx:166<br>frontend/src/components/primitives/Primitives.jsx:276<br>frontend/src/components/primitives/Primitives.jsx:432<br>frontend/src/components/primitives/Primitives.jsx:545<br>frontend/src/components/shell/AppShell.jsx:22<br>frontend/src/components/shell/AppShell.jsx:578<br>frontend/src/components/shell/AppShell.jsx:818<br>frontend/src/components/shell/AppShell.jsx:886<br>frontend/src/components/turn/AnswerSheet.jsx:13<br>frontend/src/i18n/glossary.js:1<br>frontend/src/i18n/index.js:17<br>frontend/src/i18n/index.js:47<br>frontend/src/i18n/index.js:82<br>frontend/src/i18n/LocaleProvider.jsx:13<br>frontend/src/pages/Home.jsx:693 | tools/tests/test_ui_revision.py<br>tools/smoke.py<br>frontend/tests/Composer.test.jsx<br>frontend/tests/AskSurface.test.jsx<br>frontend/tests/Icons.test.jsx<br>frontend/tests/Primitives.test.jsx<br>frontend/tests/AppShell.test.jsx<br>frontend/tests/AnswerSheet.test.jsx<br>frontend/tests/i18n.test.js<br>frontend/tests/Home.test.jsx | make demo F=F6.1<br>npm run dev |
| F6.2 | citation panel | frontend/src/components/pane/WorkbenchPane.jsx:14<br>frontend/src/components/pane/WorkbenchTabs.jsx:10 | frontend/tests/WorkbenchPane.test.jsx<br>frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.3 | Time Machine | frontend/src/components/pane/WorkbenchTabs.jsx:241 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.4 | Law Graph | frontend/src/components/pages/GraphePage.jsx:7 | frontend/tests/GraphePage.test.jsx | npm run dev |
| F6.5 | Under the hood | frontend/src/components/turn/WorkLog.jsx:6<br>frontend/src/components/turn/WorkLog.jsx:240 | frontend/tests/WorkLog.test.jsx | npm run dev |
| F6.6 | evaluation dashboard | frontend/src/components/pages/AtelierPages.jsx:879 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F7.1 | test set | - | - | - |
| F7.2 | runner | - | - | - |
| F7.3 | metrics | - | - | - |
| F7.4 | report tables | - | - | - |
| X1 | LLM gateway and cache | backend/app/common/llm_types.py:6<br>backend/app/common/llm_types.py:18<br>backend/app/common/llm_types.py:30<br>backend/app/common/llm_types.py:64<br>backend/app/common/llm_types.py:80<br>backend/app/common/llm_types.py:96<br>backend/app/common/llm_types.py:114<br>backend/app/common/llm_types.py:126<br>backend/app/common/llm_types.py:138<br>backend/app/common/llm_types.py:171<br>backend/app/common/llm_types.py:187<br>backend/app/common/prompts.py:15<br>backend/app/common/prompts.py:28<br>backend/app/common/prompts.py:41<br>backend/app/common/prompts.py:62<br>backend/app/common/repository.py:712<br>backend/app/common/repository.py:736<br>backend/app/common/repository.py:779<br>backend/app/common/repository.py:840<br>backend/app/common/repository.py:867 | backend/tests/common/test_llm_gateway.py<br>backend/tests/common/test_prompts.py<br>backend/tests/common/test_repository.py | make demo F=X1 |
| X2 | database and migrations | backend/app/common/db.py:7<br>backend/app/common/migrate.py:17<br>backend/app/common/migrate.py:34<br>backend/app/common/migrate.py:51<br>backend/app/common/migrate.py:85<br>backend/app/common/migrate.py:102<br>backend/app/common/migrate.py:153<br>backend/app/common/migrate.py:223<br>backend/app/common/migrate.py:250<br>backend/app/common/migrate.py:278<br>backend/app/common/repository.py:54<br>backend/app/common/repository.py:74<br>backend/app/common/repository.py:116<br>backend/app/common/repository.py:177<br>backend/app/common/repository.py:197<br>backend/app/common/repository.py:238<br>backend/app/common/repository.py:316<br>backend/app/common/repository.py:336<br>backend/app/common/repository.py:374<br>backend/app/common/repository.py:426<br>backend/app/common/repository.py:496<br>backend/app/common/repository.py:547<br>backend/app/common/repository.py:576<br>backend/app/common/repository.py:605<br>backend/app/common/repository.py:630<br>backend/app/common/repository.py:672 | backend/tests/test_db.py<br>backend/tests/common/test_migrate.py<br>backend/tests/common/test_repository.py | make demo F=X3<br>make demo F=X2 |
| X3 | config and secrets | backend/app/api/routes.py:12<br>backend/app/common/config.py:14<br>backend/app/common/config.py:51<br>backend/app/common/config.py:139<br>backend/app/common/config.py:170<br>backend/app/main.py:8 | backend/tests/test_health.py<br>backend/tests/test_config.py | make demo F=X3 |
| X4 | logging and call counter | - | - | - |
