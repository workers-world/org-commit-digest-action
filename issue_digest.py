#!/usr/bin/env python3
"""Weekly org Issue progress digest: completed / created-open / carry-open."""

from __future__ import annotations

import csv
import json
import os
import urllib.parse
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from digest import (
    csv_path_for_digest,
    eprint,
    load_excludes,
    resolve_window,
    run_gh,
    write_meta,
)

SEARCH_LIMIT = 1000
META_FILE = ".issue-digest-meta.json"
BUCKET_COMPLETED = "completed"
BUCKET_CREATED_OPEN = "created_open"
BUCKET_CARRY_OPEN = "carry_open"
BUCKET_CANCELLED = "cancelled"
UNFINISHED_BUCKETS = frozenset({BUCKET_CREATED_OPEN, BUCKET_CARRY_OPEN})


@dataclass(frozen=True)
class IssueRef:
    repo: str  # owner/name
    number: int
    title: str
    html_url: str
    state: str
    created_at: str = ""
    closed_at: str = ""
    state_reason: str = ""

    @property
    def key(self) -> str:
        return issue_key(self.repo, self.number)


@dataclass
class IssueItem:
    repo: str
    number: int
    title: str
    html_url: str
    bucket: str
    created_at: str = ""
    closed_at: str = ""
    state_reason: str = ""
    carry_weeks: int = 0
    carried: bool = False

    @property
    def key(self) -> str:
        return issue_key(self.repo, self.number)


@dataclass
class IssueKpi:
    completed: int = 0
    completed_carried: int = 0
    created_open: int = 0
    carry_open: int = 0
    cancelled: int = 0
    truncated: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class IssueWeekSnapshot:
    scope: str
    window: str
    since: str
    until: str
    timezone: str
    kpi: IssueKpi
    items: list[IssueItem] = field(default_factory=list)
    prior_kpi: dict[str, object] | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "scope": self.scope,
            "window": self.window,
            "since": self.since,
            "until": self.until,
            "timezone": self.timezone,
            "kpi": self.kpi.to_dict(),
            "prior_kpi": self.prior_kpi,
            "items": [asdict(item) for item in self.items],
        }


def issue_key(repo: str, number: int) -> str:
    return f"{repo}#{int(number)}"


def build_closed_query(org: str, since_label: str, until_label: str) -> str:
    # closed:start..end is inclusive of calendar days on GitHub Search.
    return (
        f"org:{org} is:issue archived:false "
        f"closed:{since_label}..{until_label}"
    )


def build_created_open_query(org: str, since_label: str, until_label: str) -> str:
    return (
        f"org:{org} is:issue archived:false is:open "
        f"created:{since_label}..{until_label}"
    )


def bucket_for_closed_reason(state_reason: str | None) -> str:
    reason = (state_reason or "").strip().lower()
    if reason in {"not_planned", "notplanned"}:
        return BUCKET_CANCELLED
    return BUCKET_COMPLETED


def repo_from_repository_url(repository_url: str) -> str:
    # https://api.github.com/repos/owner/name
    prefix = "https://api.github.com/repos/"
    if repository_url.startswith(prefix):
        return repository_url[len(prefix) :].strip("/")
    return repository_url.strip("/")


def repo_short_name(full_repo: str, org: str) -> str:
    if "/" not in full_repo:
        return full_repo
    owner, name = full_repo.split("/", 1)
    if org and owner == org:
        return name
    return full_repo


def parse_search_item(raw: dict[str, object], *, org: str = "") -> IssueRef | None:
    if raw.get("pull_request") is not None:
        return None
    number = raw.get("number")
    if number is None:
        return None
    title = str(raw.get("title") or "")
    html_url = str(raw.get("html_url") or raw.get("url") or "")
    state = str(raw.get("state") or "").lower()
    created_at = str(raw.get("created_at") or "")
    closed_at = str(raw.get("closed_at") or "")
    state_reason = str(raw.get("state_reason") or "")

    repo = ""
    repository = raw.get("repository")
    if isinstance(repository, dict):
        full = repository.get("full_name") or repository.get("nameWithOwner")
        if full:
            repo = str(full)
        elif repository.get("name") and org:
            repo = f"{org}/{repository['name']}"
    if not repo:
        repo_url = str(raw.get("repository_url") or "")
        if repo_url:
            repo = repo_from_repository_url(repo_url)
    if not repo:
        return None

    return IssueRef(
        repo=repo,
        number=int(number),
        title=title,
        html_url=html_url,
        state=state,
        created_at=created_at,
        closed_at=closed_at,
        state_reason=state_reason,
    )


def filter_excluded_refs(
    refs: list[IssueRef],
    excludes: set[str],
    *,
    org: str,
) -> list[IssueRef]:
    if not excludes:
        return refs
    kept: list[IssueRef] = []
    for ref in refs:
        short = repo_short_name(ref.repo, org)
        if short in excludes or ref.repo in excludes:
            continue
        kept.append(ref)
    return kept


def search_issues_api(query: str, *, limit: int = SEARCH_LIMIT) -> tuple[list[dict[str, object]], bool]:
    """Return (raw items, truncated). Uses REST Search so state_reason is available."""
    items: list[dict[str, object]] = []
    page = 1
    per_page = 100
    truncated = False
    encoded = urllib.parse.quote(query, safe="")
    while len(items) < limit:
        path = f"search/issues?q={encoded}&per_page={per_page}&page={page}"
        raw = run_gh(["api", path])
        payload = json.loads(raw or "{}")
        batch = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(batch, list):
            raise RuntimeError(f"unexpected search response for q={query!r}")
        if not batch:
            break
        for entry in batch:
            if isinstance(entry, dict):
                items.append(entry)
                if len(items) >= limit:
                    break
        total = int(payload.get("total_count") or 0) if isinstance(payload, dict) else 0
        if total > limit or (len(batch) == per_page and len(items) >= limit and total > len(items)):
            truncated = True
        if len(batch) < per_page:
            break
        page += 1
        if page > 10:
            # Search API hard-caps ~1000 results.
            truncated = truncated or total > len(items)
            break
    if len(items) >= limit:
        truncated = True
    return items[:limit], truncated


def fetch_issue_state(repo: str, number: int) -> IssueRef:
    owner, name = repo.split("/", 1)
    raw = run_gh(
        [
            "api",
            f"repos/{owner}/{name}/issues/{number}",
            "--jq",
            "{number,title,state,state_reason,html_url,created_at,closed_at,repository_url}",
        ]
    )
    # --jq returns a JSON object as text
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise RuntimeError(f"unexpected issue payload for {repo}#{number}")
    data["repository_url"] = data.get("repository_url") or f"https://api.github.com/repos/{repo}"
    ref = parse_search_item(data, org=owner)
    if ref is None:
        raise RuntimeError(f"failed to parse issue {repo}#{number}")
    return ref


def load_previous_snapshot(history_dir: Path, since_label: str) -> dict[str, object] | None:
    """Prefer the week whose until == current since (adjacent Mon–Mon)."""
    weeks_root = history_dir / "weeks"
    if not weeks_root.is_dir():
        return None
    exact: dict[str, object] | None = None
    candidates: list[tuple[str, dict[str, object]]] = []
    for week_dir in weeks_root.iterdir():
        if not week_dir.is_dir():
            continue
        path = week_dir / "issues.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        until = str(data.get("until") or "")
        if until == since_label:
            exact = data
            break
        if until:
            candidates.append((until, data))
    if exact is not None:
        return exact
    return None


def unfinished_from_snapshot(snapshot: dict[str, object] | None) -> list[IssueItem]:
    if not snapshot:
        return []
    raw_items = snapshot.get("items")
    if not isinstance(raw_items, list):
        return []
    out: list[IssueItem] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        bucket = str(entry.get("bucket") or "")
        if bucket not in UNFINISHED_BUCKETS:
            continue
        try:
            number = int(entry.get("number"))
        except (TypeError, ValueError):
            continue
        repo = str(entry.get("repo") or "")
        if not repo:
            continue
        out.append(
            IssueItem(
                repo=repo,
                number=number,
                title=str(entry.get("title") or ""),
                html_url=str(entry.get("html_url") or ""),
                bucket=bucket,
                created_at=str(entry.get("created_at") or ""),
                closed_at=str(entry.get("closed_at") or ""),
                state_reason=str(entry.get("state_reason") or ""),
                carry_weeks=int(entry.get("carry_weeks") or 0),
                carried=bool(entry.get("carried") or False),
            )
        )
    return out


def classify_week(
    *,
    closed_refs: list[IssueRef],
    created_open_refs: list[IssueRef],
    previous_unfinished: list[IssueItem],
    resolve_current: Callable[[str, int], IssueRef],
) -> tuple[list[IssueItem], IssueKpi]:
    """Deterministic bucketing + carry resolution."""
    closed_by_key = {ref.key: ref for ref in closed_refs}
    created_open_by_key = {ref.key: ref for ref in created_open_refs}
    prev_by_key = {item.key: item for item in previous_unfinished}

    items: list[IssueItem] = []
    seen: set[str] = set()
    completed_carried = 0

    for key, ref in closed_by_key.items():
        bucket = bucket_for_closed_reason(ref.state_reason)
        carried = key in prev_by_key
        if carried and bucket == BUCKET_COMPLETED:
            completed_carried += 1
        items.append(
            IssueItem(
                repo=ref.repo,
                number=ref.number,
                title=ref.title,
                html_url=ref.html_url,
                bucket=bucket,
                created_at=ref.created_at,
                closed_at=ref.closed_at,
                state_reason=ref.state_reason,
                carry_weeks=0,
                carried=carried,
            )
        )
        seen.add(key)

    for key, ref in created_open_by_key.items():
        if key in seen:
            continue
        prev = prev_by_key.get(key)
        # Newly created this week still open. If somehow also unfinished last week,
        # treat as created_open with carry_weeks reset to 0 (born this week).
        items.append(
            IssueItem(
                repo=ref.repo,
                number=ref.number,
                title=ref.title,
                html_url=ref.html_url,
                bucket=BUCKET_CREATED_OPEN,
                created_at=ref.created_at,
                closed_at=ref.closed_at,
                state_reason=ref.state_reason,
                carry_weeks=0,
                carried=False,
            )
        )
        seen.add(key)
        _ = prev  # reserved for future diagnostics

    for key, prev in prev_by_key.items():
        if key in seen:
            continue
        if key in closed_by_key:
            continue
        current = resolve_current(prev.repo, prev.number)
        if current.state == "closed":
            bucket = bucket_for_closed_reason(current.state_reason)
            carried_done = bucket == BUCKET_COMPLETED
            if carried_done:
                completed_carried += 1
            items.append(
                IssueItem(
                    repo=current.repo,
                    number=current.number,
                    title=current.title or prev.title,
                    html_url=current.html_url or prev.html_url,
                    bucket=bucket,
                    created_at=current.created_at or prev.created_at,
                    closed_at=current.closed_at,
                    state_reason=current.state_reason,
                    carry_weeks=0,
                    carried=True,
                )
            )
            seen.add(key)
            continue
        # Still open → carry
        items.append(
            IssueItem(
                repo=current.repo or prev.repo,
                number=current.number or prev.number,
                title=current.title or prev.title,
                html_url=current.html_url or prev.html_url,
                bucket=BUCKET_CARRY_OPEN,
                created_at=current.created_at or prev.created_at,
                closed_at="",
                state_reason="",
                carry_weeks=int(prev.carry_weeks) + 1,
                carried=True,
            )
        )
        seen.add(key)

    kpi = IssueKpi(
        completed=sum(1 for i in items if i.bucket == BUCKET_COMPLETED),
        completed_carried=completed_carried,
        created_open=sum(1 for i in items if i.bucket == BUCKET_CREATED_OPEN),
        carry_open=sum(1 for i in items if i.bucket == BUCKET_CARRY_OPEN),
        cancelled=sum(1 for i in items if i.bucket == BUCKET_CANCELLED),
    )
    items.sort(key=lambda i: (i.bucket, i.repo, i.number))
    return items, kpi


_DELTA_KEYS = ("completed", "created_open", "carry_open")


def format_kpi_line(kpi: IssueKpi, prior: dict[str, object] | None) -> str:
    parts = [
        f"完成 {kpi.completed}",
    ]
    if kpi.completed_carried:
        parts[0] += f"（含结转关闭 {kpi.completed_carried}）"
    parts.append(f"本周新建仍 open {kpi.created_open}")
    parts.append(f"结转仍 open {kpi.carry_open}")
    if kpi.cancelled:
        parts.append(f"关闭但没做 {kpi.cancelled}")
    line = " · ".join(parts)
    if prior:
        deltas: list[str] = []
        for key in _DELTA_KEYS:
            cur = int(getattr(kpi, key))
            prev_val = prior.get(key)
            if prev_val is None:
                continue
            try:
                prev_n = int(prev_val)
            except (TypeError, ValueError):
                continue
            delta = cur - prev_n
            sign = f"+{delta}" if delta >= 0 else str(delta)
            deltas.append(f"{key} {sign}")
        if deltas:
            line += f"；vs 上周 {', '.join(deltas)}"
    if kpi.truncated:
        line += "；⚠ Search 结果截断（≥1000），列表不完整"
    return line


def _group_by_repo(items: list[IssueItem]) -> dict[str, list[IssueItem]]:
    grouped: dict[str, list[IssueItem]] = {}
    for item in items:
        grouped.setdefault(item.repo, []).append(item)
    return grouped


def _render_section(title: str, items: list[IssueItem], *, show_carry_weeks: bool = False) -> list[str]:
    lines = [f"## {title}", ""]
    if not items:
        lines.append("（无）")
        lines.append("")
        return lines
    for repo, rows in sorted(_group_by_repo(items).items()):
        lines.append(f"### {repo}")
        lines.append("")
        for item in sorted(rows, key=lambda r: r.number):
            label = f"- [{repo}#{item.number}]({item.html_url}) {item.title}".rstrip()
            if show_carry_weeks and item.carry_weeks:
                label += f" · 已结转 {item.carry_weeks} 周"
            if item.carried and item.bucket == BUCKET_COMPLETED:
                label += " · 结转关闭"
            lines.append(label)
        lines.append("")
    return lines


def render_markdown(snapshot: IssueWeekSnapshot) -> str:
    lines: list[str] = [
        f"# Issue 进度周报 · {snapshot.since} → {snapshot.until}",
        "",
        f"**范围**：{snapshot.scope} · **时区**：{snapshot.timezone}",
        "",
        format_kpi_line(snapshot.kpi, snapshot.prior_kpi),
        "",
    ]
    completed = [i for i in snapshot.items if i.bucket == BUCKET_COMPLETED]
    created_open = [i for i in snapshot.items if i.bucket == BUCKET_CREATED_OPEN]
    carry_open = [i for i in snapshot.items if i.bucket == BUCKET_CARRY_OPEN]
    cancelled = [i for i in snapshot.items if i.bucket == BUCKET_CANCELLED]
    lines.extend(_render_section("完成", completed))
    lines.extend(_render_section("未完成 · 本周新建", created_open))
    lines.extend(_render_section("未完成 · 结转", carry_open, show_carry_weeks=True))
    if cancelled:
        lines.extend(_render_section("关闭但没做", cancelled))
    return "\n".join(lines).rstrip() + "\n"


def render_email_brief(snapshot: IssueWeekSnapshot) -> str:
    """邮件正文：仅 KPI 简介；明细走 CSV 附件。"""
    lines = [
        f"Issue 进度周报 · {snapshot.since} → {snapshot.until}",
        "",
        f"范围：{snapshot.scope} · 时区：{snapshot.timezone}",
        "",
        format_kpi_line(snapshot.kpi, snapshot.prior_kpi),
        "",
        "详情见附件 issue-digest.csv。",
        "",
    ]
    return "\n".join(lines)


_CSV_COLUMNS = (
    "window",
    "bucket",
    "repo",
    "number",
    "title",
    "html_url",
    "created_at",
    "closed_at",
    "state_reason",
    "carry_weeks",
    "carried",
)


def build_issue_csv_rows(snapshot: IssueWeekSnapshot) -> list[dict[str, str]]:
    window = f"{snapshot.since}..{snapshot.until}"
    rows: list[dict[str, str]] = []
    for item in snapshot.items:
        rows.append(
            {
                "window": window,
                "bucket": item.bucket,
                "repo": item.repo,
                "number": str(item.number),
                "title": item.title,
                "html_url": item.html_url,
                "created_at": item.created_at,
                "closed_at": item.closed_at,
                "state_reason": item.state_reason,
                "carry_weeks": str(item.carry_weeks),
                "carried": "1" if item.carried else "0",
            }
        )
    return rows


def write_issue_csv(path: Path, snapshot: IssueWeekSnapshot) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(_CSV_COLUMNS))
        writer.writeheader()
        writer.writerows(build_issue_csv_rows(snapshot))


def week_snapshot_dir(history_dir: Path, since_label: str, until_label: str) -> Path:
    return history_dir / "weeks" / f"{since_label}_{until_label}"


def persist_issue_week(
    history_dir: Path,
    snapshot: IssueWeekSnapshot,
    markdown: str,
) -> tuple[Path, Path, Path]:
    week_dir = week_snapshot_dir(history_dir, snapshot.since, snapshot.until)
    week_dir.mkdir(parents=True, exist_ok=True)
    json_path = week_dir / "issues.json"
    md_path = week_dir / "issues.md"
    csv_path = week_dir / "issues.csv"
    json_path.write_text(
        json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(markdown, encoding="utf-8")
    write_issue_csv(csv_path, snapshot)
    return json_path, md_path, csv_path


def subject_for_snapshot(snapshot: IssueWeekSnapshot) -> str:
    return f"[issue-digest] {snapshot.since}→{snapshot.until}"


def activity_count(kpi: IssueKpi) -> int:
    return kpi.completed + kpi.created_open + kpi.carry_open + kpi.cancelled


def main() -> int:
    org = (os.environ.get("INPUT_ORG") or "").strip()
    if not org:
        raise SystemExit("INPUT_ORG is required")
    tz_name = os.environ.get("INPUT_TIMEZONE", "UTC") or "UTC"
    since_raw = os.environ.get("INPUT_SINCE", "")
    until_raw = os.environ.get("INPUT_UNTIL", "")
    exclude_file = os.environ.get("INPUT_EXCLUDE_FILE", "")
    exclude_csv = os.environ.get("INPUT_EXCLUDE", "")
    out_file = os.environ.get("INPUT_OUT", "issues.md") or "issues.md"
    history_dir_input = os.environ.get("INPUT_HISTORY_DIR", "digest-history") or "digest-history"
    verbose = os.environ.get("INPUT_VERBOSE", "false").lower() == "true"

    since, until, since_label, until_label = resolve_window(since_raw, until_raw, tz_name)
    _ = (since, until)  # window validated; labels used for Search
    excludes = load_excludes(exclude_file, exclude_csv)
    history_dir = Path(history_dir_input.strip() or "digest-history")
    scope = f"org:{org}"
    window_label = f"{since_label}..{until_label}"

    closed_q = build_closed_query(org, since_label, until_label)
    created_q = build_created_open_query(org, since_label, until_label)
    if verbose:
        eprint(f"closed query: {closed_q}")
        eprint(f"created-open query: {created_q}")

    closed_raw, closed_trunc = search_issues_api(closed_q)
    created_raw, created_trunc = search_issues_api(created_q)
    truncated = closed_trunc or created_trunc

    closed_refs = filter_excluded_refs(
        [r for r in (parse_search_item(x, org=org) for x in closed_raw) if r is not None],
        excludes,
        org=org,
    )
    created_refs = filter_excluded_refs(
        [r for r in (parse_search_item(x, org=org) for x in created_raw) if r is not None],
        excludes,
        org=org,
    )

    prev_snap = load_previous_snapshot(history_dir, since_label)
    previous_unfinished = unfinished_from_snapshot(prev_snap)
    prior_kpi = None
    if prev_snap and isinstance(prev_snap.get("kpi"), dict):
        prior_kpi = prev_snap["kpi"]

    cache: dict[str, IssueRef] = {ref.key: ref for ref in created_refs}
    cache.update({ref.key: ref for ref in closed_refs})

    def resolve_current(repo: str, number: int) -> IssueRef:
        key = issue_key(repo, number)
        cached = cache.get(key)
        if cached is not None:
            return cached
        ref = fetch_issue_state(repo, number)
        cache[key] = ref
        return ref

    items, kpi = classify_week(
        closed_refs=closed_refs,
        created_open_refs=created_refs,
        previous_unfinished=previous_unfinished,
        resolve_current=resolve_current,
    )
    kpi.truncated = truncated

    snapshot = IssueWeekSnapshot(
        scope=scope,
        window=window_label,
        since=since_label,
        until=until_label,
        timezone=tz_name,
        kpi=kpi,
        items=items,
        prior_kpi=prior_kpi if isinstance(prior_kpi, dict) else None,
    )
    markdown = render_markdown(snapshot)
    email_brief = render_email_brief(snapshot)

    out_path = Path(out_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # OUT = 邮件简介正文；完整明细在 history issues.md + issues.csv
    out_path.write_text(email_brief, encoding="utf-8")
    csv_out = csv_path_for_digest(str(out_path))
    write_issue_csv(csv_out, snapshot)
    json_path, md_hist, csv_hist = persist_issue_week(history_dir, snapshot, markdown)

    count = activity_count(kpi)
    subject = subject_for_snapshot(snapshot) if count else ""
    meta = {
        "digest-file": str(out_path) if count else "",
        "digest-csv-file": str(csv_out) if count else "",
        "history-json": str(json_path),
        "history-md": str(md_hist),
        "history-csv": str(csv_hist),
        "subject": subject,
        "repo-count": "",
        "active-count": str(count),
        "scope": scope,
        "has-activity": count > 0,
        "window": window_label,
        "timezone": tz_name,
        "kpi": kpi.to_dict(),
        "history-dir": str(history_dir),
    }
    write_meta(Path(META_FILE), meta)

    if count == 0:
        print(f"no issue activity in window {window_label} {tz_name}")
    else:
        print(f"issue digest written: {out_path} + {csv_out} ({count} items)")
    if verbose:
        eprint(format_kpi_line(kpi, snapshot.prior_kpi))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0) from None
