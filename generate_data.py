import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

SEED = 42
AS_OF = date(2026, 11, 30)
REVIEW_DUE = date(2026, 11, 15)
OUT = Path("data")

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("en_CA")

DEPARTMENTS = ["Finance", "HR", "IT", "Sales", "Operations", "Legal", "Marketing"]
APPS = [
    ("APP01", "Payroll", "Finance Systems", "High"),
    ("APP02", "General Ledger", "Finance Systems", "High"),
    ("APP03", "HR Portal", "HR Systems", "Medium"),
    ("APP04", "CRM", "Sales Operations", "Medium"),
    ("APP05", "Customer Database", "Data Governance", "High"),
    ("APP06", "Document Management", "IT Services", "Low"),
    ("APP07", "Ticketing", "IT Services", "Low"),
    ("APP08", "Contract Repository", "Legal Operations", "Medium"),
]
HIGH_APPS = [a[0] for a in APPS if a[3] == "High"]
APP_OWNER = {a[0]: a[2] for a in APPS}


def days_ago(n):
    return AS_OF - timedelta(days=n)


def build():
    # --- HR list ---
    employees = []
    for i in range(1, 401):
        employees.append({
            "employee_id": f"E{i:04d}",
            "name": fake.name(),
            "department": random.choice(DEPARTMENTS),
            "hire_date": days_ago(random.randint(100, 3000)),
            "status": "Active",
            "termination_date": None,
        })
    terminated = random.sample(range(len(employees)), 30)
    for idx in terminated:
        employees[idx]["status"] = "Terminated"
        employees[idx]["termination_date"] = days_ago(random.randint(5, 300))
    for e in employees:
        e["email"] = f"{e['employee_id'].lower()}@example.com"

    by_id = {e["employee_id"]: e for e in employees}
    terminated_ids = [employees[i]["employee_id"] for i in terminated]
    leaky_ids = set(random.sample(terminated_ids, 20))  # keep active access

    # --- Accounts, keyed by (employee, application) so there are no duplicates ---
    accounts = {}

    def add(emp_id, app_id, role, last_login, status="Active"):
        accounts[(emp_id, app_id)] = {
            "employee_id": emp_id,
            "app_id": app_id,
            "role": role,
            "last_login": last_login,
            "status": status,
        }

    for e in employees:
        for app in random.sample(APPS, random.randint(2, 5)):
            role = random.choices(["Read", "Write", "Admin"], [60, 30, 10])[0]
            if e["status"] == "Active":
                if role == "Admin" and e["department"] != "IT":
                    role = "Write"  # normal data stays clean; problems are planted below
                add(e["employee_id"], app[0], role, days_ago(random.randint(0, 60)))
            else:
                last = e["termination_date"] - timedelta(days=random.randint(1, 30))
                status = "Active" if e["employee_id"] in leaky_ids else "Disabled"
                add(e["employee_id"], app[0], role, last, status)

    planted = []
    for emp_id in sorted(leaky_ids):
        planted.append(("terminated_with_access", emp_id))

    # Dormant accounts: about 5% of active accounts on active employees
    active_keys = [k for k, a in accounts.items()
                   if a["status"] == "Active" and by_id[k[0]]["status"] == "Active"]
    for key in random.sample(active_keys, int(len(active_keys) * 0.05)):
        accounts[key]["last_login"] = days_ago(random.randint(200, 500))
        planted.append(("dormant_account", f"{key[0]}|{key[1]}"))

    # Orphaned accounts: no matching HR record
    for n in range(1, 16):
        emp_id = f"X{n:03d}"
        app_id = random.choice(APPS)[0]
        add(emp_id, app_id, random.choice(["Read", "Write"]), days_ago(random.randint(30, 400)))
        planted.append(("orphaned_account", emp_id))

    # Excess privilege: non-IT staff with Admin on a high-criticality app
    non_it_active = [e["employee_id"] for e in employees
                     if e["status"] == "Active" and e["department"] != "IT"]
    for emp_id in random.sample(non_it_active, 12):
        app_id = random.choice(HIGH_APPS)
        add(emp_id, app_id, "Admin", days_ago(random.randint(0, 30)))
        planted.append(("excess_privilege", f"{emp_id}|{app_id}"))

    # --- Accounts table with IDs ---
    account_rows = []
    for n, acc in enumerate(accounts.values(), start=1):
        account_rows.append({"account_id": f"AC{n:05d}", **acc})

    # --- Review decisions ---
    review_rows = []
    for n, acc in enumerate(account_rows, start=1):
        status = random.choices(["Approved", "Revoked", "Pending"], [70, 10, 20])[0]
        review_rows.append({
            "review_id": f"R{n:05d}",
            "account_id": acc["account_id"],
            "reviewer": APP_OWNER[acc["app_id"]],
            "due_date": REVIEW_DUE,
            "decision": status,
            "decision_date": None if status == "Pending"
            else REVIEW_DUE - timedelta(days=random.randint(1, 20)),
        })

    return employees, accounts, account_rows, review_rows, planted


def main():
    OUT.mkdir(exist_ok=True)
    employees, _, account_rows, review_rows, planted = build()

    pd.DataFrame(employees).drop(columns=[]).to_csv(OUT / "employees.csv", index=False)
    pd.DataFrame(APPS, columns=["app_id", "app_name", "owner_team", "criticality"]).to_csv(
        OUT / "applications.csv", index=False)
    pd.DataFrame(account_rows).to_csv(OUT / "accounts.csv", index=False)
    pd.DataFrame(review_rows).to_csv(OUT / "reviews.csv", index=False)
    pd.DataFrame(planted, columns=["issue_type", "key"]).to_csv(
        OUT / "planted_issues.csv", index=False)

    print(f"employees: {len(employees)}")
    print(f"accounts:  {len(account_rows)}")
    print(f"reviews:   {len(review_rows)}")
    print(pd.DataFrame(planted, columns=["issue_type", "key"]).issue_type.value_counts())


if __name__ == "__main__":
    main()