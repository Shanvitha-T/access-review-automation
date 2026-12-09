# Access Review Automation

![CI](https://github.com/Shanvitha-T/access-review-automation/actions/workflows/ci.yml/badge.svg)

A repeatable Python pipeline that receives access exports from two systems, validates and cleans them, reconciles them against an HR list, and produces an exceptions report plus a follow-up file for each application owner.

> All data is synthetic. No real employee, company, or system data is used.

## How it works

```
raw exports (2 systems) → validate and clean → reconcile with HR list → exceptions + follow-ups per owner
```

| Step | File | What it does |
|---|---|---|
| 1. Create messy exports | `make_raw_exports.py` | Builds two exports with different column names and date formats, plus planted defects |
| 2. Validate and clean | `pipeline.py` | Standardizes columns, fixes capitalization and spacing, rejects invalid rows with a reason, removes duplicates |
| 3. Reconcile | `reconcile.py` | Compares clean accounts with the HR list and finds four kinds of exception |
| 4. Follow-ups | `reconcile.py` | Writes one file per application owner team |

## Data quality checks

Rows are rejected, with the reason recorded in `output/rejected_rows.csv`, when they have:

| Defect | Planted | Caught |
|---|---|---|
| Duplicate account rows | 10 | 10 |
| Missing employee ID | 5 | 5 |
| Unreadable or future login date | 5 | 5 |
| Invalid role | 4 | 4 |

Formatting problems such as extra spaces, mixed capitalization, and a different date format are fixed, not rejected. 1,458 rows come in, and 1,434 clean rows and 24 rejected rows come out.

## Exceptions found

| Exception | Rule | Count |
|---|---|---|
| Terminated with access | Active account owned by a terminated employee | 70 accounts (20 people) |
| Dormant account | Active account of a current employee, no login for 200+ days | 66 |
| Orphaned account | No matching HR record | 15 |
| Excess privilege | Admin role outside IT on a high-criticality application | 12 |

The counts match the Power BI dashboard in [access-review-dashboard](https://github.com/Shanvitha-T/access-review-dashboard).

## Reliability

- **Repeatable:** running the pipeline twice produces byte-identical output files (tested).
- **Independent verification:** tests compare the pipeline's exceptions with a separate calculation on the original data, account by account.
- **Nothing hidden:** rejected rows are kept with a reason, as evidence of what was excluded.
- **CI:** GitHub Actions runs all 16 tests on every push.

## Run it

```
pip install -r requirements.txt
python make_raw_exports.py
python pipeline.py
python reconcile.py
python -m pytest
```

Outputs are written to `output/`: `clean_accounts.csv`, `rejected_rows.csv`, `exceptions.csv`, and `followups/` (one CSV per owner team).

## Tools

Python, pandas, pytest, GitHub Actions.

## What I learned

- Combining exports with different schemas and date formats into one standard shape.
- Separating rows that can be fixed from rows that must be rejected, and keeping an audit trail of rejections.
- Making a pipeline idempotent and proving it with a test.
- Checking a pipeline against an independent calculation, and against a dashboard, to catch logic errors.