import filecmp

import pandas as pd
import pytest

from pipeline import clean, load_sources, run, VALID_ROLES


@pytest.fixture(scope="module")
def result():
    good, rejected = clean(load_sources("raw"))
    return good, rejected


@pytest.fixture(scope="module")
def planted():
    return pd.read_csv("raw/planted_defects.csv", dtype=str)


def test_row_counts(result):
    good, rejected = result
    assert len(good) == 1434
    assert len(rejected) == 24


def test_rejections_by_reason(result):
    _, rejected = result
    counts = rejected["reject_reason"].value_counts().to_dict()
    assert counts == {
        "duplicate_row": 10,
        "invalid_date": 5,
        "invalid_role": 4,
        "missing_employee_id": 5,
    }


@pytest.mark.parametrize("defect", ["duplicate_row", "invalid_date", "invalid_role"])
def test_every_planted_defect_is_caught(result, planted, defect):
    _, rejected = result
    caught = set(rejected.loc[rejected["reject_reason"] == defect, "key"])
    expected = set(planted.loc[planted["defect_type"] == defect, "key"])
    assert caught == expected


def test_clean_data_has_no_duplicates(result):
    good, _ = result
    assert not good.duplicated(["employee_id", "app_id"]).any()


def test_formatting_is_fixed(result):
    good, _ = result
    assert set(good["role"]) <= VALID_ROLES
    assert set(good["status"]) <= {"Active", "Disabled"}
    assert good["employee_id"].str.match(r"^[EX]\d+$").all()
    assert pd.api.types.is_datetime64_any_dtype(good["last_login"])


def test_security_findings_are_not_lost(result):
    good, _ = result
    orphaned = good["employee_id"].str.startswith("X").sum()
    assert orphaned == 15


def test_pipeline_is_repeatable(tmp_path):
    run("raw", tmp_path / "one")
    run("raw", tmp_path / "two")
    for name in ["clean_accounts.csv", "rejected_rows.csv"]:
        assert filecmp.cmp(tmp_path / "one" / name, tmp_path / "two" / name, shallow=False)