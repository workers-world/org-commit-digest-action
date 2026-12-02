# tests/test_fanout_summary.py

- _commit · function · L13-L14 — def _commit(msg: str, sha: str = "abc1234") -> dict[str, str]
- NormalizeSubjectKeyTests · class · L17-L39 — class NormalizeSubjectKeyTests(unittest.TestCase)
- test_strips_conventional_prefix_and_issue_key · method · L18-L21 — def test_strips_conventional_prefix_and_issue_key(self) -> None
- test_strips_trailing_pr_ref · method · L23-L27 — def test_strips_trailing_pr_ref(self) -> None
- test_strips_fullwidth_repo_qualifier_not_ascii_theme · method · L29-L33 — def test_strips_fullwidth_repo_qualifier_not_ascii_theme(self) -> None
- test_does_not_merge_unrelated · method · L35-L39 — def test_does_not_merge_unrelated(self) -> None
- GroupFanoutThemesTests · class · L42-L56 — class GroupFanoutThemesTests(unittest.TestCase)
- test_merges_same_subject_across_repos · method · L43-L52 — def test_merges_same_subject_across_repos(self) -> None
- test_single_repo_not_folded · method · L54-L56 — def test_single_repo_not_folded(self) -> None
- SplitSummaryRowsTests · class · L59-L65 — class SplitSummaryRowsTests(unittest.TestCase)
- test_top_n_and_overflow_counts · method · L60-L65 — def test_top_n_and_overflow_counts(self) -> None
- LayeredSummaryTests · class · L68-L107 — class LayeredSummaryTests(unittest.TestCase)
- test_md_includes_themes_and_full_detail_table · method · L69-L85 — def test_md_includes_themes_and_full_detail_table(self) -> None
- test_html_summary_only_no_per_repo_dump · method · L87-L97 — def test_html_summary_only_no_per_repo_dump(self) -> None
- test_digest_md_keeps_repo_sections_after_full_detail · method · L99-L107 — def test_digest_md_keeps_repo_sections_after_full_detail(self) -> None
