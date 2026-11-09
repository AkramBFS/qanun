# System Clickthrough Map

Traces user interactions through HTTP endpoints, backend entry functions, touched database tables, and implementing features.

| Action | Endpoint | Entry function | Tables touched | Features |
| :--- | :--- | :--- | :--- | :--- |
| Ask a question | `POST /api/ask` | `AnswerPipeline.run` | `article_version`, `fts_article`, `article_embedding`, `text_relation`, `llm_cache` | F5, F4, F3, F6.1 |
| Expand work log step details | `POST /api/ask` (trace payload) | `AnswerPipeline.run` | `llm_cache` | F6.5, F5.3 |
| Open a cited article (`Article` tab) | `GET /api/article/{id}` | `article_detail` | `article`, `article_version`, `text_relation`, `legal_text` | F6.2, F3 |
| Move the date slider (`Time Machine` tab) | `GET /api/article/{id}?as_of=` | `VersionManager.as_of` | `article_version` | F3.3, F6.3 |
| Compare article versions (`Compare` tab) | `GET /api/article/{id}/diff` | `VersionManager.diff` | `article_version` | F3.4, F6.2 |
| See the text graph (`Text graph` page) | `GET /api/graph` | `GraphService.export` | `legal_text`, `text_relation` | F6.4 |
| Run collection pipeline (`Workshop › Collect`) | `POST /api/collect/run` | `CollectionPipeline.run` | `legal_text`, `article`, `article_version` | F1.1, F1.2, F1.5 |
| Review an extraction (`Workshop › Review`) | `POST /api/review/{id}` | `ReviewQueue.validate` | `text_relation`, `rule_card` | F2.6 |
| Run the test set (`Workshop › Evaluation`) | `POST /api/eval/run` | `EvalRunner.run_all` | `qa_test`, `qa_run`, `qa_result` | F6.6, F7 |
