import pytest

from src import generate_data, pipeline, recovery


def setup_module():
    generate_data.main()
    pipeline.seed_target()


@pytest.mark.parametrize(
    "iid",
    ["INC-01", "INC-02", "INC-04", "INC-05", "INC-06"],
)
def test_recovery(iid):
    assert recovery.simulate(iid, "tester")["status"] == "RESOLVED"


def test_needs_approval():
    with pytest.raises(PermissionError):
        recovery.simulate("INC-01", "")


def test_payments_manual():
    with pytest.raises(PermissionError):
        recovery.simulate("INC-03", "tester")
