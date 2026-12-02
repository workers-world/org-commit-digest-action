# tests/test_commits.py

- _commit · function · L10-L19 — def _commit(sha: str, message: str, date: str, parents: int = 1) -> dict
- GhJsonArgsTests · class · L26-L40 — class GhJsonArgsTests(unittest.TestCase)
- test_query_params_force_get · method · L27-L36 — def test_query_params_force_get(self) -> None: # Regression: `gh api` defaults to POST when -f fields are present, # which made /commits return 404 and every repo report 0 commits.
- test_no_params_still_get · method · L38-L40 — def test_no_params_still_get(self) -> None
- ParseCommitRowsTests · class · L43-L75 — class ParseCommitRowsTests(unittest.TestCase)
- test_basic_row_and_first_line · method · L44-L51 — def test_basic_row_and_first_line(self) -> None
- test_date_label_uses_timezone · method · L53-L56 — def test_date_label_uses_timezone(self) -> None: # 2026-10-04T20:00Z is 2026-10-05 04:00 in Shanghai.
- test_skips_merges_by_default · method · L58-L66 — def test_skips_merges_by_default(self) -> None
- test_skips_after_until_and_empty_message · method · L68-L75 — def test_skips_after_until_and_empty_message(self) -> None
- ResolveBranchTests · class · L78-L91 — class ResolveBranchTests(unittest.TestCase)
- test_uses_name_returned_for_renamed_branch · method · L79-L82 — def test_uses_name_returned_for_renamed_branch(self) -> None: # GitHub answers /branches/master with the renamed branch (dev_00_01_00).
- test_falls_back_to_default_branch · method · L84-L91 — def test_falls_back_to_default_branch(self) -> None
- fake · function · L85-L88 — def fake(args)
- ListCommitsErrorTests · class · L94-L103 — class ListCommitsErrorTests(unittest.TestCase)
- test_empty_repo_is_empty_list · method · L95-L98 — def test_empty_repo_is_empty_list(self) -> None
- test_other_errors_raise · method · L100-L103 — def test_other_errors_raise(self) -> None
- BuildDigestTests · class · L106-L123 — class BuildDigestTests(unittest.TestCase)
- test_commits_section_before_tags · method · L107-L123 — def test_commits_section_before_tags(self) -> None
