# Feature Index

Machine-generated mapping from feature IDs to code locations, tests, and demos.
Regenerate using `python tools/run.py index` (do not edit manually).

| Feature | Title | Location | Tests | Demo |
| :--- | :--- | :--- | :--- | :--- |
| F1.1 | source registry and JO index | frontend/src/components/pages/AtelierPages.jsx:12 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F1.2 | polite downloader | - | - | - |
| F1.3 | PDF extraction (text or OCR) | frontend/src/components/pane/WorkbenchTabs.jsx:789 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F1.4 | issue splitting | - | - | - |
| F1.5 | relevance filter | - | - | - |
| F2.1 | article segmentation | - | - | - |
| F2.2 | hierarchy | - | - | - |
| F2.3 | metadata | - | - | - |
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
| F6.1 | ask page | frontend/src/common/ErrorBoundary.jsx:5<br>frontend/src/common/useDismissableLayer.js:41<br>frontend/src/components/ask/AskSurface.jsx:9<br>frontend/src/components/ask/AskSurface.jsx:483<br>frontend/src/components/primitives/Icons.jsx:1<br>frontend/src/components/primitives/Primitives.jsx:5<br>frontend/src/components/primitives/Primitives.jsx:48<br>frontend/src/components/primitives/Primitives.jsx:123<br>frontend/src/components/primitives/Primitives.jsx:166<br>frontend/src/components/primitives/Primitives.jsx:276<br>frontend/src/components/primitives/Primitives.jsx:432<br>frontend/src/components/primitives/Primitives.jsx:545<br>frontend/src/components/shell/AppShell.jsx:22<br>frontend/src/components/shell/AppShell.jsx:569<br>frontend/src/components/shell/AppShell.jsx:809<br>frontend/src/components/shell/AppShell.jsx:877<br>frontend/src/components/turn/AnswerSheet.jsx:13<br>frontend/src/i18n/glossary.js:1<br>frontend/src/i18n/index.js:17<br>frontend/src/i18n/index.js:47<br>frontend/src/i18n/index.js:82<br>frontend/src/i18n/LocaleProvider.jsx:13<br>frontend/src/pages/Home.jsx:692 | tools/tests/test_ui_revision.py<br>frontend/tests/DismissableLayer.test.js<br>frontend/tests/Composer.test.jsx<br>frontend/tests/AskSurface.test.jsx<br>frontend/tests/Icons.test.jsx<br>frontend/tests/Primitives.test.jsx<br>frontend/tests/AppShell.test.jsx<br>frontend/tests/AnswerSheet.test.jsx<br>frontend/tests/i18n.test.js<br>frontend/tests/Home.test.jsx | make demo F=F6.1<br>npm run dev |
| F6.2 | citation panel | frontend/src/components/pane/WorkbenchPane.jsx:14<br>frontend/src/components/pane/WorkbenchTabs.jsx:10 | frontend/tests/WorkbenchPane.test.jsx<br>frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.3 | Time Machine | frontend/src/components/pane/WorkbenchTabs.jsx:241 | frontend/tests/WorkbenchTabs.test.jsx | npm run dev |
| F6.4 | Law Graph | frontend/src/components/pages/GraphePage.jsx:7 | frontend/tests/GraphePage.test.jsx | npm run dev |
| F6.5 | Under the hood | frontend/src/components/turn/WorkLog.jsx:6<br>frontend/src/components/turn/WorkLog.jsx:240 | frontend/tests/WorkLog.test.jsx | npm run dev |
| F6.6 | evaluation dashboard | frontend/src/components/pages/AtelierPages.jsx:879 | frontend/tests/AtelierPages.test.jsx | npm run dev |
| F7.1 | test set | - | - | - |
| F7.2 | runner | - | - | - |
| F7.3 | metrics | - | - | - |
| F7.4 | report tables | - | - | - |
| X1 | LLM gateway and cache | - | - | - |
| X2 | database and migrations | backend/app/common/db.py:7 | backend/tests/test_db.py | make demo F=X3 |
| X3 | config and secrets | backend/app/api/routes.py:13<br>backend/app/common/config.py:14<br>backend/app/common/config.py:43<br>backend/app/common/config.py:75<br>backend/app/main.py:8 | backend/tests/test_health.py<br>backend/tests/test_config.py | make demo F=X3 |
| X4 | logging and call counter | - | - | - |
