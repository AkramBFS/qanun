# Final Milestone Evaluation Report (`dev` Split, Offline Reproducible)

Generated from live SQLite `qa_run` / `qa_result` records (`runs #7–#11` in `data/db/jurideazor.sqlite`) using `EvalRunner` (`F7.2`), `f7_eval.metrics.summarize` (`F7.3`), and `f7_eval.tables.comparison_table` (`F7.4`).

## Experimental Setup

- **Corpus:** `234` article versions across `8` legal texts (`loi-90-11` FR `176` versions including pre/post-amendment dated versions for Arts. `42`, `44`, `73`, `73-1`, `73-4`; `loi-90-11-ar` AR `14` versions linked via `parallel_of_id`; hydrated amending texts `loi-91-29`, `decret-legislatif-94-03`, `ordonnance-96-21`, `ordonnance-97-02`, `ordonnance-97-03`; and `constitution-1996-extract` excluded from evaluation scoring per `D-039`). See `docs/results/corpus_stats.md`.
- **Dense Index:** `234/234` article versions embedded offline with locally cached `BAAI/bge-m3` (`data/embeddings/bge-m3.npz`, `HF_HUB_OFFLINE=1`).
- **Question Set (`data/questions/test_set_v1.csv`, `50` total):** `30` `dev` questions (`16` scorable in-scope, `2` skipped `constitution-1996-extract` per `D-039`, `8` `out_of_scope` refusals, `2` dated pre-existence refusals `Q016`/`Q018`, `2` abrogated-target rows `Q015`/`Q028` whose `loi-90-11#25/#26` versions were abrogated on `1997-01-11`), and `20` **frozen `heldout`** questions.
- **Refusal Calibration (`F5.6`):** `PIPELINE_MIN_TOP_SCORE=0.50` evaluated on `method_scores["dense"]` (cosine similarity) per `docs/results/refusal_threshold_calibration.md`.
- **Split Discipline (`D-021`/`D-022`):** **Zero held-out questions were read or scored during development.**

## 1. Five-Configuration Comparison (`dev` Split, `k=10`, `use_llm=False`)

| Run | Retriever | n | Hit@1 | Hit@3 | Hit@5 | MRR | Refusal Acc | Citation Val |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| dev-final-bm25 (run `#7`) | bm25 | 16 | 0.312 | 0.625 | 0.750 | 0.506 | 0.000 | - |
| dev-final-dense (run `#8`) | dense | 16 | 0.500 | 1.000 | 1.000 | 0.740 | 0.333 | - |
| dev-final-hybrid (run `#9`) | hybrid | 16 | 0.562 | 0.875 | 0.938 | 0.742 | 0.583 | - |
| dev-final-hybrid-ontology (run `#10`) | hybrid_ontology | 16 | 0.625 | 0.875 | 0.938 | 0.773 | 0.583 | - |
| dev-final-hybrid-graph (run `#11`) | hybrid_graph | 16 | 0.625 | 0.875 | 0.938 | 0.773 | 0.583 | - |

*Note:* `Citation Val` is `-` (`not computable`) when `use_llm=False` because Q6 generation and Q7 citation verification do not run in retrieval-only mode. Offline `CacheOnlyBackend` LLM replay on `dev` (`use_llm=True, --offline`) skipped all `30` questions (`0` live network calls) because the local SQLite `llm_cache` contains no entries matching the updated 50-question prompt hashes; see `docs/results/real_model_dev_run.md` for the prior real-model citation validity run (`0.929`, `13/14`).

## 2. Stratified Breakdown (`dev-final-hybrid-graph`, run `#11`)

### By Language

| Language | Scorable `n` | Skipped | Hit@1 | Hit@3 | Hit@5 | MRR | Refusal Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `fr` | 14 | 2 | 0.714 | 1.000 | 1.000 | 0.857 | 0.636 |
| `ar` | 2 | 0 | 0.000 | 0.000 | 0.500 | 0.183 | 0.000 |

### By Level

| Level | Scorable `n` | Skipped | Hit@1 | Hit@3 | Hit@5 | MRR | Refusal Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `direct` | 8 | 2 | 0.250 | 0.750 | 0.875 | 0.546 | 0.000 |
| `combined` | 4 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | - |
| `practical` | 1 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `dated` | 3 | 0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| `out_of_scope` | 0 | 0 | - | - | - | - | 0.875 |

## 3. Diagnostic Findings (Oral-Defence Notes)

1. **Ontology Gain (`hybrid` -> `hybrid_ontology`):** Verified concepts (`D-034`, `draft-unverified` excluded by default) lifted overall Hit@1 from `0.562` to `0.625` (`+0.063`) and MRR from `0.742` to `0.773` (`+0.031`).
2. **Dated Retrieval Solved:** Loading dated 1990/1991/1996 versions for Arts. `42`, `44`, `73`, `73-1`, and `73-4` lifted answerable `dated` questions (`Q031`, `Q033`, `Q038`) to `1.000` Hit@1 and `1.000` MRR.
3. **Arabic Parallel-Text Retrieval (`Q026`):** Because genuine Arabic `loi-90-11-ar` (Arts. `20–33`, linked via `parallel_of_id`) is now indexed, Arabic question `Q026` retrieves `loi-90-11-ar#20` at **rank 1** (ahead of French `loi-90-11#20` at rank 5). Strict ref-string matching in `test_set_v1.csv` expects `loi-90-11#20`, explaining why `ar` Hit@1 reads `0.000` even though the exact Arabic provision was returned first.
4. **Hydrated Amending Texts (`Q003`, `Q032`, `Q015`):** On `Q003` and `Q032`, `ordonnance-96-21#6` (the amending article that rewrote Art. 42) ranks 1st and `loi-90-11#42` ranks 2nd. On `Q015` (whose original `loi-90-11#26` was abrogated in 1997), `ordonnance-97-03#6` (the in-force daily amplitude rule) ranks 1st.
5. **Deterministic Refusal Layer:** At `PIPELINE_MIN_TOP_SCORE=0.50`, `7/8` (`0.875`) `out_of_scope` dev questions are refused deterministically without any LLM call and with `0/16` (`0%`) false refusals on in-scope questions. The remaining `out_of_scope` item (`Q020`, French labour law paid leave) relies on Q1 LLM scope detection (`in_scope=False`), and pre-existence dated refusals (`Q016`, `Q018`) rely on Q6/Q7 grounded verification.
6. **Related Subsystem & Stretch Benchmarks:**
   - F1.5 Relevance Filter (`48` unseen texts, `44/48` human-verified; `V2-009`, `V2-010`, `V2-023`, `V2-024` unsure): Precision `0.7692`, Recall `0.8333`, F1 `0.8000`, `5` borderline LLM calls (`docs/results/f1_5_relevance_eval_v2.md`; supersedes the leaked 102-text set).
   - F5.6 Refusal Threshold Calibration: Precision `1.000`, Recall `0.875`, F1 `0.933` at `tau=0.50` (`docs/results/refusal_threshold_calibration.md`).
   - Stretch Experiment (Simple Chain vs. Bounded Agentic Loop on `dev`): Hybrid Hit@1 `0.556 -> 0.667`, MRR `0.706 -> 0.761`; BM25 Hit@10 `0.778 -> 0.833`, MRR `0.505 -> 0.524` (`docs/results/chain_vs_agentic_eval.md`).

## 4. Frozen Held-Out Evaluation Command (Run Once at Feature Freeze)

Per `D-021`/`D-022`, run the final single-shot held-out evaluation only after Lead feature-freeze sign-off:

```bash
PIPELINE_MIN_TOP_SCORE=0.50 HF_HUB_OFFLINE=1 python tools/run.py eval \
  --split heldout --allow-heldout \
  --retriever hybrid_graph --k 10 \
  --name heldout-final-hybrid-graph \
  --out docs/results/heldout_final_eval.md
```

Add `--use-llm` (with `LLM_MODE=real` and `GROQ_API_KEY` set in `.env`) to include live Q1/Q6/Q7 citation validity and full refusal accuracy on the frozen held-out split.
