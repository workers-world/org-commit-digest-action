import json
import tempfile
import unittest
from pathlib import Path

from issue_digest import (
    BUCKET_CANCELLED,
    BUCKET_CARRY_OPEN,
    BUCKET_COMPLETED,
    BUCKET_CREATED_OPEN,
    IssueItem,
    IssueKpi,
    IssueRef,
    IssueWeekSnapshot,
    bucket_for_closed_reason,
    build_closed_query,
    build_created_open_query,
    build_issue_csv_rows,
    classify_week,
    filter_excluded_refs,
    format_kpi_line,
    issue_key,
    load_previous_snapshot,
    parse_search_item,
    persist_issue_week,
    render_email_brief,
    render_markdown,
    subject_for_snapshot,
    unfinished_from_snapshot,
)


class QueryAndParseTests(unittest.TestCase):
    def test_queries(self) -> None:
        self.assertEqual(
            build_closed_query("workers-world", "2026-09-28", "2026-10-05"),
            "org:workers-world is:issue archived:false closed:2026-09-28..2026-10-05",
        )
        self.assertEqual(
            build_created_open_query("workers-world", "2026-09-28", "2026-10-05"),
            "org:workers-world is:issue archived:false is:open created:2026-09-28..2026-10-05",
        )

    def test_bucket_reason(self) -> None:
        self.assertEqual(bucket_for_closed_reason(None), BUCKET_COMPLETED)
        self.assertEqual(bucket_for_closed_reason(""), BUCKET_COMPLETED)
        self.assertEqual(bucket_for_closed_reason("completed"), BUCKET_COMPLETED)
        self.assertEqual(bucket_for_closed_reason("not_planned"), BUCKET_CANCELLED)

    def test_parse_skips_prs(self) -> None:
        raw = {
            "number": 1,
            "title": "pr",
            "html_url": "https://github.com/o/r/pull/1",
            "state": "closed",
            "repository_url": "https://api.github.com/repos/o/r",
            "pull_request": {"url": "x"},
        }
        self.assertIsNone(parse_search_item(raw))

    def test_parse_repo_from_url(self) -> None:
        raw = {
            "number": 12,
            "title": "fix login",
            "html_url": "https://github.com/workers-world/sch1/issues/12",
            "state": "closed",
            "state_reason": "completed",
            "created_at": "2026-09-29T01:00:00Z",
            "closed_at": "2026-10-01T02:00:00Z",
            "repository_url": "https://api.github.com/repos/workers-world/sch1",
        }
        ref = parse_search_item(raw)
        assert ref is not None
        self.assertEqual(ref.repo, "workers-world/sch1")
        self.assertEqual(ref.key, "workers-world/sch1#12")
        self.assertEqual(ref.state_reason, "completed")


class CarryClassifyTests(unittest.TestCase):
    def _ref(
        self,
        repo: str,
        number: int,
        *,
        state: str = "open",
        title: str = "t",
        reason: str = "",
    ) -> IssueRef:
        return IssueRef(
            repo=repo,
            number=number,
            title=title,
            html_url=f"https://github.com/{repo}/issues/{number}",
            state=state,
            state_reason=reason,
            created_at="2026-09-29T00:00:00Z",
            closed_at="2026-10-01T00:00:00Z" if state == "closed" else "",
        )

    def test_classify_created_completed_cancelled_and_carry(self) -> None:
        closed = [
            self._ref("o/a", 1, state="closed", title="done", reason="completed"),
            self._ref("o/a", 2, state="closed", title="wont", reason="not_planned"),
            self._ref("o/b", 9, state="closed", title="carry closed", reason="completed"),
        ]
        created_open = [
            self._ref("o/a", 3, state="open", title="new open"),
        ]
        previous = [
            IssueItem(
                repo="o/b",
                number=9,
                title="carry closed",
                html_url="https://github.com/o/b/issues/9",
                bucket=BUCKET_CREATED_OPEN,
                carry_weeks=0,
            ),
            IssueItem(
                repo="o/b",
                number=10,
                title="still open",
                html_url="https://github.com/o/b/issues/10",
                bucket=BUCKET_CARRY_OPEN,
                carry_weeks=2,
            ),
        ]

        def resolve(repo: str, number: int) -> IssueRef:
            self.assertEqual((repo, number), ("o/b", 10))
            return self._ref("o/b", 10, state="open", title="still open")

        items, kpi = classify_week(
            closed_refs=closed,
            created_open_refs=created_open,
            previous_unfinished=previous,
            resolve_current=resolve,
        )
        by_key = {i.key: i for i in items}
        self.assertEqual(by_key["o/a#1"].bucket, BUCKET_COMPLETED)
        self.assertEqual(by_key["o/a#2"].bucket, BUCKET_CANCELLED)
        self.assertEqual(by_key["o/a#3"].bucket, BUCKET_CREATED_OPEN)
        self.assertTrue(by_key["o/b#9"].carried)
        self.assertEqual(by_key["o/b#9"].bucket, BUCKET_COMPLETED)
        self.assertEqual(by_key["o/b#10"].bucket, BUCKET_CARRY_OPEN)
        self.assertEqual(by_key["o/b#10"].carry_weeks, 3)
        self.assertEqual(kpi.completed, 2)
        self.assertEqual(kpi.completed_carried, 1)
        self.assertEqual(kpi.created_open, 1)
        self.assertEqual(kpi.carry_open, 1)
        self.assertEqual(kpi.cancelled, 1)

    def test_exclude_filter(self) -> None:
        refs = [
            self._ref("workers-world/keep", 1),
            self._ref("workers-world/skip-me", 2),
        ]
        kept = filter_excluded_refs(refs, {"skip-me"}, org="workers-world")
        self.assertEqual([r.number for r in kept], [1])


class HistoryAndRenderTests(unittest.TestCase):
    def test_load_previous_exact_until_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            week = root / "weeks" / "2026-09-21_2026-09-28"
            week.mkdir(parents=True)
            payload = {
                "since": "2026-09-21",
                "until": "2026-09-28",
                "kpi": {"completed": 1, "created_open": 2, "carry_open": 0},
                "items": [
                    {
                        "repo": "o/r",
                        "number": 5,
                        "title": "open",
                        "html_url": "https://github.com/o/r/issues/5",
                        "bucket": BUCKET_CREATED_OPEN,
                        "carry_weeks": 0,
                    }
                ],
            }
            (week / "issues.json").write_text(json.dumps(payload), encoding="utf-8")
            # distractor with wrong until
            other = root / "weeks" / "2026-09-14_2026-09-21"
            other.mkdir(parents=True)
            (other / "issues.json").write_text(
                json.dumps({"until": "2026-09-21", "items": []}),
                encoding="utf-8",
            )
            loaded = load_previous_snapshot(root, "2026-09-28")
            assert loaded is not None
            unfinished = unfinished_from_snapshot(loaded)
            self.assertEqual(len(unfinished), 1)
            self.assertEqual(unfinished[0].key, "o/r#5")

    def test_render_and_persist(self) -> None:
        snap = IssueWeekSnapshot(
            scope="org:workers-world",
            window="2026-09-28..2026-10-05",
            since="2026-09-28",
            until="2026-10-05",
            timezone="Asia/Shanghai",
            kpi=IssueKpi(completed=1, created_open=1, carry_open=1, completed_carried=1),
            prior_kpi={"completed": 0, "created_open": 0, "carry_open": 2},
            items=[
                IssueItem(
                    repo="o/a",
                    number=1,
                    title="done",
                    html_url="https://github.com/o/a/issues/1",
                    bucket=BUCKET_COMPLETED,
                    carried=True,
                ),
                IssueItem(
                    repo="o/a",
                    number=2,
                    title="new",
                    html_url="https://github.com/o/a/issues/2",
                    bucket=BUCKET_CREATED_OPEN,
                ),
                IssueItem(
                    repo="o/b",
                    number=3,
                    title="old",
                    html_url="https://github.com/o/b/issues/3",
                    bucket=BUCKET_CARRY_OPEN,
                    carry_weeks=2,
                ),
            ],
        )
        md = render_markdown(snap)
        self.assertIn("完成 1（含结转关闭 1）", md)
        self.assertIn("未完成 · 本周新建", md)
        self.assertIn("已结转 2 周", md)
        self.assertIn("vs 上周", md)
        kpi_line = format_kpi_line(snap.kpi, snap.prior_kpi)
        self.assertIn("completed +1", kpi_line)

        brief = render_email_brief(snap)
        self.assertIn("详情见附件 issue-digest.csv", brief)
        self.assertNotIn("### o/a", brief)
        self.assertEqual(subject_for_snapshot(snap), "[issue-digest] 2026-09-28→2026-10-05")

        rows = build_issue_csv_rows(snap)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["bucket"], BUCKET_COMPLETED)
        self.assertEqual(rows[2]["carry_weeks"], "2")

        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            json_path, md_path, csv_path = persist_issue_week(history, snap, md)
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())
            self.assertTrue(csv_path.is_file())
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["until"], "2026-10-05")
            self.assertEqual(len(data["items"]), 3)
            csv_text = csv_path.read_text(encoding="utf-8")
            self.assertIn("bucket,repo,number", csv_text)
            self.assertIn("carry_open", csv_text)

    def test_issue_key(self) -> None:
        self.assertEqual(issue_key("a/b", 7), "a/b#7")

    def test_two_week_carry_roundtrip(self) -> None:
        """Week1 snapshot → Week2 classify：未关闭的进入结转并累加 carry_weeks。"""
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            week1 = IssueWeekSnapshot(
                scope="org:workers-world",
                window="2026-09-21..2026-09-28",
                since="2026-09-21",
                until="2026-09-28",
                timezone="Asia/Shanghai",
                kpi=IssueKpi(created_open=1),
                items=[
                    IssueItem(
                        repo="o/r",
                        number=5,
                        title="wip",
                        html_url="https://github.com/o/r/issues/5",
                        bucket=BUCKET_CREATED_OPEN,
                        carry_weeks=0,
                    )
                ],
            )
            persist_issue_week(history, week1, render_markdown(week1))
            prev = load_previous_snapshot(history, "2026-09-28")
            unfinished = unfinished_from_snapshot(prev)

            def resolve(repo: str, number: int) -> IssueRef:
                return IssueRef(
                    repo=repo,
                    number=number,
                    title="wip",
                    html_url=f"https://github.com/{repo}/issues/{number}",
                    state="open",
                )

            items, kpi = classify_week(
                closed_refs=[],
                created_open_refs=[],
                previous_unfinished=unfinished,
                resolve_current=resolve,
            )
            self.assertEqual(kpi.carry_open, 1)
            self.assertEqual(items[0].carry_weeks, 1)
            self.assertEqual(items[0].bucket, BUCKET_CARRY_OPEN)


if __name__ == "__main__":
    unittest.main()
