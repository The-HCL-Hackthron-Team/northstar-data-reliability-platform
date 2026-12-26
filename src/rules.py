
import pandas as pd

from src.pipeline import read, config, connect
from src.generate_data import amount


def table(name):
    con = connect()
    try:
        return pd.read_sql(f"SELECT * FROM {name}", con)
    finally:
        con.close()


# INC-01: Detect partially loaded orders
def partial_load(target=None):
    source = read("orders_batch")
    target = table("tgt_inc01") if target is None else target

    missing = source[~source.order_id.isin(target.order_id)]

    return len(missing), amount(missing).sum(), (
        f"source {len(source)}, target {len(target)}, missing {len(missing)}"
    )


# INC-02: Detect duplicate orders
def duplicates(target=None):
    target = table("tgt_inc02") if target is None else target
    duplicate_rows = target[target.duplicated("order_id")]

    return len(duplicate_rows), amount(duplicate_rows).sum(), (
        f"{len(duplicate_rows)} extra rows on order_id"
    )


# INC-03: Payment reconciliation
def payment_details():
    orders = read("orders_batch")
    payments = read("payments_batch")

    successful = payments[payments.payment_status == "SUCCESS"]
    duplicate = successful[successful.duplicated("order_id")]

    merged = orders.assign(
        order_amount=amount(orders)
    ).merge(
        successful.drop_duplicates("order_id"),
        on="order_id",
        how="left"
    )

    missing = merged[merged.payment_id.isna()]

    wrong = merged[
        merged.payment_id.notna()
        & ((merged.amount - merged.order_amount).abs() > 0.01)
    ]

    variance = round(
        successful.amount.sum() - merged.order_amount.sum(), 2
    )

    return missing, duplicate, wrong, variance


def payments(_=None):
    missing, duplicate, wrong, variance = payment_details()

    count = len(missing) + len(duplicate) + len(wrong)

    return count, abs(variance), (
        f"unpaid {len(missing)}, duplicate {len(duplicate)}, "
        f"mismatched {len(wrong)}, net variance {variance}"
    )


# INC-04: Detect schema drift
def drift(df=None):
    contract = config("schema_contract")["columns"]
    df = read("orders_batch_drift") if df is None else df

    removed = sorted(set(contract) - set(df.columns))
    added = sorted(set(df.columns) - set(contract))

    typed = [
        col for col, expected in contract.items()
        if col in df
        and expected == "int"
        and not pd.api.types.is_integer_dtype(df[col])
    ]

    bad = len(df) if removed or added or typed else 0

    return bad, 0.0, (
        f"removed {removed}, added {added}, type changed {typed}"
    )


# INC-05: Detect late-arriving data
def late(target=None):
    df = read("orders_batch_late")

    rows = df[df.order_date <= config()["watermark"]]

    if target is not None:
        rows = rows[~rows.order_id.isin(target.order_id)]

    return len(rows), amount(rows).sum(), (
        f"{len(rows)} rows at or before watermark not loaded"
    )


# INC-06: Detect data-quality issues
def bad_mask(df):
    products = read("inventory_snapshot").product_id

    return (
        pd.to_datetime(
            df.order_date,
            format="%Y-%m-%d",
            errors="coerce"
        ).isna()
        | ~df.product_id.isin(products)
        | (df.quantity < 0)
    )


def quality(df=None):
    df = read("orders_batch_dq") if df is None else df
    bad = df[bad_mask(df)]

    rate = len(bad) / len(df) if len(df) else 0
    c = config()

    decision = (
        "STOP" if rate > c["stop_threshold"]
        else "QUARANTINE" if rate > c["quarantine_threshold"]
        else "ACCEPT"
    )

    return len(bad), amount(bad[bad.quantity > 0]).sum(), (
        f"failed rate {rate:.1%}, decision {decision}"
    )


# Incident definitions
RULES = {
    "INC-01": (
        "RUN001", "load", "Critical", 10,
        "Partial pipeline load", partial_load,
        "staging_replay", "FAILED run with missing rows"
    ),
    "INC-02": (
        "RUN002", "load", "Critical", 10,
        "Duplicate batch after retry", duplicates,
        "dedupe_staging", "Duplicate order_id inflates revenue"
    ),
    "INC-03": (
        "RUN003", "reconcile", "High", 9,
        "Payment reconciliation mismatch", payments,
        None, "Money does not reconcile"
    ),
    "INC-04": (
        "RUN004", "ingest", "High", 8,
        "Schema drift", drift,
        "map_columns", "Ingestion blocked by contract break"
    ),
    "INC-05": (
        "RUN005", "incremental", "Medium", 6,
        "Late-arriving data", late,
        "backfill_temp", "Recoverable delayed records"
    ),
    "INC-06": (
        "RUN006", "validate", "High", 8,
        "Data-quality threshold breach", quality,
        "quarantine_rows", "Bad rows above threshold"
    )
}

WEIGHT = {
    "Critical": 40,
    "High": 30,
    "Medium": 20,
    "Low": 10
}


def score(severity, count, money, criticality):
    return round(
        WEIGHT[severity]
        + min(count / 500, 1) * 30
        + min(money / 500000, 1) * 20
        + criticality,
        1
    )


def detect_all():
    logs = read("pipeline_logs")
    incidents = []

    for incident_id, (
        run, stage, severity, criticality,
        title, check, operation, rule
    ) in RULES.items():

        count, money, evidence = check()

        if not count:
            continue

        line = logs[logs.run_id == run].iloc[0]

        incidents.append({
            "incident_id": incident_id,
            "run_id": run,
            "stage": stage,
            "severity": severity,
            "title": title,
            "rule": rule,
            "affected": int(count),
            "amount": round(float(money), 2),
            "operation": operation,
            "evidence": [
                {"ref": "CHECK", "text": evidence},
                {
                    "ref": "LOG",
                    "text": f"{line.error_code}: {line.message}"
                }
            ],
            "score": score(severity, count, money, criticality)
        })

    return sorted(incidents, key=lambda x: -x["score"])
