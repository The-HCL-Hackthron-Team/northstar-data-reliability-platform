# Member 1 Contribution Report

Name:
Role: Data and Pipeline Engineer

## Files owned
- src/generate_data.py
- src/pipeline.py
- tests/test_member1.py

## What I built
- Synthetic data with a fixed seed, covering all six incidents
- Pipeline run view with duration and count mismatch
- Idempotent batch loading using a batch registry and order_id check
- Broken target tables for the partial load and duplicate batch incidents

## One problem I solved
Write this yourself.

## Commit links
Add after pushing.

## Run output
```
run_id   pipeline_name          start_time            end_time  status  source_count  processed_count  rejected_count  loaded_count   task_name task_status  rows_read  rows_written     error_code  duration_s  count_mismatch
RUN001    partial_load 2026-12-25 01:00:00 2026-12-25 01:05:00  FAILED           500              500               0           320        load      FAILED        500           320 E_LOAD_TIMEOUT       300.0            True
RUN002 duplicate_retry 2026-12-25 02:00:00 2026-12-25 02:05:00 SUCCESS           500              500               0          1000        load     SUCCESS        500          1000        W_RETRY       300.0            True
RUN003   payment_recon 2026-12-25 03:00:00 2026-12-25 03:05:00 WARNING           500              500               0           500   reconcile     SUCCESS        500           500        W_RECON       300.0           False
RUN004    schema_drift 2026-12-25 04:00:00 2026-12-25 04:05:00  FAILED           100                0               0             0      ingest      FAILED        100             0       E_SCHEMA       300.0            True
RUN005       late_data 2026-12-25 05:00:00 2026-12-25 05:05:00 WARNING           100              100               0            75 incremental     SUCCESS        100            75    W_WATERMARK       300.0            True
RUN006       dq_breach 2026-12-25 06:00:00 2026-12-25 06:05:00 SUCCESS           500              500               0           500    validate     SUCCESS        500           500           W_DQ       300.0           False

.                                                                        [100%]
1 passed in 0.33s
```
