from pathlib import Path

import pandas as pd

AS_OF = pd.Timestamp(2026, 11, 30)
VALID_ROLES = {"Read", "Write", "Admin"}
VALID_STATUS = {"Active", "Disabled"}
SOURCE_B_COLUMNS = {
    "User ID": "employee_id",
    "Application": "app_id",
    "Access Level": "role",
    "Last Logon": "last_login",
    "Account Status": "status",
}


def load_sources(raw_dir) -> pd.DataFrame:
    """Read both exports and give them the same columns and date type."""
    raw = Path(raw_dir)
    read = dict(dtype=str, keep_default_na=False)

    a = pd.read_csv(raw / "access_source_a.csv", **read)
    a["source"] = "A"
    a["last_login"] = pd.to_datetime(a["last_login"], format="%Y-%m-%d", errors="coerce")

    b = pd.read_csv(raw / "access_source_b.csv", **read).rename(columns=SOURCE_B_COLUMNS)
    b["source"] = "B"
    b["last_login"] = pd.to_datetime(b["last_login"], format="%d/%m/%Y", errors="coerce")

    return pd.concat([a, b], ignore_index=True)


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Fix formatting problems: spaces, capitalization."""
    df = df.copy()
    for col in ["employee_id", "app_id", "role", "status"]:
        df[col] = df[col].str.strip()
    df["employee_id"] = df["employee_id"].str.upper()
    df["app_id"] = df["app_id"].str.upper()
    df["role"] = df["role"].str.title()
    df["status"] = df["status"].str.title()
    return df


def find_rejections(df: pd.DataFrame) -> pd.Series:
    """Give each row a rejection reason, or an empty string if it is valid."""
    reason = pd.Series("", index=df.index, dtype=object)

    def mark(mask, text):
        reason[mask & (reason == "")] = text

    mark(df["employee_id"] == "", "missing_employee_id")
    mark(df["last_login"].isna() | (df["last_login"] > AS_OF), "invalid_date")
    mark(~df["role"].isin(VALID_ROLES), "invalid_role")
    mark(~df["status"].isin(VALID_STATUS), "invalid_status")
    return reason


def clean(df: pd.DataFrame):
    """Return (clean_rows, rejected_rows)."""
    df = normalize(df)
    df["reject_reason"] = find_rejections(df)

    rejected = df[df["reject_reason"] != ""]
    valid = df[df["reject_reason"] == ""]

    is_duplicate = valid.duplicated(["employee_id", "app_id"], keep="first")
    duplicates = valid[is_duplicate].copy()
    duplicates["reject_reason"] = "duplicate_row"
    good = valid[~is_duplicate].drop(columns="reject_reason")

    rejected = pd.concat([rejected, duplicates])
    rejected["key"] = rejected["employee_id"] + "|" + rejected["app_id"]
    rejected = rejected.sort_values(["reject_reason", "key", "source"]).reset_index(drop=True)
    good = good.sort_values(["employee_id", "app_id"]).reset_index(drop=True)
    return good, rejected


def run(raw_dir="raw", out_dir="output") -> dict:
    """Run the whole pipeline. Running it twice gives identical files."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    combined = load_sources(raw_dir)
    good, rejected = clean(combined)

    good.to_csv(out / "clean_accounts.csv", index=False, date_format="%Y-%m-%d")
    rejected.to_csv(out / "rejected_rows.csv", index=False, date_format="%Y-%m-%d")

    return {
        "rows_in": len(combined),
        "clean_rows": len(good),
        "rejected_rows": len(rejected),
        "by_reason": rejected["reject_reason"].value_counts().to_dict(),
    }


if __name__ == "__main__":
    summary = run()
    print(f"rows in:       {summary['rows_in']}")
    print(f"clean rows:    {summary['clean_rows']}")
    print(f"rejected rows: {summary['rejected_rows']}")
    for reason, count in sorted(summary["by_reason"].items()):
        print(f"  {reason}: {count}")