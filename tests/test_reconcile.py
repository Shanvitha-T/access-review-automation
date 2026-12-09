import pandas as pd
import pytest

import checks
import pipeline
import reconcile


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    pipeline.run("raw", out)
    summary = reconcile.run(out / "clean_accounts.csv", "data", out)
    exceptions = pd.read_csv(out / "exceptions.csv")
    return out, summary, exceptions


def keys(df):
    return set(df["employee_id"] + "|" + df["app_id"])


def test_exception_counts(outputs):
    _, summary, _ = outputs
    assert summary["exceptions"] == 163
    assert summary["by_type"] == {
        "terminated_with_access": 70,
        "dormant_account": 66,
        "orphaned_account": 15,
        "excess_privilege": 12,
    }
    assert summary["people_terminated"] == 20


@pytest.mark.parametrize("kind, check", [
    ("terminated_with_access", checks.terminated_with_access),
    ("orphaned_account", checks.orphaned_accounts),
    ("dormant_account", checks.dormant_accounts),
    ("excess_privilege", checks.excess_privilege),
])
def test_matches_independent_checks(outputs, kind, check):
    """The pipeline, built from messy exports, finds the same accounts as checks.py on the original data."""
    _, _, exceptions = outputs
    found = keys(exceptions[exceptions["exception_type"] == kind])
    expected = keys(check(checks.load()))
    assert found == expected


def test_followup_files_split_by_owner(outputs):
    out, _, exceptions = outputs
    files = list((out / "followups").glob("*.csv"))
    assert len(files) == exceptions["owner_team"].nunique()
    total = 0
    for f in files:
        rows = pd.read_csv(f)
        assert rows["owner_team"].nunique() == 1
        total += len(rows)
    assert total == len(exceptions)


def test_reconciliation_is_repeatable(tmp_path):
    for name in ["one", "two"]:
        pipeline.run("raw", tmp_path / name)
        reconcile.run(tmp_path / name / "clean_accounts.csv", "data", tmp_path / name)
    a = (tmp_path / "one" / "exceptions.csv").read_bytes()
    b = (tmp_path / "two" / "exceptions.csv").read_bytes()
    assert a == b