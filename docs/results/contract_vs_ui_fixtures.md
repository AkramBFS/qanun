# Contract vs UI Fixtures Alignment

## fake_ui_turns.json

| Path | Leaf key | Same name in a model? |
| --- | --- | --- |
| `_notice` | `_notice` | no |
| `demo_questions[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `demo_questions[].primary` | `primary` | no |
| `demo_questions[].label.en` | `en` | no |
| `demo_questions[].label.fr` | `fr` | no |
| `demo_questions[].prompt.en` | `en` | no |
| `demo_questions[].prompt.fr` | `fr` | no |
| `demo_questions[].turn_id` | `turn_id` | no |
| `recents[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `recents[].title.en` | `en` | no |
| `recents[].title.fr` | `fr` | no |
| `recents[].outcome` | `outcome` | no |
| `recents[].time.en` | `en` | no |
| `recents[].time.fr` | `fr` | no |
| `recents[].turn_ref` | `turn_ref` | no |
| `turns.turn-direct.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-direct.title.en` | `en` | no |
| `turns.turn-direct.title.fr` | `fr` | no |
| `turns.turn-direct.user_prompt.en` | `en` | no |
| `turns.turn-direct.user_prompt.fr` | `fr` | no |
| `turns.turn-direct.retained_date.en` | `en` | no |
| `turns.turn-direct.retained_date.fr` | `fr` | no |
| `turns.turn-direct.question_type.en` | `en` | no |
| `turns.turn-direct.question_type.fr` | `fr` | no |
| `turns.turn-direct.time_ago.en` | `en` | no |
| `turns.turn-direct.time_ago.fr` | `fr` | no |
| `turns.turn-direct.outcome` | `outcome` | no |
| `turns.turn-direct.work_log.total_duration.en` | `en` | no |
| `turns.turn-direct.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-direct.work_log.steps_count` | `steps_count` | no |
| `turns.turn-direct.work_log.summary_dots.en` | `en` | no |
| `turns.turn-direct.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-direct.work_log.regenerations` | `regenerations` | no |
| `turns.turn-direct.work_log.model_calls` | `model_calls` | no |
| `turns.turn-direct.work_log.code_steps` | `code_steps` | no |
| `turns.turn-direct.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-direct.work_log.groups[].title.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-direct.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-direct.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-direct.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-direct.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.in_scope.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.in_scope.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.difficulty.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.difficulty.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.as_of_date.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.as_of_date.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.facts[].en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.facts[].fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q1_grid.concepts` | `concepts` | yes (Analysis) |
| `turns.turn-direct.work_log.groups[].stages[].expansions[].from` | `from` | no |
| `turns.turn-direct.work_log.groups[].stages[].expansions[].to` | `to` | no |
| `turns.turn-direct.work_log.groups[].stages[].micro_result` | `micro_result` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.filter_label.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.filter_label.fr` | `fr` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.bm25[].art_id` | `art_id` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.bm25[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.bm25[].score` | `score` | yes (QuestionOutcome, RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.bm25[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.dense[].art_id` | `art_id` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.dense[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.dense[].score` | `score` | yes (QuestionOutcome, RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.dense[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.rrf[].art_id` | `art_id` | no |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.rrf[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.rrf[].score` | `score` | yes (QuestionOutcome, RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].q3_columns.rrf[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.work_log.groups[].stages[].model_info.en` | `en` | no |
| `turns.turn-direct.work_log.groups[].stages[].model_info.fr` | `fr` | no |
| `turns.turn-direct.answer.seal_label.en` | `en` | no |
| `turns.turn-direct.answer.seal_label.fr` | `fr` | no |
| `turns.turn-direct.answer.regenerated` | `regenerated` | no |
| `turns.turn-direct.answer.short_answer[].text.en` | `en` | no |
| `turns.turn-direct.answer.short_answer[].text.fr` | `fr` | no |
| `turns.turn-direct.answer.short_answer[].claims[].marker` | `marker` | no |
| `turns.turn-direct.answer.short_answer[].claims[].art_id` | `art_id` | no |
| `turns.turn-direct.answer.short_answer[].claims[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-direct.answer.short_answer[].claims[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.answer.short_answer[].claims[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-direct.answer.explanation.callouts[].type` | `type` | no |
| `turns.turn-direct.answer.explanation.callouts[].label.en` | `en` | no |
| `turns.turn-direct.answer.explanation.callouts[].label.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.callouts[].body.en` | `en` | no |
| `turns.turn-direct.answer.explanation.callouts[].body.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.callouts[].action_label.en` | `en` | no |
| `turns.turn-direct.answer.explanation.callouts[].action_label.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.callouts[].action_tab` | `action_tab` | no |
| `turns.turn-direct.answer.explanation.callouts[].art_id` | `art_id` | no |
| `turns.turn-direct.answer.explanation.sections[].heading.en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].heading.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.sections[].paragraphs[].en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].paragraphs[].fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.answer.explanation.sections[].quote.before` | `before` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.highlight` | `highlight` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.after` | `after` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.text` | `text` | yes (CitedArticle, DiffSegment) |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.article` | `article` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.validity.en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.validity.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.page` | `page` | no |
| `turns.turn-direct.answer.explanation.sections[].quote.attribution.art_id` | `art_id` | no |
| `turns.turn-direct.answer.explanation.sections[].table.headers.en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].table.headers.fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.sections[].table.rows[].en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].table.rows[].fr` | `fr` | no |
| `turns.turn-direct.answer.explanation.sections[].table.rows[].status` | `status` | yes (Answer, GraphEdge, QuestionOutcome, ReviewItem, StageTrace, TextRelationView, VersionLookup) |
| `turns.turn-direct.answer.explanation.sections[].table.rows[].label.en` | `en` | no |
| `turns.turn-direct.answer.explanation.sections[].table.rows[].label.fr` | `fr` | no |
| `turns.turn-direct.answer.citations[].marker` | `marker` | no |
| `turns.turn-direct.answer.citations[].art_id` | `art_id` | no |
| `turns.turn-direct.answer.citations[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-direct.answer.citations[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-direct.answer.citations[].text_name.en` | `en` | no |
| `turns.turn-direct.answer.citations[].text_name.fr` | `fr` | no |
| `turns.turn-direct.answer.citations[].article_num` | `article_num` | no |
| `turns.turn-direct.answer.citations[].version_badge.en` | `en` | no |
| `turns.turn-direct.answer.citations[].version_badge.fr` | `fr` | no |
| `turns.turn-direct.answer.citations[].supporting_sentence` | `supporting_sentence` | no |
| `turns.turn-direct.answer.citations[].validated` | `validated` | yes (RuleCard) |
| `turns.turn-direct.answer.citations[].validated_by` | `validated_by` | no |
| `turns.turn-direct.answer.citations[].jo_ref` | `jo_ref` | no |
| `turns.turn-direct.answer.citations[].is_circulaire` | `is_circulaire` | no |
| `turns.turn-direct.answer.confidence.level` | `level` | yes (ConfidenceDecision, EvalQuestion) |
| `turns.turn-direct.answer.confidence.label.en` | `en` | no |
| `turns.turn-direct.answer.confidence.label.fr` | `fr` | no |
| `turns.turn-direct.answer.confidence.capped` | `capped` | no |
| `turns.turn-direct.answer.confidence.signals[].label.en` | `en` | no |
| `turns.turn-direct.answer.confidence.signals[].label.fr` | `fr` | no |
| `turns.turn-direct.answer.confidence.signals[].value.en` | `en` | no |
| `turns.turn-direct.answer.confidence.signals[].value.fr` | `fr` | no |
| `turns.turn-direct.answer.confidence.limits[].en` | `en` | no |
| `turns.turn-direct.answer.confidence.limits[].fr` | `fr` | no |
| `turns.turn-direct.answer.verifier_checks[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-direct.answer.verifier_checks[].name.en` | `en` | no |
| `turns.turn-direct.answer.verifier_checks[].name.fr` | `fr` | no |
| `turns.turn-direct.answer.verifier_checks[].passed` | `passed` | yes (CheckResult, VerificationReport) |
| `turns.turn-direct.answer.verifier_checks[].evidence.en` | `en` | no |
| `turns.turn-direct.answer.verifier_checks[].evidence.fr` | `fr` | no |
| `turns.turn-practical.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.title.en` | `en` | no |
| `turns.turn-practical.title.fr` | `fr` | no |
| `turns.turn-practical.user_prompt.en` | `en` | no |
| `turns.turn-practical.user_prompt.fr` | `fr` | no |
| `turns.turn-practical.retained_date.en` | `en` | no |
| `turns.turn-practical.retained_date.fr` | `fr` | no |
| `turns.turn-practical.question_type.en` | `en` | no |
| `turns.turn-practical.question_type.fr` | `fr` | no |
| `turns.turn-practical.time_ago.en` | `en` | no |
| `turns.turn-practical.time_ago.fr` | `fr` | no |
| `turns.turn-practical.outcome` | `outcome` | no |
| `turns.turn-practical.work_log.total_duration.en` | `en` | no |
| `turns.turn-practical.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-practical.work_log.steps_count` | `steps_count` | no |
| `turns.turn-practical.work_log.summary_dots.en` | `en` | no |
| `turns.turn-practical.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-practical.work_log.regenerations` | `regenerations` | no |
| `turns.turn-practical.work_log.retry_notice.en` | `en` | no |
| `turns.turn-practical.work_log.retry_notice.fr` | `fr` | no |
| `turns.turn-practical.work_log.failed_checks_on_first_try[].en` | `en` | no |
| `turns.turn-practical.work_log.failed_checks_on_first_try[].fr` | `fr` | no |
| `turns.turn-practical.work_log.model_calls` | `model_calls` | no |
| `turns.turn-practical.work_log.code_steps` | `code_steps` | no |
| `turns.turn-practical.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.work_log.groups[].title.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-practical.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-practical.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-practical.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.in_scope.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.in_scope.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.difficulty.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.difficulty.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.as_of_date.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.as_of_date.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.facts[].en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.facts[].fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].q1_grid.concepts` | `concepts` | yes (Analysis) |
| `turns.turn-practical.work_log.groups[].stages[].tool_call.name` | `name` | yes (CheckResult, Fact, RuleCard, RunConfig, StageTrace) |
| `turns.turn-practical.work_log.groups[].stages[].tool_call.inputs` | `inputs` | yes (DerivationStep) |
| `turns.turn-practical.work_log.groups[].stages[].tool_call.output` | `output` | yes (DerivationStep) |
| `turns.turn-practical.work_log.groups[].stages[].model_info.en` | `en` | no |
| `turns.turn-practical.work_log.groups[].stages[].model_info.fr` | `fr` | no |
| `turns.turn-practical.work_log.groups[].stages[].status_variant` | `status_variant` | no |
| `turns.turn-practical.answer.seal_label.en` | `en` | no |
| `turns.turn-practical.answer.seal_label.fr` | `fr` | no |
| `turns.turn-practical.answer.regenerated` | `regenerated` | no |
| `turns.turn-practical.answer.result_tile.value.en` | `en` | no |
| `turns.turn-practical.answer.result_tile.value.fr` | `fr` | no |
| `turns.turn-practical.answer.result_tile.unit.en` | `en` | no |
| `turns.turn-practical.answer.result_tile.unit.fr` | `fr` | no |
| `turns.turn-practical.answer.result_tile.caption.en` | `en` | no |
| `turns.turn-practical.answer.result_tile.caption.fr` | `fr` | no |
| `turns.turn-practical.answer.result_tile.art_id` | `art_id` | no |
| `turns.turn-practical.answer.derivation.facts[].label.en` | `en` | no |
| `turns.turn-practical.answer.derivation.facts[].label.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.facts[].value` | `value` | yes (Conclusion, Condition, Fact) |
| `turns.turn-practical.answer.derivation.facts[].source.en` | `en` | no |
| `turns.turn-practical.answer.derivation.facts[].source.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.facts[].value.en` | `en` | no |
| `turns.turn-practical.answer.derivation.facts[].value.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.rules[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.answer.derivation.rules[].branch_label.en` | `en` | no |
| `turns.turn-practical.answer.derivation.rules[].branch_label.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.rules[].conditions` | `conditions` | yes (RuleCard) |
| `turns.turn-practical.answer.derivation.rules[].conclusion` | `conclusion` | yes (RuleCard) |
| `turns.turn-practical.answer.derivation.rules[].art_label` | `art_label` | no |
| `turns.turn-practical.answer.derivation.rules[].version_badge.en` | `en` | no |
| `turns.turn-practical.answer.derivation.rules[].version_badge.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.rules[].validated_by` | `validated_by` | no |
| `turns.turn-practical.answer.derivation.rules[].winner` | `winner` | no |
| `turns.turn-practical.answer.derivation.unfired_rules[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.answer.derivation.unfired_rules[].reason.en` | `en` | no |
| `turns.turn-practical.answer.derivation.unfired_rules[].reason.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].step.en` | `en` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].step.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].op` | `op` | yes (Condition, DiffSegment) |
| `turns.turn-practical.answer.derivation.calculator_tape[].val` | `val` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].val.en` | `en` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].val.fr` | `fr` | no |
| `turns.turn-practical.answer.derivation.calculator_tape[].bold` | `bold` | no |
| `turns.turn-practical.answer.short_answer[].text.en` | `en` | no |
| `turns.turn-practical.answer.short_answer[].text.fr` | `fr` | no |
| `turns.turn-practical.answer.short_answer[].claims[].marker` | `marker` | no |
| `turns.turn-practical.answer.short_answer[].claims[].art_id` | `art_id` | no |
| `turns.turn-practical.answer.short_answer[].claims[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-practical.answer.short_answer[].claims[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-practical.answer.short_answer[].claims[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-practical.answer.explanation.callouts[].type` | `type` | no |
| `turns.turn-practical.answer.explanation.callouts[].label.en` | `en` | no |
| `turns.turn-practical.answer.explanation.callouts[].label.fr` | `fr` | no |
| `turns.turn-practical.answer.explanation.callouts[].body.en` | `en` | no |
| `turns.turn-practical.answer.explanation.callouts[].body.fr` | `fr` | no |
| `turns.turn-practical.answer.explanation.callouts[].action_label.en` | `en` | no |
| `turns.turn-practical.answer.explanation.callouts[].action_label.fr` | `fr` | no |
| `turns.turn-practical.answer.explanation.callouts[].action_tab` | `action_tab` | no |
| `turns.turn-practical.answer.explanation.sections[].heading.en` | `en` | no |
| `turns.turn-practical.answer.explanation.sections[].heading.fr` | `fr` | no |
| `turns.turn-practical.answer.explanation.sections[].paragraphs[].en` | `en` | no |
| `turns.turn-practical.answer.explanation.sections[].paragraphs[].fr` | `fr` | no |
| `turns.turn-practical.answer.citations[].marker` | `marker` | no |
| `turns.turn-practical.answer.citations[].art_id` | `art_id` | no |
| `turns.turn-practical.answer.citations[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-practical.answer.citations[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-practical.answer.citations[].text_name.en` | `en` | no |
| `turns.turn-practical.answer.citations[].text_name.fr` | `fr` | no |
| `turns.turn-practical.answer.citations[].article_num` | `article_num` | no |
| `turns.turn-practical.answer.citations[].version_badge.en` | `en` | no |
| `turns.turn-practical.answer.citations[].version_badge.fr` | `fr` | no |
| `turns.turn-practical.answer.citations[].supporting_sentence` | `supporting_sentence` | no |
| `turns.turn-practical.answer.citations[].validated` | `validated` | yes (RuleCard) |
| `turns.turn-practical.answer.citations[].validated_by` | `validated_by` | no |
| `turns.turn-practical.answer.citations[].jo_ref` | `jo_ref` | no |
| `turns.turn-practical.answer.citations[].is_circulaire` | `is_circulaire` | no |
| `turns.turn-practical.answer.confidence.level` | `level` | yes (ConfidenceDecision, EvalQuestion) |
| `turns.turn-practical.answer.confidence.label.en` | `en` | no |
| `turns.turn-practical.answer.confidence.label.fr` | `fr` | no |
| `turns.turn-practical.answer.confidence.capped` | `capped` | no |
| `turns.turn-practical.answer.confidence.signals[].label.en` | `en` | no |
| `turns.turn-practical.answer.confidence.signals[].label.fr` | `fr` | no |
| `turns.turn-practical.answer.confidence.signals[].value.en` | `en` | no |
| `turns.turn-practical.answer.confidence.signals[].value.fr` | `fr` | no |
| `turns.turn-practical.answer.confidence.limits[].en` | `en` | no |
| `turns.turn-practical.answer.confidence.limits[].fr` | `fr` | no |
| `turns.turn-practical.answer.verifier_checks[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-practical.answer.verifier_checks[].name.en` | `en` | no |
| `turns.turn-practical.answer.verifier_checks[].name.fr` | `fr` | no |
| `turns.turn-practical.answer.verifier_checks[].passed` | `passed` | yes (CheckResult, VerificationReport) |
| `turns.turn-practical.answer.verifier_checks[].evidence.en` | `en` | no |
| `turns.turn-practical.answer.verifier_checks[].evidence.fr` | `fr` | no |
| `turns.turn-dated.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-dated.title.en` | `en` | no |
| `turns.turn-dated.title.fr` | `fr` | no |
| `turns.turn-dated.user_prompt.en` | `en` | no |
| `turns.turn-dated.user_prompt.fr` | `fr` | no |
| `turns.turn-dated.retained_date.en` | `en` | no |
| `turns.turn-dated.retained_date.fr` | `fr` | no |
| `turns.turn-dated.question_type.en` | `en` | no |
| `turns.turn-dated.question_type.fr` | `fr` | no |
| `turns.turn-dated.time_ago.en` | `en` | no |
| `turns.turn-dated.time_ago.fr` | `fr` | no |
| `turns.turn-dated.outcome` | `outcome` | no |
| `turns.turn-dated.work_log.total_duration.en` | `en` | no |
| `turns.turn-dated.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-dated.work_log.steps_count` | `steps_count` | no |
| `turns.turn-dated.work_log.summary_dots.en` | `en` | no |
| `turns.turn-dated.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-dated.work_log.regenerations` | `regenerations` | no |
| `turns.turn-dated.work_log.model_calls` | `model_calls` | no |
| `turns.turn-dated.work_log.code_steps` | `code_steps` | no |
| `turns.turn-dated.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-dated.work_log.groups[].title.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-dated.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-dated.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-dated.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-dated.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-dated.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-dated.work_log.groups[].stages[].micro_result` | `micro_result` | no |
| `turns.turn-dated.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-dated.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-dated.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-dated.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-dated.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-dated.answer.seal_label.en` | `en` | no |
| `turns.turn-dated.answer.seal_label.fr` | `fr` | no |
| `turns.turn-dated.answer.regenerated` | `regenerated` | no |
| `turns.turn-dated.answer.short_answer[].text.en` | `en` | no |
| `turns.turn-dated.answer.short_answer[].text.fr` | `fr` | no |
| `turns.turn-dated.answer.short_answer[].claims[].marker` | `marker` | no |
| `turns.turn-dated.answer.short_answer[].claims[].art_id` | `art_id` | no |
| `turns.turn-dated.answer.short_answer[].claims[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-dated.answer.short_answer[].claims[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-dated.answer.short_answer[].claims[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-dated.answer.explanation.callouts[].type` | `type` | no |
| `turns.turn-dated.answer.explanation.callouts[].label.en` | `en` | no |
| `turns.turn-dated.answer.explanation.callouts[].label.fr` | `fr` | no |
| `turns.turn-dated.answer.explanation.callouts[].body.en` | `en` | no |
| `turns.turn-dated.answer.explanation.callouts[].body.fr` | `fr` | no |
| `turns.turn-dated.answer.explanation.callouts[].action_label.en` | `en` | no |
| `turns.turn-dated.answer.explanation.callouts[].action_label.fr` | `fr` | no |
| `turns.turn-dated.answer.explanation.callouts[].action_tab` | `action_tab` | no |
| `turns.turn-dated.answer.explanation.callouts[].art_id` | `art_id` | no |
| `turns.turn-dated.answer.explanation.sections[].heading.en` | `en` | no |
| `turns.turn-dated.answer.explanation.sections[].heading.fr` | `fr` | no |
| `turns.turn-dated.answer.explanation.sections[].paragraphs[].en` | `en` | no |
| `turns.turn-dated.answer.explanation.sections[].paragraphs[].fr` | `fr` | no |
| `turns.turn-dated.answer.citations[].marker` | `marker` | no |
| `turns.turn-dated.answer.citations[].art_id` | `art_id` | no |
| `turns.turn-dated.answer.citations[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-dated.answer.citations[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-dated.answer.citations[].text_name.en` | `en` | no |
| `turns.turn-dated.answer.citations[].text_name.fr` | `fr` | no |
| `turns.turn-dated.answer.citations[].article_num` | `article_num` | no |
| `turns.turn-dated.answer.citations[].version_badge.en` | `en` | no |
| `turns.turn-dated.answer.citations[].version_badge.fr` | `fr` | no |
| `turns.turn-dated.answer.citations[].supporting_sentence` | `supporting_sentence` | no |
| `turns.turn-dated.answer.citations[].validated` | `validated` | yes (RuleCard) |
| `turns.turn-dated.answer.citations[].validated_by` | `validated_by` | no |
| `turns.turn-dated.answer.citations[].jo_ref` | `jo_ref` | no |
| `turns.turn-dated.answer.citations[].is_circulaire` | `is_circulaire` | no |
| `turns.turn-dated.answer.confidence.level` | `level` | yes (ConfidenceDecision, EvalQuestion) |
| `turns.turn-dated.answer.confidence.label.en` | `en` | no |
| `turns.turn-dated.answer.confidence.label.fr` | `fr` | no |
| `turns.turn-dated.answer.confidence.capped` | `capped` | no |
| `turns.turn-dated.answer.confidence.signals[].label.en` | `en` | no |
| `turns.turn-dated.answer.confidence.signals[].label.fr` | `fr` | no |
| `turns.turn-dated.answer.confidence.signals[].value.en` | `en` | no |
| `turns.turn-dated.answer.confidence.signals[].value.fr` | `fr` | no |
| `turns.turn-dated.answer.confidence.limits[].en` | `en` | no |
| `turns.turn-dated.answer.confidence.limits[].fr` | `fr` | no |
| `turns.turn-dated.answer.verifier_checks[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-dated.answer.verifier_checks[].name.en` | `en` | no |
| `turns.turn-dated.answer.verifier_checks[].name.fr` | `fr` | no |
| `turns.turn-dated.answer.verifier_checks[].passed` | `passed` | yes (CheckResult, VerificationReport) |
| `turns.turn-dated.answer.verifier_checks[].evidence.en` | `en` | no |
| `turns.turn-dated.answer.verifier_checks[].evidence.fr` | `fr` | no |
| `turns.turn-dated.answer.verifier_checks[].evidence` | `evidence` | yes (AmendmentOperation, Fact, ReviewItem) |
| `turns.turn-circulaire.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-circulaire.title.en` | `en` | no |
| `turns.turn-circulaire.title.fr` | `fr` | no |
| `turns.turn-circulaire.user_prompt.en` | `en` | no |
| `turns.turn-circulaire.user_prompt.fr` | `fr` | no |
| `turns.turn-circulaire.retained_date.en` | `en` | no |
| `turns.turn-circulaire.retained_date.fr` | `fr` | no |
| `turns.turn-circulaire.question_type.en` | `en` | no |
| `turns.turn-circulaire.question_type.fr` | `fr` | no |
| `turns.turn-circulaire.time_ago.en` | `en` | no |
| `turns.turn-circulaire.time_ago.fr` | `fr` | no |
| `turns.turn-circulaire.outcome` | `outcome` | no |
| `turns.turn-circulaire.work_log.total_duration.en` | `en` | no |
| `turns.turn-circulaire.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.steps_count` | `steps_count` | no |
| `turns.turn-circulaire.work_log.summary_dots.en` | `en` | no |
| `turns.turn-circulaire.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.regenerations` | `regenerations` | no |
| `turns.turn-circulaire.work_log.model_calls` | `model_calls` | no |
| `turns.turn-circulaire.work_log.code_steps` | `code_steps` | no |
| `turns.turn-circulaire.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-circulaire.work_log.groups[].title.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-circulaire.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-circulaire.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-circulaire.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-circulaire.answer.seal_label.en` | `en` | no |
| `turns.turn-circulaire.answer.seal_label.fr` | `fr` | no |
| `turns.turn-circulaire.answer.regenerated` | `regenerated` | no |
| `turns.turn-circulaire.answer.short_answer[].text.en` | `en` | no |
| `turns.turn-circulaire.answer.short_answer[].text.fr` | `fr` | no |
| `turns.turn-circulaire.answer.short_answer[].claims[].marker` | `marker` | no |
| `turns.turn-circulaire.answer.short_answer[].claims[].art_id` | `art_id` | no |
| `turns.turn-circulaire.answer.short_answer[].claims[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-circulaire.answer.short_answer[].claims[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-circulaire.answer.short_answer[].claims[].label` | `label` | yes (DerivationStep, GraphNode) |
| `turns.turn-circulaire.answer.explanation.callouts[].type` | `type` | no |
| `turns.turn-circulaire.answer.explanation.callouts[].label.en` | `en` | no |
| `turns.turn-circulaire.answer.explanation.callouts[].label.fr` | `fr` | no |
| `turns.turn-circulaire.answer.explanation.callouts[].body.en` | `en` | no |
| `turns.turn-circulaire.answer.explanation.callouts[].body.fr` | `fr` | no |
| `turns.turn-circulaire.answer.explanation.sections[].heading.en` | `en` | no |
| `turns.turn-circulaire.answer.explanation.sections[].heading.fr` | `fr` | no |
| `turns.turn-circulaire.answer.explanation.sections[].paragraphs[].en` | `en` | no |
| `turns.turn-circulaire.answer.explanation.sections[].paragraphs[].fr` | `fr` | no |
| `turns.turn-circulaire.answer.citations[].marker` | `marker` | no |
| `turns.turn-circulaire.answer.citations[].art_id` | `art_id` | no |
| `turns.turn-circulaire.answer.citations[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `turns.turn-circulaire.answer.citations[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-circulaire.answer.citations[].text_name.en` | `en` | no |
| `turns.turn-circulaire.answer.citations[].text_name.fr` | `fr` | no |
| `turns.turn-circulaire.answer.citations[].article_num` | `article_num` | no |
| `turns.turn-circulaire.answer.citations[].version_badge.en` | `en` | no |
| `turns.turn-circulaire.answer.citations[].version_badge.fr` | `fr` | no |
| `turns.turn-circulaire.answer.citations[].supporting_sentence` | `supporting_sentence` | no |
| `turns.turn-circulaire.answer.citations[].validated` | `validated` | yes (RuleCard) |
| `turns.turn-circulaire.answer.citations[].validated_by` | `validated_by` | no |
| `turns.turn-circulaire.answer.citations[].jo_ref` | `jo_ref` | no |
| `turns.turn-circulaire.answer.citations[].is_circulaire` | `is_circulaire` | no |
| `turns.turn-circulaire.answer.confidence.level` | `level` | yes (ConfidenceDecision, EvalQuestion) |
| `turns.turn-circulaire.answer.confidence.label.en` | `en` | no |
| `turns.turn-circulaire.answer.confidence.label.fr` | `fr` | no |
| `turns.turn-circulaire.answer.confidence.capped` | `capped` | no |
| `turns.turn-circulaire.answer.confidence.cap_reason.en` | `en` | no |
| `turns.turn-circulaire.answer.confidence.cap_reason.fr` | `fr` | no |
| `turns.turn-circulaire.answer.confidence.signals[].label.en` | `en` | no |
| `turns.turn-circulaire.answer.confidence.signals[].label.fr` | `fr` | no |
| `turns.turn-circulaire.answer.confidence.signals[].value.en` | `en` | no |
| `turns.turn-circulaire.answer.confidence.signals[].value.fr` | `fr` | no |
| `turns.turn-circulaire.answer.confidence.signals[].value` | `value` | yes (Conclusion, Condition, Fact) |
| `turns.turn-circulaire.answer.confidence.limits[].en` | `en` | no |
| `turns.turn-circulaire.answer.confidence.limits[].fr` | `fr` | no |
| `turns.turn-circulaire.answer.verifier_checks[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-circulaire.answer.verifier_checks[].name.en` | `en` | no |
| `turns.turn-circulaire.answer.verifier_checks[].name.fr` | `fr` | no |
| `turns.turn-circulaire.answer.verifier_checks[].passed` | `passed` | yes (CheckResult, VerificationReport) |
| `turns.turn-circulaire.answer.verifier_checks[].evidence.en` | `en` | no |
| `turns.turn-circulaire.answer.verifier_checks[].evidence.fr` | `fr` | no |
| `turns.turn-clarify.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-clarify.title.en` | `en` | no |
| `turns.turn-clarify.title.fr` | `fr` | no |
| `turns.turn-clarify.user_prompt.en` | `en` | no |
| `turns.turn-clarify.user_prompt.fr` | `fr` | no |
| `turns.turn-clarify.retained_date.en` | `en` | no |
| `turns.turn-clarify.retained_date.fr` | `fr` | no |
| `turns.turn-clarify.question_type.en` | `en` | no |
| `turns.turn-clarify.question_type.fr` | `fr` | no |
| `turns.turn-clarify.time_ago.en` | `en` | no |
| `turns.turn-clarify.time_ago.fr` | `fr` | no |
| `turns.turn-clarify.outcome` | `outcome` | no |
| `turns.turn-clarify.work_log.total_duration.en` | `en` | no |
| `turns.turn-clarify.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-clarify.work_log.steps_count` | `steps_count` | no |
| `turns.turn-clarify.work_log.summary_dots.en` | `en` | no |
| `turns.turn-clarify.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-clarify.work_log.regenerations` | `regenerations` | no |
| `turns.turn-clarify.work_log.model_calls` | `model_calls` | no |
| `turns.turn-clarify.work_log.code_steps` | `code_steps` | no |
| `turns.turn-clarify.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-clarify.work_log.groups[].title.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-clarify.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-clarify.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-clarify.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-clarify.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-clarify.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-clarify.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-clarify.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-clarify.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-clarify.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-clarify.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-clarify.clarification.missing_sentence.en` | `en` | no |
| `turns.turn-clarify.clarification.missing_sentence.fr` | `fr` | no |
| `turns.turn-clarify.clarification.fields[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-clarify.clarification.fields[].label.en` | `en` | no |
| `turns.turn-clarify.clarification.fields[].label.fr` | `fr` | no |
| `turns.turn-clarify.clarification.fields[].type` | `type` | no |
| `turns.turn-clarify.clarification.fields[].options` | `options` | no |
| `turns.turn-clarify.clarification.fields[].default` | `default` | no |
| `turns.turn-clarify.clarification.fields[].placeholder` | `placeholder` | no |
| `turns.turn-clarify.clarification.resolves_to_turn` | `resolves_to_turn` | no |
| `turns.turn-refusal.id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-refusal.title.en` | `en` | no |
| `turns.turn-refusal.title.fr` | `fr` | no |
| `turns.turn-refusal.user_prompt.en` | `en` | no |
| `turns.turn-refusal.user_prompt.fr` | `fr` | no |
| `turns.turn-refusal.retained_date.en` | `en` | no |
| `turns.turn-refusal.retained_date.fr` | `fr` | no |
| `turns.turn-refusal.question_type.en` | `en` | no |
| `turns.turn-refusal.question_type.fr` | `fr` | no |
| `turns.turn-refusal.time_ago.en` | `en` | no |
| `turns.turn-refusal.time_ago.fr` | `fr` | no |
| `turns.turn-refusal.outcome` | `outcome` | no |
| `turns.turn-refusal.work_log.total_duration.en` | `en` | no |
| `turns.turn-refusal.work_log.total_duration.fr` | `fr` | no |
| `turns.turn-refusal.work_log.steps_count` | `steps_count` | no |
| `turns.turn-refusal.work_log.summary_dots.en` | `en` | no |
| `turns.turn-refusal.work_log.summary_dots.fr` | `fr` | no |
| `turns.turn-refusal.work_log.regenerations` | `regenerations` | no |
| `turns.turn-refusal.work_log.model_calls` | `model_calls` | no |
| `turns.turn-refusal.work_log.code_steps` | `code_steps` | no |
| `turns.turn-refusal.work_log.groups[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-refusal.work_log.groups[].title.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].title.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].summary.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].summary.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].stages[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `turns.turn-refusal.work_log.groups[].stages[].code_tag` | `code_tag` | no |
| `turns.turn-refusal.work_log.groups[].stages[].actor` | `actor` | no |
| `turns.turn-refusal.work_log.groups[].stages[].text.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].stages[].text.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].stages[].micro_result.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].stages[].micro_result.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].stages[].duration.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].stages[].duration.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].stages[].duration_ms` | `duration_ms` | yes (StageTrace) |
| `turns.turn-refusal.work_log.groups[].stages[].detail_summary.en` | `en` | no |
| `turns.turn-refusal.work_log.groups[].stages[].detail_summary.fr` | `fr` | no |
| `turns.turn-refusal.work_log.groups[].stages[].status_variant` | `status_variant` | no |
| `turns.turn-refusal.refusal.reason_chip.en` | `en` | no |
| `turns.turn-refusal.refusal.reason_chip.fr` | `fr` | no |
| `turns.turn-refusal.refusal.reason_options[].en` | `en` | no |
| `turns.turn-refusal.refusal.reason_options[].fr` | `fr` | no |
| `turns.turn-refusal.refusal.closest_articles[].art_id` | `art_id` | no |
| `turns.turn-refusal.refusal.closest_articles[].rank` | `rank` | yes (RetrievedArticle) |
| `turns.turn-refusal.refusal.closest_articles[].text_name.en` | `en` | no |
| `turns.turn-refusal.refusal.closest_articles[].text_name.fr` | `fr` | no |
| `turns.turn-refusal.refusal.closest_articles[].article_num` | `article_num` | no |
| `turns.turn-refusal.refusal.closest_articles[].version_badge.en` | `en` | no |
| `turns.turn-refusal.refusal.closest_articles[].version_badge.fr` | `fr` | no |
| `turns.turn-refusal.refusal.closest_articles[].score` | `score` | yes (QuestionOutcome, RetrievedArticle) |
| `turns.turn-refusal.refusal.closest_articles[].threshold` | `threshold` | no |
| `turns.turn-refusal.refusal.closest_articles[].supporting_sentence` | `supporting_sentence` | no |

## fake_ui_corpus.json

| Path | Leaf key | Same name in a model? |
| --- | --- | --- |
| `_notice` | `_notice` | no |
| `corpus_stats.texts_count` | `texts_count` | no |
| `corpus_stats.articles_count` | `articles_count` | no |
| `corpus_stats.versions_count` | `versions_count` | no |
| `corpus_stats.last_updated` | `last_updated` | no |
| `corpus_stats.model_calls_session` | `model_calls_session` | no |
| `corpus_stats.cache_hit` | `cache_hit` | no |
| `texts[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `texts[].rank` | `rank` | yes (RetrievedArticle) |
| `texts[].rank_label.en` | `en` | no |
| `texts[].rank_label.fr` | `fr` | no |
| `texts[].kind.en` | `en` | no |
| `texts[].kind.fr` | `fr` | no |
| `texts[].number` | `number` | yes (ArticleDraft, ArticleVersionView, LegalTextView) |
| `texts[].title.en` | `en` | no |
| `texts[].title.fr` | `fr` | no |
| `texts[].short_title.en` | `en` | no |
| `texts[].short_title.fr` | `fr` | no |
| `texts[].pub_date` | `pub_date` | no |
| `texts[].jo_number` | `jo_number` | no |
| `texts[].jo_page` | `jo_page` | no |
| `texts[].status` | `status` | yes (Answer, GraphEdge, QuestionOutcome, ReviewItem, StageTrace, TextRelationView, VersionLookup) |
| `texts[].articles_count` | `articles_count` | no |
| `texts[].versions_count` | `versions_count` | no |
| `texts[].validated_pct` | `validated_pct` | no |
| `texts[].concepts` | `concepts` | yes (Analysis) |
| `articles[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `articles[].text_id` | `text_id` | no |
| `articles[].text_short.en` | `en` | no |
| `articles[].text_short.fr` | `fr` | no |
| `articles[].rank` | `rank` | yes (RetrievedArticle) |
| `articles[].number` | `number` | yes (ArticleDraft, ArticleVersionView, LegalTextView) |
| `articles[].breadcrumb.en` | `en` | no |
| `articles[].breadcrumb.fr` | `fr` | no |
| `articles[].title.en` | `en` | no |
| `articles[].title.fr` | `fr` | no |
| `articles[].concepts` | `concepts` | yes (Analysis) |
| `articles[].versions[].version_id` | `version_id` | yes (ArticleVersionView, CitedArticle, RetrievedArticle, VerifiedClaim) |
| `articles[].versions[].version_label` | `version_label` | no |
| `articles[].versions[].valid_from` | `valid_from` | yes (ArticleVersionView, CitedArticle) |
| `articles[].versions[].valid_from_display.en` | `en` | no |
| `articles[].versions[].valid_from_display.fr` | `fr` | no |
| `articles[].versions[].valid_to` | `valid_to` | yes (ArticleVersionView, CitedArticle) |
| `articles[].versions[].valid_to_display.en` | `en` | no |
| `articles[].versions[].valid_to_display.fr` | `fr` | no |
| `articles[].versions[].status` | `status` | yes (Answer, GraphEdge, QuestionOutcome, ReviewItem, StageTrace, TextRelationView, VersionLookup) |
| `articles[].versions[].introduced_by.en` | `en` | no |
| `articles[].versions[].introduced_by.fr` | `fr` | no |
| `articles[].versions[].amending_text_id` | `amending_text_id` | no |
| `articles[].versions[].effective_date_flagged` | `effective_date_flagged` | no |
| `articles[].versions[].extraction_method` | `extraction_method` | no |
| `articles[].versions[].validated` | `validated` | yes (RuleCard) |
| `articles[].versions[].validated_by` | `validated_by` | no |
| `articles[].versions[].validated_at` | `validated_at` | no |
| `articles[].versions[].jo_number` | `jo_number` | no |
| `articles[].versions[].jo_page` | `jo_page` | no |
| `articles[].versions[].supporting_sentence` | `supporting_sentence` | no |
| `articles[].versions[].paragraphs` | `paragraphs` | yes (ArticleDraft, ArticleVersionView) |
| `articles[].relations[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `articles[].relations[].type` | `type` | no |
| `articles[].relations[].source_text.en` | `en` | no |
| `articles[].relations[].source_text.fr` | `fr` | no |
| `articles[].relations[].target_text.en` | `en` | no |
| `articles[].relations[].target_text.fr` | `fr` | no |
| `articles[].relations[].effective_date` | `effective_date` | yes (AmendmentOperation, GraphEdge, ProposedRelation, TextRelationView) |
| `articles[].relations[].validated` | `validated` | yes (RuleCard) |
| `articles[].relations[].snippet` | `snippet` | yes (RetrievedArticle) |
| `articles[].relations` | `relations` | yes (ArticleDetailResponse) |
| `articles[].versions[].abrogated_by.en` | `en` | no |
| `articles[].versions[].abrogated_by.fr` | `fr` | no |
| `articles[].versions[].abrogated_date` | `abrogated_date` | no |
| `graph.nodes[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `graph.nodes[].label.en` | `en` | no |
| `graph.nodes[].label.fr` | `fr` | no |
| `graph.nodes[].rank` | `rank` | yes (RetrievedArticle) |
| `graph.nodes[].date` | `date` | no |
| `graph.nodes[].x` | `x` | no |
| `graph.nodes[].articles` | `articles` | no |
| `graph.nodes[].status` | `status` | yes (Answer, GraphEdge, QuestionOutcome, ReviewItem, StageTrace, TextRelationView, VersionLookup) |
| `graph.nodes[].neighbor_of_90_11` | `neighbor_of_90_11` | no |
| `graph.edges[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `graph.edges[].source` | `source` | yes (GraphEdge) |
| `graph.edges[].target` | `target` | yes (GraphEdge) |
| `graph.edges[].type` | `type` | no |
| `graph.edges[].validated` | `validated` | yes (RuleCard) |
| `graph.edges[].date` | `date` | no |
| `graph.edges[].snippet` | `snippet` | yes (RetrievedArticle) |
| `graph.edges[].unresolved` | `unresolved` | no |

## fake_ui_atelier.json

| Path | Leaf key | Same name in a model? |
| --- | --- | --- |
| `_notice` | `_notice` | no |
| `collecte.model_calls_used` | `model_calls_used` | no |
| `collecte.sources_registry[].source.en` | `en` | no |
| `collecte.sources_registry[].source.fr` | `fr` | no |
| `collecte.sources_registry[].licence.en` | `en` | no |
| `collecte.sources_registry[].licence.fr` | `fr` | no |
| `collecte.sources_registry[].robots_verdict` | `robots_verdict` | no |
| `collecte.sources_registry[].robots_label.en` | `en` | no |
| `collecte.sources_registry[].robots_label.fr` | `fr` | no |
| `collecte.sources_registry[].last_status.en` | `en` | no |
| `collecte.sources_registry[].last_status.fr` | `fr` | no |
| `collecte.relevance_band.haute` | `haute` | no |
| `collecte.relevance_band.limite` | `limite` | no |
| `collecte.relevance_band.basse` | `basse` | no |
| `collecte.relevance_band.borderline_model_decided` | `borderline_model_decided` | no |
| `collecte.runs[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `collecte.runs[].start_time.en` | `en` | no |
| `collecte.runs[].start_time.fr` | `fr` | no |
| `collecte.runs[].duration` | `duration` | no |
| `collecte.runs[].summary.en` | `en` | no |
| `collecte.runs[].summary.fr` | `fr` | no |
| `collecte.runs[].groups[].stage.en` | `en` | no |
| `collecte.runs[].groups[].stage.fr` | `fr` | no |
| `collecte.runs[].groups[].code_tag` | `code_tag` | no |
| `collecte.runs[].groups[].actor` | `actor` | no |
| `collecte.runs[].groups[].summary.en` | `en` | no |
| `collecte.runs[].groups[].summary.fr` | `fr` | no |
| `collecte.runs[].items[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `collecte.runs[].items[].title.en` | `en` | no |
| `collecte.runs[].items[].title.fr` | `fr` | no |
| `collecte.runs[].items[].steps_done` | `steps_done` | no |
| `collecte.runs[].items[].steps_total` | `steps_total` | no |
| `collecte.runs[].items[].status` | `status` | yes (Answer, GraphEdge, QuestionOutcome, ReviewItem, StageTrace, TextRelationView, VersionLookup) |
| `collecte.runs[].items[].label.en` | `en` | no |
| `collecte.runs[].items[].label.fr` | `fr` | no |
| `collecte.runs[].logs[].time` | `time` | no |
| `collecte.runs[].logs[].level` | `level` | yes (ConfidenceDecision, EvalQuestion) |
| `collecte.runs[].logs[].msg.en` | `en` | no |
| `collecte.runs[].logs[].msg.fr` | `fr` | no |
| `revue.categories[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `revue.categories[].label.en` | `en` | no |
| `revue.categories[].label.fr` | `fr` | no |
| `revue.categories[].validated_pct` | `validated_pct` | no |
| `revue.categories[].pending_count` | `pending_count` | no |
| `revue.items[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `revue.items[].category` | `category` | no |
| `revue.items[].type_label.en` | `en` | no |
| `revue.items[].type_label.fr` | `fr` | no |
| `revue.items[].summary.en` | `en` | no |
| `revue.items[].summary.fr` | `fr` | no |
| `revue.items[].confidence.en` | `en` | no |
| `revue.items[].confidence.fr` | `fr` | no |
| `revue.items[].age.en` | `en` | no |
| `revue.items[].age.fr` | `fr` | no |
| `revue.items[].source_meta` | `source_meta` | no |
| `revue.items[].source_excerpt` | `source_excerpt` | no |
| `revue.items[].highlighted_phrase` | `highlighted_phrase` | no |
| `revue.items[].relation_data.source_text` | `source_text` | no |
| `revue.items[].relation_data.relation_type` | `relation_type` | yes (GraphEdge, ProposedRelation, TextRelationView) |
| `revue.items[].relation_data.target_article` | `target_article` | no |
| `revue.items[].relation_data.effective_date` | `effective_date` | yes (AmendmentOperation, GraphEdge, ProposedRelation, TextRelationView) |
| `revue.items[].relation_data.effective_date_note.en` | `en` | no |
| `revue.items[].relation_data.effective_date_note.fr` | `fr` | no |
| `revue.items[].concurrent_warning.en` | `en` | no |
| `revue.items[].concurrent_warning.fr` | `fr` | no |
| `revue.items[].rule_data.rule_id` | `rule_id` | yes (DerivationStep) |
| `revue.items[].rule_data.conditions` | `conditions` | yes (RuleCard) |
| `revue.items[].rule_data.conclusion` | `conclusion` | yes (RuleCard) |
| `revue.items[].rule_data.article_chip` | `article_chip` | no |
| `revue.items[].rule_data.raw_json` | `raw_json` | no |
| `revue.items[].confidence` | `confidence` | yes (AmendmentOperation, Answer, ProposedRelation) |
| `revue.items[].boundary_data.markers[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `revue.items[].boundary_data.markers[].position.en` | `en` | no |
| `revue.items[].boundary_data.markers[].position.fr` | `fr` | no |
| `revue.items[].boundary_data.markers[].status.en` | `en` | no |
| `revue.items[].boundary_data.markers[].status.fr` | `fr` | no |
| `revue.items[].concept_data.tags` | `tags` | no |
| `evaluation.runs[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `evaluation.runs[].label.en` | `en` | no |
| `evaluation.runs[].label.fr` | `fr` | no |
| `evaluation.runs[].config.en` | `en` | no |
| `evaluation.runs[].config.fr` | `fr` | no |
| `evaluation.runs[].date.en` | `en` | no |
| `evaluation.runs[].date.fr` | `fr` | no |
| `evaluation.metrics[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `evaluation.metrics[].label.en` | `en` | no |
| `evaluation.metrics[].label.fr` | `fr` | no |
| `evaluation.metrics[].value.en` | `en` | no |
| `evaluation.metrics[].value.fr` | `fr` | no |
| `evaluation.metrics[].delta.en` | `en` | no |
| `evaluation.metrics[].delta.fr` | `fr` | no |
| `evaluation.metrics[].direction` | `direction` | no |
| `evaluation.metrics[].sparkline` | `sparkline` | no |
| `evaluation.metrics[].value` | `value` | yes (Conclusion, Condition, Fact) |
| `evaluation.metrics[].delta` | `delta` | no |
| `evaluation.retriever_comparison[].config.en` | `en` | no |
| `evaluation.retriever_comparison[].config.fr` | `fr` | no |
| `evaluation.retriever_comparison[].r1` | `r1` | no |
| `evaluation.retriever_comparison[].r3` | `r3` | no |
| `evaluation.retriever_comparison[].r5` | `r5` | no |
| `evaluation.retriever_comparison[].mrr` | `mrr` | yes (MetricSummary) |
| `evaluation.retriever_comparison[].best` | `best` | no |
| `evaluation.retriever_comparison[].best.r1` | `r1` | no |
| `evaluation.retriever_comparison[].best.r3` | `r3` | no |
| `evaluation.retriever_comparison[].best.r5` | `r5` | no |
| `evaluation.retriever_comparison[].best.mrr` | `mrr` | yes (MetricSummary) |
| `evaluation.questions[].id` | `id` | yes (GraphNode, RuleCard, TextRelationView) |
| `evaluation.questions[].question.en` | `en` | no |
| `evaluation.questions[].question.fr` | `fr` | no |
| `evaluation.questions[].type.en` | `en` | no |
| `evaluation.questions[].type.fr` | `fr` | no |
| `evaluation.questions[].expected` | `expected` | no |
| `evaluation.questions[].rank_obtained` | `rank_obtained` | no |
| `evaluation.questions[].verdict` | `verdict` | no |
| `evaluation.questions[].verdict_label.en` | `en` | no |
| `evaluation.questions[].verdict_label.fr` | `fr` | no |
| `evaluation.questions[].turn_id` | `turn_id` | no |
| `evaluation.questions[].changed_from_prev` | `changed_from_prev` | no |
| `evaluation.threshold_distribution.threshold` | `threshold` | no |
| `evaluation.threshold_distribution.refusal_scores` | `refusal_scores` | no |
| `evaluation.threshold_distribution.answerable_scores` | `answerable_scores` | no |

## Top-level keys

- `fake_ui_turns.json`: `['_notice', 'demo_questions', 'recents', 'turns']` (leaf paths: 572, `'no'` rows: 482)
- `fake_ui_corpus.json`: `['_notice', 'corpus_stats', 'texts', 'articles', 'graph']` (leaf paths: 88, `'no'` rows: 60)
- `fake_ui_atelier.json`: `['_notice', 'collecte', 'revue', 'evaluation']` (leaf paths: 121, `'no'` rows: 102)
