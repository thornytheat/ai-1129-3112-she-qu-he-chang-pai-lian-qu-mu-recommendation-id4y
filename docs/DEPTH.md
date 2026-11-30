# 业务模块与边界测试

领域 `AI/ML` · 子方向 `搜索与推荐`。

## 功能模块

| 编号 | 业务子包 | 职责 | 核心文件 | 测试 |
|---|---|---|---|---|
| M1 | rehearsal_brief | 排练曲目单约束与归一化 | `src/choirfolio/rehearsal_brief/parsing.py` | `tests/test_rehearsal_brief.py` |
| M2 | score_library | 按查询时间重建版本与隔离脏行 | `src/choirfolio/score_library/mapping.py` | `tests/test_score_library.py` |
| M3 | repertoire_neighbors | 关键词和业务结构多路检索 | `src/choirfolio/repertoire_neighbors/matching.py` | `tests/test_repertoire_neighbors.py` |
| M4 | voice_coverage | 业务硬约束与裁决理由 | `src/choirfolio/voice_coverage/rules.py` | `tests/test_voice_coverage.py` |
| M5 | rehearsal_load | 业务价值重排和结果摘要 | `src/choirfolio/rehearsal_load/scoring.py` | `tests/test_rehearsal_load.py` |
| M6 | conductor_notes | 批内守恒、基线对比与结果复核 | `src/choirfolio/conductor_notes/metrics.py` | `tests/test_conductor_notes.py` |
| M7 | legacy_titles | 旧谱名时点登记、摘录裁决与确认锁定 | `src/choirfolio/legacy_titles/{registry,resolution,service}.py` | `tests/test_legacy_titles.py` |

## 风险与验证

| 编号 | 业务风险 | 处理位置 | 测试 |
|---|---|---|---|
| TRAP-45 | 全角、组合字符使查询证据偏移 | `src/choirfolio/rehearsal_brief/parsing.py` | `tests/test_rehearsal_brief.py::test_original_offsets` |
| TRAP-42 | 未来版本污染索引 | `src/choirfolio/repertoire_neighbors/matching.py` | `tests/test_repertoire_neighbors.py::test_session_uses_historical_index` |
| TRAP-25 | 同一版本冲突时任取一条 | `src/choirfolio/score_library/mapping.py` | `tests/test_score_library.py::test_conflicting_revisions_are_isolated` |
| TRAP-23 | 生效窗口端点双算 | `src/choirfolio/score_library/mapping.py` | `tests/test_score_library.py::test_exact_effective_end_belongs_to_next_window` |
| TRAP-50 | 把关键词与业务原始得分直接相加 | `src/choirfolio/repertoire_neighbors/matching.py` | `tests/test_repertoire_neighbors.py::test_rank_fusion_is_scale_invariant` |
| TRAP-43 | 无正例单据评估除零 | `src/choirfolio/conductor_notes/metrics.py` | `tests/test_conductor_notes.py::test_empty_truth_kept_as_separate_slice` |
| TRAP-53 | 回放顺序改变单据得分 | `src/choirfolio/conductor_notes/metrics.py` | `tests/test_conductor_notes.py::test_batch_does_not_change_short_request` |
| TRAP-54 | 未来发布的旧名登记提前参与认名 | `src/choirfolio/legacy_titles/registry.py` | `tests/test_legacy_titles.py::test_late_registration_hidden_until_published` |
| TRAP-55 | 撞名时凭可唱性自动认领 | `src/choirfolio/legacy_titles/resolution.py` | `tests/test_legacy_titles.py::test_collision_never_auto_picks_by_singability` |
| TRAP-56 | 同单多个旧名一个认不准连累其余 | `src/choirfolio/legacy_titles/resolution.py` | `tests/test_legacy_titles.py::test_interleaved_sheet_resolves_what_it_can` |
| TRAP-57 | 旧名生效窗口端点双算 | `src/choirfolio/legacy_titles/registry.py` | `tests/test_legacy_titles.py::test_effective_window_is_half_open` |
| TRAP-58 | 同单重试时确认结果被重新认名覆盖 | `src/choirfolio/legacy_titles/service.py` | `tests/test_legacy_titles.py::test_confirmation_pins_retry_on_same_sheet` |
