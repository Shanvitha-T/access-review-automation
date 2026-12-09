from pathlib import Path

import pandas as pd

AS_OF = pd.Timestamp(2026, 11, 30)
DORMANT_DAYS = 200

COLUMNS = [
    "exception_type", "employee_id", "name", "department", "app_id", "app_name",
    "owner_team", "criticality", "role", "last_login", "days_idle",
]


def load(clean_path="output/clean_accounts.csv", data_dir="data"):
    accounts = pd.read_csv(clean_path, parse_dates=["last_login"])
    employees = pd.read_csv(Path(data_dir) / "employees.csv")
    apps = pd.read_csv(Path(data_dir) / "applications.csv")
    return accounts, employees, apps


def build_exceptions(accounts, employees, apps) -> pd.DataFrame:
    """Compare clean accounts with the HR list and list every exception."""
    hr = employees[["employee_id", "name", "department", "status"]].rename(
        columns={"status": "employee_status"}
    )
    df = accounts.merge(hr, on="employee_id", how="left").merge(apps, on="app_id", how="left")

    active = df[df["status"] == "Active"].copy()
    active["days_idle"] = (AS_OF - active["last_login"]).dt.days
    employed = active["employee_status"] == "Active"

    rules = {
        "terminated_with_access": active["employee_status"] == "Terminated",
        "orphaned_account": active["employee_status"].isna(),
        "dormant_account": employed & (active["days_idle"] >= DORMANT_DAYS),
        "excess_privilege": (
            employed
            & (active["role"] == "Admin")
            & (active["department"] != "IT")
            & (active["criticality"] == "High")
        ),
    }

    found = []
    for label, mask in rules.items():
        part = active[mask].copy()
        part["exception_type"] = label
        found.append(part)

    result = pd.concat(found)[COLUMNS]
    return result.sort_values(["owner_team", "exception_type", "employee_id", "app_id"]).reset_index(drop=True)


def run(clean_path="output/clean_accounts.csv", data_dir="data", out_dir="output") -> dict:
    out = Path(out_dir)
    follow = out / "followups"
    follow.mkdir(parents=True, exist_ok=True)

    accounts, employees, apps = load(clean_path, data_dir)
    exceptions = build_exceptions(accounts, employees, apps)
    exceptions.to_csv(out / "exceptions.csv", index=False, date_format="%Y-%m-%d")

    for team, rows in exceptions.groupby("owner_team"):
        name = team.lower().replace(" ", "_")
        rows.to_csv(follow / f"{name}.csv", index=False, date_format="%Y-%m-%d")

    return {
        "exceptions": len(exceptions),
        "by_type": exceptions["exception_type"].value_counts().to_dict(),
        "people_terminated": exceptions.loc[
            exceptions["exception_type"] == "terminated_with_access", "employee_id"
        ].nunique(),
        "by_team": exceptions["owner_team"].value_counts().to_dict(),
    }


if __name__ == "__main__":
    s = run()
    print(f"total exceptions: {s['exceptions']}")
    for kind, n in sorted(s["by_type"].items()):
        print(f"  {kind}: {n}")
    print(f"terminated employees with access: {s['people_terminated']}")
    print("by owner team:")
    for team, n in sorted(s["by_team"].items()):
        print(f"  {team}: {n}")