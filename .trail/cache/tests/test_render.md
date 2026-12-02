# tests/test_render.py

- TruncateSubjectTests · class · L39-L47 — class TruncateSubjectTests(unittest.TestCase)
- test_short_unchanged · method · L40-L41 — def test_short_unchanged(self) -> None
- test_long_truncated_with_ellipsis · method · L43-L47 — def test_long_truncated_with_ellipsis(self) -> None
- SortSectionsTests · class · L50-L53 — class SortSectionsTests(unittest.TestCase)
- test_orders_by_commits_then_tags_then_name · method · L51-L53 — def test_orders_by_commits_then_tags_then_name(self) -> None
- BuildDigestTests · class · L56-L143 — class BuildDigestTests(unittest.TestCase)
- test_summary_at_top_with_counts_and_window · method · L57-L67 — def test_summary_at_top_with_counts_and_window(self) -> None
- test_summary_table_sorted_by_commit_count_desc · method · L69-L87 — def test_summary_table_sorted_by_commit_count_desc(self) -> None
- test_commits_before_tags_and_truncated_subject · method · L89-L95 — def test_commits_before_tags_and_truncated_subject(self) -> None
- test_build_summary_text_totals · method · L97-L105 — def test_build_summary_text_totals(self) -> None
- test_format_noise_ratio · method · L107-L110 — def test_format_noise_ratio(self) -> None
- test_summary_with_per_repo_noise_includes_noise_only_repo · method · L112-L122 — def test_summary_with_per_repo_noise_includes_noise_only_repo(self) -> None
- test_build_digest_shows_org_noise_when_filter_stats_present · method · L124-L143 — def test_build_digest_shows_org_noise_when_filter_stats_present(self) -> None
- BuildDigestCsvTests · class · L146-L152 — class BuildDigestCsvTests(unittest.TestCase)
- test_csv_rows_for_commits_and_tags · method · L147-L152 — def test_csv_rows_for_commits_and_tags(self) -> None
- BuildDigestHtmlTests · class · L155-L187 — class BuildDigestHtmlTests(unittest.TestCase)
- test_html_summary_table_and_sections · method · L156-L175 — def test_html_summary_table_and_sections(self) -> None
- test_html_escapes_special_chars · method · L177-L187 — def test_html_escapes_special_chars(self) -> None
