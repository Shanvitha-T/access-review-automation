from datetime import date
from pathlib import Path

import pandas as pd

AS_OF = pd.Timestamp(date(2026, 11, 30))
DORMANT_DAYS = 200


def load(data_dir: str = "data") -> dict:
    d = Path(data_dir)
    return {
        "employees": pd.read_csv(d / "employees.csv", parse_dates=["hire_date", "termination_date"]),
        "applications": pd.read_csv(d / "applications.csv"),
        "accounts": pd.read_csv(d / "accounts.csv", parse_dates=["last_login"]),
        "reviews": pd.read_csv(d / "reviews.csv", parse_dates=["due_date", "decision_date"]),
    }


def terminated_with_access(data: dict) -> pd.DataFrame:
    """Active accounts that belong to terminated employees."""
    merged = data["accounts"].merge(data["employees"], on="employee_id")
    return merged[(merged["status_x"] == "Active") & (merged["status_y"] == "Terminated")]


def orphaned_accounts(data: dict) -> pd.DataFrame:
    """Accounts with no matching HR record."""
    known = set(data["employees"]["employee_id"])
    return data["accounts"][~data["accounts"]["employee_id"].isin(known)]


def dormant_accounts(data: dict) -> pd.DataFrame:
    """Active accounts of active employees with no login for 200+ days."""
    merged = data["accounts"].merge(data["employees"], on="employee_id")
    active = merged[(merged["status_x"] == "Active") & (merged["status_y"] == "Active")]
    idle_days = (AS_OF - active["last_login"]).dt.days
    return active[idle_days >= DORMANT_DAYS]


def excess_privilege(data: dict) -> pd.DataFrame:
    """Non-IT active employees with Admin on a high-criticality application."""
    merged = (
        data["accounts"]
        .merge(data["employees"], on="employee_id")
        .merge(data["applications"], on="app_id")
    )
    return merged[
        (merged["role"] == "Admin")
        & (merged["status_x"] == "Active")
        & (merged["status_y"] == "Active")
        & (merged["department"] != "IT")
        & (merged["criticality"] == "High")
    ]