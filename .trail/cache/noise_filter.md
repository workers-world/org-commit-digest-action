# noise_filter.py

- lock_only · function · L20-L21 — def lock_only(files: list[str]) -> bool
- noise_only · function · L24-L25 — def noise_only(files: list[str]) -> bool
- wrangler_only · function · L28-L31 — def wrangler_only(files: list[str]) -> bool
- package_json_only · function · L34-L35 — def package_json_only(files: list[str]) -> bool
- WindowItem · class · L39-L44 — class WindowItem
- release_promote_duplicate · function · L124-L146 — def release_promote_duplicate( item: WindowItem, files: list[str], *, same_repo_commits: list[WindowItem], fetch_files: FilesFn, owner: str, repo_name: str, ) -> bool
- classify_item · function · L149-L187 — def classify_item( item: WindowItem, *, owner: str, repo_name: str, fetch_files: FilesFn, same_repo_commits: list[WindowItem], ) -> str | None
- filter_digest_rows · function · L194-L269 — def filter_digest_rows( org: str, sections: list[tuple[str, list[dict[str, str]], list[dict[str, str]]]], *, fetch_files: FilesFn, repo_owner_name: Callable[[str, str], tuple[str, str]], ) -> tuple[ list[tuple[str, list[dict[str, str]], list[dict[str, str]]]], Counter[str], dict[str, RepoActivityCounts], ]
