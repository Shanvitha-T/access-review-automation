import random
from datetime import datetime
from pathlib import Path

import pandas as pd

SEED = 7
DATA = Path("data")
RAW = Path("raw")
A_APPS = {"APP01", "APP02", "APP03", "APP04"}  # source A; the rest are source B

random.seed(SEED)


def safe_rows(accounts, employees, planted):
    """Rows we can damage without changing the planted security findings."""
    active = set(employees.loc[employees["status"] == "Active", "employee_id"])
    planted_emps = set()
    for key in planted["key"]:
        planted_emps.add(key.split("|")[0])
    return [
        i for i, r in accounts.iterrows()
        if r["employee_id"] in active and r["employee_id"] not in planted_emps
    ]


def to_source_b_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return value  # leave invalid text as it is


def main():
    RAW.mkdir(exist_ok=True)
    accounts = pd.read_csv(DATA / "accounts.csv", dtype=str)
    employees = pd.read_csv(DATA / "employees.csv", dtype=str)
    planted = pd.read_csv(DATA / "planted_issues.csv", dtype=str)

    candidates = safe_rows(accounts, employees, planted)
    chosen = random.sample(candidates, 24)
    missing_idx, date_idx, role_idx, dup_idx = chosen[:5], chosen[5:10], chosen[10:14], chosen[14:24]

    defects = []
    df = accounts.copy()
    for i in missing_idx:
        defects.append(("missing_employee_id", f"{df.at[i, 'employee_id']}|{df.at[i, 'app_id']}"))
        df.at[i, "employee_id"] = ""
    for n, i in enumerate(date_idx):
        defects.append(("invalid_date", f"{df.at[i, 'employee_id']}|{df.at[i, 'app_id']}"))
        df.at[i, "last_login"] = "N/A" if n < 3 else "2027-03-15"  # 3 unreadable, 2 in the future
    for i in role_idx:
        defects.append(("invalid_role", f"{df.at[i, 'employee_id']}|{df.at[i, 'app_id']}"))
        df.at[i, "role"] = "SuperUser"

    duplicates = df.loc[dup_idx].copy()
    for i in dup_idx:
        defects.append(("duplicate_row", f"{df.at[i, 'employee_id']}|{df.at[i, 'app_id']}"))
    df = pd.concat([df, duplicates], ignore_index=True)
    df = df.sample(frac=1, random_state=SEED).reset_index(drop=True)

    df = df.drop(columns=["account_id"])
    source_a = df[df["app_id"].isin(A_APPS)].copy()
    source_b = df[~df["app_id"].isin(A_APPS)].copy()

    # Source B: different column names, date format, and messy text
    source_b["last_login"] = source_b["last_login"].map(to_source_b_date)
    source_b["employee_id"] = source_b["employee_id"].map(
        lambda v: v.lower() if v and random.random() < 0.3 else v)
    source_b["role"] = source_b["role"].map(
        lambda v: random.choice([v.upper(), v.lower(), f" {v} "]))
    source_b["status"] = source_b["status"].map(
        lambda v: random.choice([v.upper(), v.lower(), f"{v} "]))
    source_b = source_b.rename(columns={
        "employee_id": "User ID", "app_id": "Application", "role": "Access Level",
        "last_login": "Last Logon", "status": "Account Status"})

    source_a.to_csv(RAW / "access_source_a.csv", index=False)
    source_b.to_csv(RAW / "access_source_b.csv", index=False)
    pd.DataFrame(defects, columns=["defect_type", "key"]).to_csv(
        RAW / "planted_defects.csv", index=False)

    print(f"source A rows: {len(source_a)}")
    print(f"source B rows: {len(source_b)}")
    print(pd.DataFrame(defects, columns=["defect_type", "key"]).defect_type.value_counts())


if __name__ == "__main__":
    main()