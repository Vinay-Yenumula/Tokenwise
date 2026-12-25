"""Business-rule tests. Names include BR-xx so the spec can be traced."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from app.rules.money import money_str, round_money, round_pct
from app.rules.pipeline import request_cost, PriceRow
from app.rules.timestamps import parse_timestamp
from tests.helpers import event, run


def test_br01_normalises_case_and_spaces():
    result = run(
        [
            event(
                event_id=" evt-1 ",
                user_email=" Ann@Example.COM ",
                project_code=" prj-1 ",
                model=" Orca-Mini ",
                status=" Success ",
            )
        ]
    )
    row = result.classified[0]
    assert row.event_id == "EVT-1"
    assert row.user_email == "ann@example.com"
    assert row.project_code == "PRJ-1"
    assert row.model == "orca-mini"
    assert row.status == "success"
    assert row.disposition == "BILLED"


def test_br02_duplicate_exact_and_conflict_first_row_wins():
    result = run(
        [
            event(event_id="EVT-1", input_tokens="1000000"),
            event(event_id="evt-1", input_tokens="1000000"),  # exact after trim of id; other cols match
            event(event_id="EVT-1", input_tokens="2000000"),  # conflict
            event(event_id="EVT-2", input_tokens="not-a-number"),  # first row kept even if later invalid
            event(event_id="EVT-2", input_tokens="1000000"),
        ]
    )
    reasons = [row.reason for row in result.classified]
    assert reasons[1] == "DUPLICATE_EXACT"
    assert reasons[2] == "DUPLICATE_CONFLICT"
    assert result.classified[3].reason == "INVALID_TOKENS"
    assert reasons[4] == "DUPLICATE_CONFLICT"
    assert result.summary["excluded_rows"]["DUPLICATE_EXACT"] == 1
    assert result.summary["excluded_rows"]["DUPLICATE_CONFLICT"] == 2
    assert result.summary["billed_events"] == 1


def test_br02_duplicate_check_runs_before_other_checks():
    result = run(
        [
            event(event_id="EVT-9", timestamp="not-a-time"),
            event(event_id="EVT-9", timestamp="also-bad"),
        ]
    )
    assert result.classified[0].reason == "INVALID_TIMESTAMP"
    assert result.classified[1].reason == "DUPLICATE_CONFLICT"
    assert result.summary["excluded_rows"]["INVALID_TIMESTAMP"] == 1
    assert result.summary["excluded_rows"]["DUPLICATE_CONFLICT"] == 1


def test_br03_first_failure_wins():
    result = run(
        [
            event(
                event_id="EVT-1",
                timestamp="bad",
                input_tokens="nope",
                status="timeout",
            )
        ]
    )
    assert result.classified[0].reason == "INVALID_TIMESTAMP"


def test_br04_accepts_offsets_fractional_seconds_and_naive_utc():
    assert parse_timestamp("2026-11-15T23:30:00-05:00") == datetime(2026, 11, 16, 4, 30, tzinfo=timezone.utc)
    assert parse_timestamp("2026-12-01T03:15:00+05:30") == datetime(2026, 11, 30, 21, 45, tzinfo=timezone.utc)
    assert parse_timestamp("2026-11-01T00:00:00") == datetime(2026, 11, 1, tzinfo=timezone.utc)
    assert parse_timestamp("2026-11-01T00:00:00.250Z") is not None
    assert parse_timestamp("16/11/2026 10:22") is None
    assert parse_timestamp("2026-11-12 14:03") is None
    assert parse_timestamp("2026-11-31T10:00:00Z") is None
    assert parse_timestamp("") is None


def test_br04_and_br05_period_uses_utc_after_offset():
    result = run(
        [
            event(event_id="EVT-1", timestamp="2026-12-01T03:15:00+05:30"),  # still November UTC
            event(event_id="EVT-2", timestamp="2026-11-01T00:00:00+05:30"),  # 2026-10-31 UTC, out
            event(event_id="EVT-3", timestamp="2026-12-01T00:00:00Z"),  # exclusive end
        ]
    )
    assert result.classified[0].disposition == "BILLED"
    assert result.classified[1].reason == "OUT_OF_PERIOD"
    assert result.classified[2].reason == "OUT_OF_PERIOD"


def test_br06_tokens_and_cached_exceeds_input():
    result = run(
        [
            event(event_id="EVT-1", input_tokens="18k"),
            event(event_id="EVT-2", output_tokens="-1"),
            event(event_id="EVT-3", input_tokens="10.5"),
            event(event_id="EVT-4", cached_input_tokens="1.0"),
            event(event_id="EVT-5", input_tokens="10", cached_input_tokens="11"),
            event(event_id="EVT-6", input_tokens="10", cached_input_tokens=""),
        ]
    )
    assert [row.reason for row in result.classified[:5]] == [
        "INVALID_TOKENS",
        "INVALID_TOKENS",
        "INVALID_TOKENS",
        "INVALID_TOKENS",
        "CACHED_EXCEEDS_INPUT",
    ]
    assert result.classified[5].disposition == "BILLED"
    assert result.classified[5].cached_input_tokens == 0


def test_br07_and_br08_status_and_errors_are_not_billed():
    result = run(
        [
            event(event_id="EVT-1", status="ERROR"),
            event(event_id="EVT-2", status="timeout"),
            event(event_id="EVT-3", status=""),
        ]
    )
    assert result.classified[0].disposition == "ERROR"
    assert result.summary["error_events"] == 1
    assert result.classified[1].reason == "INVALID_STATUS"
    assert result.classified[2].reason == "INVALID_STATUS"
    assert result.summary["billed_events"] == 0


def test_br09_alias_and_unknown_model():
    result = run(
        [
            event(event_id="EVT-1", model="mini"),
            event(event_id="EVT-2", model="falcon-xl"),
        ]
    )
    assert result.classified[0].disposition == "BILLED"
    assert result.classified[0].priced_model == "orca-mini"
    assert result.classified[1].reason == "UNKNOWN_MODEL"
    assert result.summary["unpriced_by_model"]["falcon-xl"] == 1


def test_br10_price_in_effect_uses_utc_date_and_no_price_before_start():
    result = run(
        [
            event(event_id="EVT-1", timestamp="2026-11-15T23:30:00-05:00", model="orca-mini"),
            event(event_id="EVT-2", timestamp="2026-11-09T12:00:00Z", model="late-model"),
            event(event_id="EVT-3", timestamp="2026-11-10T00:00:00Z", model="late-model"),
        ]
    )
    assert result.classified[0].price_effective_from.isoformat() == "2026-11-16"
    assert result.classified[1].reason == "NO_PRICE_IN_EFFECT"
    assert result.classified[2].disposition == "BILLED"


def test_br11_and_br12_cost_formula_and_half_up_rounding():
    price = PriceRow(
        model="orca-mini",
        effective_from=__import__("datetime").date(2026, 9, 1),
        input_usd_per_mtok=Decimal("1.00"),
        cached_input_usd_per_mtok=Decimal("0.10"),
        output_usd_per_mtok=Decimal("2.00"),
        source_order=0,
    )
    # 800000 uncached * 1 + 200000 cached * 0.10 + 500000 output * 2 = 0.8 + 0.02 + 1.0 = 1.82
    cost = request_cost(1_000_000, 200_000, 500_000, price)
    assert cost == Decimal("1.82")
    assert money_str(Decimal("1.005")) == "1.01"
    assert money_str(Decimal("1.004")) == "1.00"
    assert str(round_pct(Decimal("80.05"))) == "80.1"
    assert str(round_money(Decimal("0.005"))) == "0.01"


def test_br13_user_then_project_then_unallocated():
    result = run(
        [
            event(event_id="EVT-1", user_email="ann@example.com", timestamp="2026-11-12T10:00:00Z"),
            # bob starts on 2026-11-20, so a 12 Nov request falls through to the project
            event(event_id="EVT-2", user_email="bob@example.com", project_code="PRJ-1", timestamp="2026-11-12T10:00:00Z"),
            event(event_id="EVT-3", user_email="bob@example.com", project_code="PRJ-2", timestamp="2026-11-21T10:00:00Z"),
            event(event_id="EVT-4", user_email="", project_code="PRJ-2"),
            event(event_id="EVT-5", user_email="svc-bot@example.com", project_code=""),
        ]
    )
    assert result.classified[0].attribution == "USER"
    assert result.classified[0].department_code == "ENG"
    assert result.classified[1].attribution == "PROJECT"
    assert result.classified[1].department_code == "ENG"
    assert result.classified[2].attribution == "USER"
    assert result.classified[2].department_code == "OPS"
    assert result.classified[3].attribution == "PROJECT"
    assert result.classified[4].attribution == "UNALLOCATED"


def test_br14_unknown_department_does_not_fall_through():
    history = [
        {"user_email": "ann@example.com", "department_code": "RND", "effective_from": "2026-01-01"},
    ]
    result = run(
        [event(event_id="EVT-1", user_email="ann@example.com", project_code="PRJ-1")],
        history=history,
    )
    assert result.classified[0].attribution == "UNALLOCATED"
    assert result.summary["unallocated_direct_cost_usd"] != "0.00"

    result2 = run(
        [event(event_id="EVT-2", user_email="", project_code="PRJ-X")],
    )
    assert result2.classified[0].attribution == "UNALLOCATED"


def test_br15_to_br21_chargeback_fee_budget_and_breach():
    # Two ENG requests of 1.00 each on day 1 and day 2 using 1e6 input tokens at $1/Mtok.
    usage = [
        event(event_id="EVT-1", timestamp="2026-11-01T01:00:00Z", input_tokens="1000000"),
        event(event_id="EVT-2", timestamp="2026-11-02T01:00:00Z", input_tokens="1000000"),
        event(event_id="EVT-3", timestamp="2026-11-01T01:00:00Z", user_email="bob@example.com", project_code="PRJ-2", input_tokens="1000000"),
    ]
    # bob has no history until 20 Nov, so EVT-3 goes to OPS via project.
    depts = [
        {"department_code": "ENG", "department_name": "Engineering", "monthly_budget_usd": "10.00"},
        {"department_code": "OPS", "department_name": "Operations", "monthly_budget_usd": "1.50"},
        {"department_code": "LEG", "department_name": "Legal", "monthly_budget_usd": ""},
    ]
    result = run(usage, departments=depts, platform_fee_usd=Decimal("1.00"))
    by_code = {row["department_code"]: row for row in result.summary["departments"]}
    assert by_code["ENG"]["direct_cost_usd"] == "2.00"
    assert by_code["OPS"]["direct_cost_usd"] == "1.00"
    assert by_code["LEG"]["direct_cost_usd"] == "0.00"
    assert by_code["LEG"]["platform_share_usd"] == "0.00"
    # shares 2/3 and 1/3 of 1.00 -> 0.67 and 0.33 after largest remainder
    assert by_code["ENG"]["platform_share_usd"] == "0.67"
    assert by_code["OPS"]["platform_share_usd"] == "0.33"
    assert by_code["ENG"]["total_charge_usd"] == "2.67"
    assert by_code["LEG"]["status"] == "No budget"
    assert by_code["LEG"]["pct_of_budget"] == ""
    # OPS total 1.33 / 1.50 = 88.666 -> 88.7 Watch
    assert by_code["OPS"]["pct_of_budget"] == "88.7"
    assert by_code["OPS"]["status"] == "Watch"
    assert result.summary["platform_fee_allocated_usd"] == "1.00"
    assert result.summary["grand_total_usd"] == money_str(
        Decimal(result.summary["total_direct_cost_usd"]) + Decimal("1.00")
    )
    # ENG budget 10, running charge stays under
    assert by_code["ENG"]["breach_date"] == ""
    # OPS: day 1 running = 1.00 + 0.33/30 > 1.50? 1.011 < 1.50, never exceeds
    assert by_code["OPS"]["breach_date"] == ""


def test_br16_largest_remainder_ties_go_a_to_z():
    usage = [
        event(event_id="EVT-1", user_email="ann@example.com", input_tokens="1000000"),
        event(
            event_id="EVT-2",
            user_email="",
            project_code="PRJ-2",
            input_tokens="1000000",
        ),
    ]
    depts = [
        {"department_code": "AAA", "department_name": "A", "monthly_budget_usd": "100"},
        {"department_code": "BBB", "department_name": "B", "monthly_budget_usd": "100"},
    ]
    history = [{"user_email": "ann@example.com", "department_code": "AAA", "effective_from": "2026-01-01"}]
    projects = [
        {"project_code": "PRJ-1", "project_name": "One", "owning_department_code": "AAA"},
        {"project_code": "PRJ-2", "project_name": "Two", "owning_department_code": "BBB"},
    ]
    result = run(usage, departments=depts, history=history, projects=projects, platform_fee_usd=Decimal("0.01"))
    by_code = {row["department_code"]: row for row in result.summary["departments"]}
    # equal shares of 1 cent: both floor to 0, leftover 1 cent goes to AAA (A to Z)
    assert by_code["AAA"]["platform_share_usd"] == "0.01"
    assert by_code["BBB"]["platform_share_usd"] == "0.00"


def test_br18_status_thresholds_use_rounded_percentage():
    # Force totals by using known costs. 1e6 tokens at $1 = $1 direct, fee 0.
    def status_for(budget: str, tokens: str) -> str:
        result = run(
            [event(input_tokens=tokens)],
            departments=[{"department_code": "ENG", "department_name": "Engineering", "monthly_budget_usd": budget}],
            history=[{"user_email": "ann@example.com", "department_code": "ENG", "effective_from": "2026-01-01"}],
            platform_fee_usd=Decimal("0.00"),
        )
        return result.summary["departments"][0]["status"]

    assert status_for("10.00", "7990000") == "OK"  # 7.99 / 10 = 79.9
    assert status_for("10.00", "8000000") == "Watch"  # 80.0
    assert status_for("10.00", "10000000") == "Over"  # 100.0
    assert status_for("10.00", "12000000") == "Critical"  # 120.0


def test_br19_breach_date_compares_unrounded_running_charge():
    # ENG budget 1.50. Day 1 cost 1.00, fee share 1.00 over 30 days.
    # running day 1 = 1 + 1/30 = 1.0333 < 1.50
    # day 2 = 2 + 2/30 > 1.50
    usage = [
        event(event_id="EVT-1", timestamp="2026-11-01T01:00:00Z", input_tokens="1000000"),
        event(event_id="EVT-2", timestamp="2026-11-02T01:00:00Z", input_tokens="1000000"),
    ]
    result = run(
        usage,
        departments=[{"department_code": "ENG", "department_name": "Engineering", "monthly_budget_usd": "1.50"}],
        platform_fee_usd=Decimal("1.00"),
    )
    assert result.summary["departments"][0]["breach_date"] == "2026-11-02"


def test_br20_unallocated_gets_no_fee_or_budget():
    result = run([event(user_email="", project_code="")])
    assert result.summary["attribution_counts"]["UNALLOCATED"] == 1
    assert result.unallocated_report["platform_share_usd"] == "0.00"
    assert result.unallocated_report["budget_usd"] == ""
    # no department had usage, so the platform fee is not allocated
    assert result.summary["platform_fee_allocated_usd"] == "0.00"


def test_br21_top_users_include_service_accounts_and_tie_break_email():
    usage = [
        event(event_id="EVT-1", user_email="zeta@example.com", input_tokens="2000000"),
        event(event_id="EVT-2", user_email="alpha@example.com", input_tokens="2000000"),
        event(event_id="EVT-3", user_email="svc-bot@example.com", input_tokens="3000000"),
        event(event_id="EVT-4", user_email="", project_code="PRJ-1", input_tokens="9000000"),
    ]
    result = run(usage)
    emails = [row["user_email"] for row in result.summary["top_5_users_by_cost"]]
    assert emails[0] == "svc-bot@example.com"
    assert emails[1] == "alpha@example.com"
    assert emails[2] == "zeta@example.com"
    assert "" not in emails


def test_department_with_no_usage_is_still_reported():
    result = run([event()])
    codes = [row["department_code"] for row in result.summary["departments"]]
    assert codes == ["ENG", "LEG", "OPS"]
