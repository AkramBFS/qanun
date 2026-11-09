# Feature Index

Machine-generated mapping from feature IDs to code locations, tests, and demos.
Regenerate using `python tools/run.py index` (do not edit manually).

| Feature | Title | Location | Tests | Demo |
| :--- | :--- | :--- | :--- | :--- |
| F1.1 | source registry and JO index | frontend/src/components/pages/AtelierPages.jsx:12 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F1.2 | polite downloader | - | - | - |
| F1.3 | PDF extraction (text or OCR) | - | - | - |
| F1.4 | issue splitting | - | - | - |
| F1.5 | relevance filter | - | - | - |
| F2.1 | article segmentation | - | - | - |
| F2.2 | hierarchy | - | - | - |
| F2.3 | metadata | - | - | - |
| F2.4 | relation extraction | - | - | - |
| F2.5 | ontology tagging | - | - | - |
| F2.6 | review queue | frontend/src/components/pages/AtelierPages.jsx:339 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F3.1 | amendment parsing | - | - | - |
| F3.2 | timeline application | - | - | - |
| F3.3 | as_of | frontend/src/components/pages/BibliothequePage.jsx:11 | frontend/tests/BibliothequePage.test.jsx | npm run dev |
| F3.4 | diff | frontend/src/components/pane/WorkbenchTabs.jsx:621 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F4.1 | BM25 | - | - | - |
| F4.2 | dense | - | - | - |
| F4.3 | RRF fusion | frontend/src/components/turn/TurnOutcomes.jsx:280 | frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F4.4 | ontology expansion | - | - | - |
| F4.5 | graph expansion and norm ranking | - | - | - |
| F4.6 | retrieval evaluation | - | - | - |
| F5.1 | query analysis | - | - | - |
| F5.2 | generation | - | - | - |
| F5.3 | verifier | frontend/src/components/pane/WorkbenchTabs.jsx:903 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F5.4 | rules and calculator | frontend/src/components/turn/DerivationLadder.jsx:6<br>frontend/src/components/turn/DerivationLadder.jsx:40<br>frontend/src/components/turn/TurnOutcomes.jsx:6 | frontend/tests/DerivationLadder.test.jsx<br>frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F5.5 | composition and confidence | frontend/src/components/turn/AnswerSheet.jsx:103 | frontend/tests/AnswerSheet.test.jsx | npm run dev |
| F5.6 | refusal | frontend/src/components/turn/TurnOutcomes.jsx:138 | frontend/tests/TurnOutcomes.test.jsx | npm run dev |
| F6.1 | ask page | frontend/src/components/ask/AskSurface.jsx:14<br>frontend/src/components/ask/AskSurface.jsx:479<br>frontend/src/components/pages/GalleryPage.jsx:43<br>frontend/src/components/primitives/Icons.jsx:1<br>frontend/src/components/primitives/Primitives.jsx:5<br>frontend/src/components/primitives/Primitives.jsx:46<br>frontend/src/components/primitives/Primitives.jsx:115<br>frontend/src/components/primitives/Primitives.jsx:155<br>frontend/src/components/primitives/Primitives.jsx:258<br>frontend/src/components/primitives/Primitives.jsx:412<br>frontend/src/components/primitives/Primitives.jsx:515<br>frontend/src/components/shell/AppShell.jsx:24<br>frontend/src/components/shell/AppShell.jsx:499<br>frontend/src/components/shell/AppShell.jsx:730<br>frontend/src/components/shell/AppShell.jsx:799<br>frontend/src/components/shell/AppShell.jsx:973<br>frontend/src/components/turn/AnswerSheet.jsx:14<br>frontend/src/i18n/fr.js:1<br>frontend/src/i18n/glossary.js:1<br>frontend/src/i18n/index.js:14<br>frontend/src/i18n/LocaleProvider.jsx:13<br>frontend/src/pages/Home.jsx:33 | frontend/tests/Composer.test.jsx<br>frontend/tests/AskSurface.test.jsx<br>frontend/tests/GalleryPage.test.jsx<br>frontend/tests/Icons.test.jsx<br>frontend/tests/Primitives.test.jsx<br>frontend/tests/AppShell.test.jsx<br>frontend/tests/AnswerSheet.test.jsx<br>frontend/tests/frTypography.test.js<br>frontend/tests/i18n.test.js<br>frontend/tests/Home.test.jsx | npm run dev |
| F6.2 | citation panel | frontend/src/components/pane/WorkbenchPane.jsx:21<br>frontend/src/components/pane/WorkbenchTabs.jsx:15<br>frontend/src/components/pane/WorkbenchTabs.jsx:1112 | frontend/tests/WorkbenchPane.test.jsx<br>frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.3 | Time Machine | frontend/src/components/pane/WorkbenchTabs.jsx:267 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.4 | Law Graph | frontend/src/components/pages/GraphePage.jsx:13 | frontend/tests/GraphePage.test.jsx | npm run dev |
| F6.5 | Under the hood | frontend/src/components/pane/WorkbenchTabs.jsx:1032<br>frontend/src/components/turn/WorkLog.jsx:5<br>frontend/src/components/turn/WorkLog.jsx:226 | frontend/tests/WorkbenchTabs.test.jsx<br>frontend/tests/WorkLog.test.jsx | npm run dev |
| F6.6 | evaluation dashboard | frontend/src/components/pages/AtelierPages.jsx:758 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F7.1 | test set | - | - | - |
| F7.2 | runner | - | - | - |
| F7.3 | metrics | - | - | - |
| F7.4 | report tables | - | - | - |
| X1 | LLM gateway and cache | - | - | - |
| X2 | database and migrations | backend/app/common/db.py:7 | backend/tests/test_db.py | make demo F=X3 |
| X3 | config and secrets | backend/app/api/routes.py:13<br>backend/app/common/config.py:14<br>backend/app/common/config.py:43<br>backend/app/common/config.py:75<br>backend/app/main.py:8 | backend/tests/test_health.py<br>backend/tests/test_config.py | make demo F=X3 |
| X4 | logging and call counter | - | - | - |
