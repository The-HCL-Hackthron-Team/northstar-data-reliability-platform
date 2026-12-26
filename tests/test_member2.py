
from src import generate_data, pipeline, rules, ai


def setup_module():
    generate_data.main()
    pipeline.seed_target()


def test_incident_counts():
    got = {
        incident["incident_id"]: incident["affected"]
        for incident in rules.detect_all()
    }

    assert got == {
        "INC-01": 180,
        "INC-02": 500,
        "INC-03": 25,
        "INC-04": 100,
        "INC-05": 25,
        "INC-06": 40
    }


def test_schema_and_payment_variance():
    assert "price" in rules.drift()[2]

    missing, duplicate, wrong, variance = rules.payment_details()

    assert (len(missing), len(duplicate), len(wrong)) == (15, 4, 6)


def test_without_ai(monkeypatch):
    monkeypatch.setenv("AI_DISABLED", "1")

    incident = rules.detect_all()[0]
    result = ai.diagnose(incident)

    assert result["mode"].startswith("FALLBACK")
    assert result["gate"]["delete_target_rows"].startswith("REJECTED")
