from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def run_app_for_domain(domain: str) -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=30)
    app.run()
    assert not app.exception, [exception.message for exception in app.exception]

    # The first sidebar selectbox chooses the simulation domain.
    app.sidebar.selectbox[0].set_value(domain)
    app.run()
    assert not app.exception, [exception.message for exception in app.exception]
    return app


def metric_values(app: AppTest) -> dict[str, str]:
    return {metric.label: metric.value for metric in app.metric}


def test_traffic_default_calculation():
    app = run_app_for_domain("Traffic & Transportation")
    values = metric_values(app)

    assert values["Traffic demand"] == "65%"
    assert values["Road capacity"] == "75%"
    assert values["Capacity utilization"] == "87%"


def test_inventory_default_calculation():
    app = run_app_for_domain("Business & Inventory")
    values = metric_values(app)

    assert values["Available stock"] == "400"
    assert values["Expected demand"] == "550"
    assert values["Demand fill rate"] == "73%"
    assert values["Shortage"] == "150 units"


def test_logistics_default_calculation():
    app = run_app_for_domain("Logistics & Delivery")
    values = metric_values(app)

    assert values["Fleet capacity"] == "600 orders"
    assert values["Fleet utilization"] == "83%"
    assert values["Vehicles needed"] == "17"
    assert values["Estimated daily cost"] == "₹180,000"


def test_energy_default_calculation():
    app = run_app_for_domain("Energy Management")
    values = metric_values(app)

    assert values["Adjusted demand"] == "10,800 kWh"
    assert values["Supply gap"] == "0 kWh"
    assert values["Renewable contribution"] == "4,900 kWh"
    assert values["Estimated grid cost"] == "₹47,200"


def test_emergency_default_calculation():
    app = run_app_for_domain("Emergency Planning")
    values = metric_values(app)

    assert values["Incident demand"] == "80"
    assert values["Team capacity"] == "75"
    assert values["Team coverage"] == "94%"
    assert values["Resource coverage"] == "100%"
    assert any("Capacity gap: 5 incident(s)" in item.value for item in app.warning)


def test_emergency_capacity_boundary():
    app = run_app_for_domain("Emergency Planning")

    # Five teams handling ten incidents each exactly cover 50 incidents.
    app.slider[0].set_value(50)
    app.slider[1].set_value(5)
    app.slider[2].set_value(10)
    app.run()
    assert not any("Capacity gap:" in item.value for item in app.warning)

    # One additional incident must be reported as uncovered.
    app.slider[0].set_value(51)
    app.run()
    assert any("Capacity gap: 1 incident(s)" in item.value for item in app.warning)
