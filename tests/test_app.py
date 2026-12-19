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


def test_logistics_capacity_scales_with_operating_hours():
    app = run_app_for_domain("Logistics & Delivery")

    # The selected per-vehicle capacity is based on an 8-hour operating day.
    # Halving operating hours should halve effective daily fleet capacity.
    app.slider[5].set_value(4)
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    values = metric_values(app)
    assert values["Per-vehicle capacity"] == "15 orders"
    assert values["Fleet capacity"] == "300 orders"
    assert values["Vehicles needed"] == "34"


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


def isolated_app(tmp_path) -> AppTest:
    """Run a copy of the app so file-persistence tests never touch repo data."""
    import shutil

    isolated_script = tmp_path / "app.py"
    shutil.copy2(APP_PATH, isolated_script)
    return AppTest.from_file(str(isolated_script), default_timeout=30)


def test_restored_inputs_accept_valid_values_for_active_domain(tmp_path):
    app = isolated_app(tmp_path)
    app.session_state["nexora_pending_inputs"] = {
        "traffic_demand": 80,
        "inventory_stock": 900,
    }
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    assert app.session_state["traffic_demand"] == 80
    # Inputs belonging to another domain must not be restored.
    assert "inventory_stock" not in app.session_state


def test_restored_inputs_reject_out_of_range_values(tmp_path):
    app = isolated_app(tmp_path)
    app.session_state["nexora_pending_inputs"] = {"traffic_demand": 101}
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    assert app.session_state["traffic_demand"] == 65


def test_invalid_scenario_file_is_preserved_and_saving_paused(tmp_path):
    import json

    app = isolated_app(tmp_path)
    scenario_file = tmp_path / "saved_scenarios.json"
    original_content = "{ this is not valid JSON"
    scenario_file.write_text(original_content, encoding="utf-8")

    app.run()
    assert not app.exception, [exception.message for exception in app.exception]
    app.text_input[0].set_value("Must not overwrite")
    next(button for button in app.button if "Save current scenario" in button.label).click()
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    assert scenario_file.read_text(encoding="utf-8") == original_content
    assert any("Local saving is paused" in item.value for item in app.error)

def test_malformed_scenario_record_is_preserved_and_saving_paused(tmp_path):
    import json

    app = isolated_app(tmp_path)
    scenario_file = tmp_path / "saved_scenarios.json"
    original_data = {
        "Traffic & Transportation::Existing": {
            "name": "Existing",
            "domain": "Traffic & Transportation",
            "saved_at": "2026-12-19 00:00",
            "inputs": {"traffic_demand": 65, "traffic_capacity": 75},
        },
        "broken": "not a scenario record",
    }
    original_content = json.dumps(original_data)
    scenario_file.write_text(original_content, encoding="utf-8")

    app.run()
    assert not app.exception, [exception.message for exception in app.exception]
    assert any("Valid scenarios remain available" in item.value for item in app.sidebar.warning)
    assert "Existing" in app.sidebar.selectbox[1].options

    app.text_input[0].set_value("Must not overwrite")
    next(button for button in app.button if "Save current scenario" in button.label).click()
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    assert scenario_file.read_text(encoding="utf-8") == original_content
    assert any("Local saving is paused" in item.value for item in app.error)

def test_saved_scenario_comparison_shows_calculated_outcomes(tmp_path):
    import json

    app = isolated_app(tmp_path)
    scenario_file = tmp_path / "saved_scenarios.json"
    scenario_file.write_text(json.dumps({
        "Traffic & Transportation::Baseline": {
            "name": "Baseline",
            "domain": "Traffic & Transportation",
            "inputs": {"traffic_demand": 60, "traffic_capacity": 80},
        },
        "Traffic & Transportation::Peak": {
            "name": "Peak",
            "domain": "Traffic & Transportation",
            "inputs": {"traffic_demand": 90, "traffic_capacity": 75},
        },
    }), encoding="utf-8")

    app.run()
    assert not app.exception, [exception.message for exception in app.exception]
    assert len(app.dataframe) >= 2
    outcomes = app.dataframe[-1].value
    assert "Calculated outcome" in outcomes.columns
    utilization = outcomes[outcomes["Calculated outcome"] == "Capacity utilization (%)"].iloc[0]
    assert utilization["Scenario A"] == 75
    assert utilization["Scenario B"] == 120
    assert utilization["Change (B − A)"] == 45
    overload = outcomes[outcomes["Calculated outcome"] == "Over-capacity gap (percentage points)"].iloc[0]
    assert overload["Scenario A"] == 0
    assert overload["Scenario B"] == 15



def test_emergency_response_time_target_is_compared_without_prediction():
    app = run_app_for_domain("Emergency Planning")

    assert any("meets the selected target" in item.value for item in app.success)
    assert app.session_state["em_response_time"] == 25
    assert app.session_state["em_response_target"] == 30

    target_slider = next(item for item in app.slider if item.label == "Response-time target (minutes)")
    target_slider.set_value(20)
    app.run()

    assert not app.exception, [exception.message for exception in app.exception]
    assert any("5 minute(s) above the selected target" in item.value for item in app.warning)
