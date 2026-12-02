# tests/test_window.py

- ResolveWindowTests · class · L10-L74 — class ResolveWindowTests(unittest.TestCase)
- _now · method · L13-L14 — def _now(self, y: int, m: int, d: int, hour: int = 12) -> datetime
- test_scheduled_empty_defaults_to_last_completed_mon_mon · method · L16-L22 — def test_scheduled_empty_defaults_to_last_completed_mon_mon(self) -> None: # 2026-10-05 is a Monday; cron covers the prior Mon–Mon week ending that day.
- test_ad_hoc_empty_defaults_to_monday_through_today · method · L24-L31 — def test_ad_hoc_empty_defaults_to_monday_through_today(self) -> None: # 2026-10-07 is Wednesday; partial week from Monday 10/5 through today.
- test_ad_hoc_clamps_future_until_to_today · method · L33-L45 — def test_ad_hoc_clamps_future_until_to_today(self) -> None: # Chained preview often sets until to next Monday; mid-week that must cap at today.
- test_explicit_full_mon_mon_week_unchanged · method · L47-L58 — def test_explicit_full_mon_mon_week_unchanged(self) -> None
- test_trend_window_labels_match_resolve_until · method · L60-L74 — def test_trend_window_labels_match_resolve_until(self) -> None
