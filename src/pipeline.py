import json, pathlib, sqlite3
import pandas as pd

RAW = pathlib.Path("data/raw")
DB = pathlib.Path("work/target.db")

def read(name):
    return pd.read_csv(RAW/f"{name}.csv")

def config(name="pipeline_config"):
    return json.load(open(RAW/f"{name}.json"))

def connect():
    DB.parent.mkdir(exist_ok=True)
    return sqlite3.connect(DB)

def load_batch(con, table, df, batch_id):
    """Idempotent load: skip a seen batch and any order_id already in the table."""
    con.execute("CREATE TABLE IF NOT EXISTS processed_batches(tbl TEXT, batch_id TEXT, PRIMARY KEY(tbl, batch_id))")
    if con.execute("SELECT 1 FROM processed_batches WHERE tbl=? AND batch_id=?", (table, batch_id)).fetchone():
        return 0
    exists = con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone()
    if exists:
        seen = {r[0] for r in con.execute(f"SELECT order_id FROM {table}")}
        df = df[~df.order_id.isin(seen)]
    df = df.drop_duplicates("order_id")
    df.to_sql(table, con, if_exists="append", index=False)
    con.execute("INSERT INTO processed_batches VALUES (?,?)", (table, batch_id))
    con.commit()
    return len(df)

def seed_target():
    """Build the broken starting state of the target."""
    DB.unlink(missing_ok=True)
    con = connect()
    base = read("orders_batch")
    base.head(320).to_sql("tgt_inc01", con, index=False)
    pd.concat([base, base]).to_sql("tgt_inc02", con, index=False)
    con.commit()
    con.close()

def run_view():
    runs, tasks, logs = read("pipeline_runs"), read("pipeline_tasks"), read("pipeline_logs")
    v = runs.merge(tasks[["run_id","task_name","task_status","rows_read","rows_written"]], on="run_id")
    v = v.merge(logs[["run_id","error_code"]], on="run_id")
    v["duration_s"] = (pd.to_datetime(v.end_time) - pd.to_datetime(v.start_time)).dt.total_seconds()
    v["count_mismatch"] = v.source_count != v.loaded_count
    return v

if __name__ == "__main__":
    seed_target()
    print(run_view().to_string(index=False))
