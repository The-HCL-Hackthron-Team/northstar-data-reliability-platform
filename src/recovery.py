import json
import pathlib
from datetime import datetime

import pandas as pd

from src import rules
from src.pipeline import read, config, connect, load_batch


AUDIT = pathlib.Path("work/audit.jsonl")


PLANS = {
    "INC-01": [
        ("Check partial batch", "Target readable", "Missing ids listed", "None, read only", "Not needed"),
        ("Replay full batch into staging", "Source file unchanged, approval", "500 unique rows",
         "Duplicate load", "Drop rec_inc01"),
    ],
    "INC-02": [
        ("Count duplicate order_id", "Target readable", "500 extras found", "None", "Not needed"),
        ("Deduplicate into staging", "Key order_id agreed, approval", "500 unique rows",
         "Wrong row kept", "Drop rec_inc02"),
    ],
    "INC-03": [
        ("List unpaid, duplicate, mismatched ids", "Both files present", "Exception report",
         "None", "Not needed"),
        ("Finance confirms each exception", "Report shared", "Corrections from source",
         "Money error", "Keep dashboard flagged"),
    ],
    "INC-04": [
        ("Compare columns with contract", "Contract stored", "Difference report", "None", "Not needed"),
        ("Map alias and cast into staging", "Mapping approved", "Contract satisfied",
         "Wrong mapping", "Drop rec_inc04"),
    ],
    "INC-05": [
        ("List rows behind watermark", "Watermark known", "25 rows", "None", "Not needed"),
        ("Backfill only those rows", "Approval", "Rows present once", "Double count", "Drop rec_inc05"),
    ],
    "INC-06": [
        ("Apply quality rules", "Threshold configured", "Decision made", "None", "Not needed"),
        ("Quarantine bad rows", "Approval", "460 clean, 40 held",
         "Valid row held", "Drop rec_inc06 tables"),
    ],
}


def build(iid, con):
    """Write recovery output to rec_ tables; source and tgt_ tables remain unchanged."""
    name = "rec_" + iid.lower().replace("-", "")
    con.execute(f"DROP TABLE IF EXISTS {name}")
    con.execute(
        "CREATE TABLE IF NOT EXISTS processed_batches"
        "(tbl TEXT, batch_id TEXT, PRIMARY KEY(tbl, batch_id))"
    )
    con.execute("DELETE FROM processed_batches WHERE tbl=?", (name,))

    if iid == "INC-01":
        df = read("orders_batch")
        load_batch(con, name, df, "B-1225")
        load_batch(con, name, df, "B-1225")
    elif iid == "INC-02":
        load_batch(con, name, rules.table("tgt_inc02"), "B-1225")
    elif iid == "INC-04":
        df = read("orders_batch_drift").rename(columns=config("schema_contract")["aliases"])
        df["quantity"] = df.quantity.str.extract(r"(-?\d+)")[0].astype(int)
        df.to_sql(name, con, index=False)
    elif iid == "INC-05":
        df = read("orders_batch_late")
        load_batch(
            con,
            name,
            df[df.order_date <= config()["watermark"]],
            "BACKFILL-1220",
        )
    elif iid == "INC-06":
        df = read("orders_batch_dq")
        mask = rules.bad_mask(df)
        df[~mask].to_sql(name, con, index=False)
        df[mask].to_sql(name + "_quarantine", con, if_exists="replace", index=False)

    con.commit()
    return pd.read_sql(f"SELECT * FROM {name}", con)


def simulate(iid, approver):
    if not approver or not approver.strip():
        raise PermissionError("Human approval is required")

    check = rules.RULES[iid][5]
    operation = rules.RULES[iid][6]
    if operation not in config()["allowed_recovery_operations"]:
        raise PermissionError("Operation not allowed, handle manually")

    before = check()[0]
    con = connect()
    result = build(iid, con)
    after = check(result)[0]
    con.close()

    if after == 0:
        status = "RESOLVED"
    elif after < before:
        status = "PARTIAL"
    else:
        status = "OPEN"

    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "approver": approver,
        "incident": iid,
        "action": operation,
        "input_batch": rules.RULES[iid][0],
        "before": int(before),
        "after": int(after),
        "status": status,
    }
    AUDIT.parent.mkdir(exist_ok=True)
    with AUDIT.open("a", encoding="utf-8") as audit_file:
        audit_file.write(json.dumps(record) + "\n")

    return record
