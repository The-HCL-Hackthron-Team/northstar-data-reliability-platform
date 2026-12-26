import json, random, pathlib
from datetime import date, timedelta
import pandas as pd

RAW = pathlib.Path("data/raw")

def amount(df):
    return (df.quantity * df.unit_price * (1 - df.discount)).round(2)

def orders(n, start_id, first_day, days):
    rows = []
    for i in range(n):
        rows.append(dict(order_id=f"O{start_id+i:05d}", customer_id=f"C{random.randint(1,200):03d}",
            product_id=f"P{random.randint(1,50):03d}",
            order_date=str(first_day + timedelta(days=i % days)),
            quantity=random.randint(1,5), unit_price=random.randint(100,2000),
            discount=random.choice([0, 0.05, 0.1]), source_system=random.choice(["web","app","store"])))
    return pd.DataFrame(rows)

def main():
    random.seed(42)
    RAW.mkdir(parents=True, exist_ok=True)
    base = orders(500, 1, date(2026,12,25), 1)
    base.to_csv(RAW/"orders_batch.csv", index=False)

    # INC-03: 10 missing, 5 failed, 6 wrong amount, 4 duplicate
    pay = pd.DataFrame(dict(payment_id=[f"PAY{i:05d}" for i in range(500)], order_id=base.order_id,
        amount=amount(base), payment_status="SUCCESS", payment_time="2026-12-25 10:00:00"))
    pay.loc[10:14, "payment_status"] = "FAILED"
    pay.loc[15:20, "amount"] += 100
    dup = pay.loc[21:24].copy()
    dup["payment_id"] = [f"PAYD{i}" for i in range(4)]
    pd.concat([pay.drop(range(10)), dup]).to_csv(RAW/"payments_batch.csv", index=False)

    # INC-04: renamed column and changed type
    drift = base.head(100).rename(columns={"unit_price": "price"})
    drift["quantity"] = drift.quantity.astype(str) + " units"
    drift.to_csv(RAW/"orders_batch_drift.csv", index=False)

    # INC-05: 25 late rows mixed with 75 on-time rows
    late = pd.concat([orders(75, 1001, date(2026,12,25), 1), orders(25, 2001, date(2026,12,20), 3)])
    late.to_csv(RAW/"orders_batch_late.csv", index=False)

    # INC-06: 15 bad dates, 10 unknown products, 15 negative quantities = 8 percent
    dq = orders(500, 3001, date(2026,12,25), 1)
    dq.loc[0:14, "order_date"] = "2026-13-45"
    dq.loc[15:24, "product_id"] = "P999"
    dq.loc[25:39, "quantity"] = -1
    dq.to_csv(RAW/"orders_batch_dq.csv", index=False)

    pd.DataFrame(dict(product_id=[f"P{i:03d}" for i in range(1,51)], snapshot_date="2026-12-25",
        available_quantity=[random.randint(0,500) for _ in range(50)], warehouse_id="W1")
        ).to_csv(RAW/"inventory_snapshot.csv", index=False)

    names = ["partial_load","duplicate_retry","payment_recon","schema_drift","late_data","dq_breach"]
    status = ["FAILED","SUCCESS","WARNING","FAILED","WARNING","SUCCESS"]
    src = [500,500,500,100,100,500]
    loaded = [320,1000,500,0,75,500]
    stage = ["load","load","reconcile","ingest","incremental","validate"]
    code = ["E_LOAD_TIMEOUT","W_RETRY","W_RECON","E_SCHEMA","W_WATERMARK","W_DQ"]
    msg = ["Connection lost after 320 of 500 rows committed","Timeout: batch B-1225 retried and committed again",
        "Paid order totals differ from payment totals","Column unit_price not found in source",
        "Event dates older than watermark 2026-12-24","Failed rows above threshold, job still marked success"]
    runs, tasks, logs, dqr = [], [], [], []
    for i in range(6):
        rid = f"RUN00{i+1}"
        proc = 0 if i == 3 else src[i]
        runs.append(dict(run_id=rid, pipeline_name=names[i], start_time=f"2026-12-25 0{i+1}:00:00",
            end_time=f"2026-12-25 0{i+1}:05:00", status=status[i], source_count=src[i],
            processed_count=proc, rejected_count=0, loaded_count=loaded[i]))
        tasks.append(dict(run_id=rid, task_id=f"{rid}-T1", task_name=stage[i],
            task_status="FAILED" if status[i]=="FAILED" else "SUCCESS",
            duration_seconds=300, rows_read=src[i], rows_written=loaded[i]))
        logs.append(dict(timestamp=f"2026-12-25 0{i+1}:04:00", run_id=rid, stage=stage[i],
            severity="ERROR" if status[i]=="FAILED" else "WARN", error_code=code[i], message=msg[i]))
    dqr.append(dict(run_id="RUN006", rule_name="valid_order_rows", checked_count=500, failed_count=40, status="FAIL"))
    for name, rows in [("pipeline_runs",runs),("pipeline_tasks",tasks),("pipeline_logs",logs),("data_quality_results",dqr)]:
        pd.DataFrame(rows).to_csv(RAW/f"{name}.csv", index=False)

    json.dump({"source_paths": "data/raw", "watermark": "2026-12-24", "quarantine_threshold": 0.02,
        "stop_threshold": 0.10, "retry_limit": 2,
        "allowed_recovery_operations": ["staging_replay","dedupe_staging","backfill_temp","quarantine_rows","map_columns"]},
        open(RAW/"pipeline_config.json","w"), indent=2)
    json.dump({"columns": {"order_id":"str","customer_id":"str","product_id":"str","order_date":"str",
        "quantity":"int","unit_price":"int","discount":"float","source_system":"str"},
        "aliases": {"price":"unit_price"}}, open(RAW/"schema_contract.json","w"), indent=2)
    print("Data created in", RAW)

if __name__ == "__main__":
    main()
