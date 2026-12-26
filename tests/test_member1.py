from src import generate_data, pipeline

def test_replay_adds_nothing():
    generate_data.main(); pipeline.seed_target()
    con = pipeline.connect(); df = pipeline.read("orders_batch")
    assert pipeline.load_batch(con, "t", df, "B1") == 500
    assert pipeline.load_batch(con, "t", df, "B1") == 0
    assert pipeline.load_batch(con, "t", df, "B2") == 0
