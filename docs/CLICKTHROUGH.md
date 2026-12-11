# System Clickthrough Map

Traces user interactions through HTTP endpoints, backend entry functions, touched database tables, implementing features, and live status.

| Action | Endpoint | Entry function | Tables touched | Features | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Check service, DB lock, index health & LLM call count (E24) | `GET /api/health` | `health_check` / `inspect_db_health` | `legal_text`, `article_version`, `fts_article`, `article_embedding`, `llm_call_log` | X3, X2, X4, F6 | works |
| Ask a question (any language, reply language, `@` scope filter, E22/E23, B-002 trace) | `POST /api/ask` | `ask_question` / `AnswerPipeline.run` | `legal_text`, `article`, `structural_unit`, `article_version`, `fts_article`, `article_embedding`, `text_relation`, `rule_card`, `llm_cache`, `llm_call_log` | F5, F4, F3, F6.1, F6.5, X4 | works |
| Stream live Q0..Q8 stages and final answer (NDJSON) | `POST /api/ask/stream` | `ask_question_stream` / `AnswerPipeline.run` | Same as `POST /api/ask` | F5.5, F6.1, F6.5 | works |
| Open a cited article (`Citation` panel) & move date slider (`Time Machine` tab) | `GET /api/article/{ref_key}/{number}` (`?as_of=`) | `get_article_detail` / `VersionManager.as_of` | `legal_text`, `article`, `article_version`, `text_relation`, `structural_unit` | F6.2, F6.3, F3.3 | works |
| Compare two versions of the same article (`Compare` tab) | `GET /api/article/{ref_key}/{number}/diff` | `get_article_diff` / `VersionManager.diff` | `legal_text`, `article`, `article_version` | F3.4, F6.2 | works |
| Compare two versions across different articles (Option B1, e.g. abrogated vs replacement) | `GET /api/diff` | `get_versions_diff` / `compute_word_diff` | `article_version`, `article`, `legal_text` | F3.4, F6.2, F6.3 | works |
| View live official PDF page facsimile (`Citation > Source`) | `GET /api/source-documents/{doc_id}/page/{page_num}` | `get_source_document_page` / `fetch_source_document` | `source_document` | F6.2, F1.3 | works |
| Search articles live for Command Palette autocomplete (`Cmd/Ctrl+K`) | `GET /api/articles` | `search_articles` / `search_articles_autocomplete` | `legal_text`, `article`, `article_version`, `source_document` | F6.1, X2 | works |
| View Law Graph with Cytoscape.js (`Law graph` page) | `GET /api/graph` | `get_graph` / `GraphService.export` | `legal_text`, `text_relation` | F6.4, F4.5 | works |
| Run the evaluation test set (`Workshop > Evaluation`) | `POST /api/eval/run` | `run_evaluation` / `EvalRunner.run_all` | `qa_test`, `qa_run`, `qa_result` | F6.6, F7.2 | works |
| List saved evaluation runs (`Workshop > Evaluation`) | `GET /api/eval/runs` | `list_eval_runs` / `EvalRunner.list_runs` | `qa_run`, `qa_result` | F6.6, F7.2 | works |
| Load & compare saved evaluation runs (`Workshop > Evaluation`) | `GET /api/eval/runs/{run_id}` | `get_eval_run` / `EvalRunner.load_run` | `qa_run`, `qa_result`, `qa_test` | F6.6, F7.2 | works |
| List review items & progress (`Workshop > Review`) | `GET /api/review/items` | `list_review_items` / `ReviewQueue.list_items` | `text_relation`, `rule_card`, `article_concept`, `boundary_review`, `review_decision` | F2.6, F6 | works |
| Submit a review decision & trigger F3.2 timeline update (`Workshop > Review`) | `POST /api/review/{kind}/{item_id}` | `submit_review_decision` / `ReviewQueue.decide` | `text_relation`, `rule_card`, `article_concept`, `boundary_review`, `review_decision`, `article_version` | F2.6, F3.2, F6 | works |
| Run collection pipeline (`Workshop > Collect`) | `POST /api/collect/run` | `run_collection` / `CollectionPipeline.run_api` | `source`, `source_document`, `legal_text`, `article`, `article_version`, `boundary_review` | F1.5, F6 | works |
| View live corpus statistics & registered sources (`Workshop > Collect`) | `GET /api/corpus/stats` | `get_corpus_stats` / `fetch_corpus_stats` | `source`, `source_document`, `legal_text`, `structural_unit`, `article`, `article_version`, `text_relation`, `fts_article`, `article_embedding` | X2, F1.1, F6 | works |
| List legal texts in corpus & `@` / command palette (`Library`) | `GET /api/texts` | `list_corpus_texts` / `list_legal_texts` | `legal_text`, `source_document`, `article` | X2, F6 | works |
| Read one legal text in 3-column reader & article provenance (`Library`, `Citation > Source`) | `GET /api/texts/{ref_key}` | `get_legal_text_detail` / `fetch_legal_text_by_ref` | `legal_text`, `source_document`, `structural_unit`, `article`, `article_version`, `text_relation` | X2, F6, F6.2 | works |
