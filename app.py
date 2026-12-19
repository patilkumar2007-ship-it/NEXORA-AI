import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime

from tomtom_traffic import TomTomTrafficError

st.set_page_config(page_title="NEXORA AI", page_icon="🌐", layout="wide")

st.markdown("""
<style>
.block-container {max-width: 1250px; padding-top: 1.5rem;}
.hero {padding: 24px; border-radius: 16px; background: linear-gradient(120deg,#14213d,#31558a); color: white;}
.hero h1 {font-size: 40px; margin: 0;}
.hero p {color: #e5efff; margin: 5px 0 0 0;}
div[data-testid="stMetric"] {background: rgba(128,128,128,.08); padding: 12px; border-radius: 12px;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>NEXORA AI</h1><p>Simulate. Predict. Optimize.</p><p>Multi-Domain Scenario Simulation Platform</p></div>', unsafe_allow_html=True)

st.sidebar.title("🌐 NEXORA AI")
st.sidebar.caption("Simulation Control Center")
domain = st.sidebar.selectbox("Select simulation", [
    "Traffic & Transportation",
    "Business & Inventory",
    "Logistics & Delivery",
    "Energy Management",
    "Emergency Planning"
])
st.sidebar.divider()
st.sidebar.caption("Prototype v0.6")

# Validate restored values before assigning them to widget state.
# Only known integer inputs within the sliders' ranges/steps are accepted.
INPUT_RULES = {
    "traffic_demand": (10, 100, 1), "traffic_capacity": (10, 120, 1),
    "inventory_stock": (0, 5000, 1), "inventory_demand": (0, 5000, 1),
    "log_orders": (1, 3000, 25), "log_vehicles": (1, 150, 1),
    "log_capacity": (1, 150, 1), "log_distance": (1, 150, 1),
    "log_cost": (1, 150, 1), "log_hours": (1, 24, 1),
    "energy_demand": (100, 100000, 100), "energy_supply": (100, 100000, 100),
    "energy_renewable": (0, 100, 1), "energy_reduction": (0, 60, 1),
    "energy_tariff": (1, 50, 1), "em_incidents": (1, 1000, 1),
    "em_teams": (1, 200, 1), "em_team_capacity": (1, 50, 1),
    "em_response_time": (1, 180, 1), "em_response_target": (1, 180, 1), "em_resources": (1, 10000, 1),
    "em_resources_each": (1, 50, 1),
}

DOMAIN_INPUT_KEYS = {
    "Traffic & Transportation": ["traffic_demand", "traffic_capacity"],
    "Business & Inventory": ["inventory_stock", "inventory_demand"],
    "Logistics & Delivery": ["log_orders", "log_vehicles", "log_capacity", "log_distance", "log_cost", "log_hours"],
    "Energy Management": ["energy_demand", "energy_supply", "energy_renewable", "energy_reduction", "energy_tariff"],
    "Emergency Planning": ["em_incidents", "em_teams", "em_team_capacity", "em_response_time", "em_response_target", "em_resources", "em_resources_each"],
}

# Apply only inputs belonging to the currently selected domain, before widgets exist.
pending_inputs = st.session_state.pop("nexora_pending_inputs", None)
if isinstance(pending_inputs, dict):
    for input_key, input_value in pending_inputs.items():
        rule = INPUT_RULES.get(input_key)
        if input_key in DOMAIN_INPUT_KEYS[domain] and rule and type(input_value) is int:
            minimum, maximum, step = rule[:3]
            if minimum <= input_value <= maximum and (input_value - minimum) % step == 0:
                st.session_state[input_key] = input_value

st.title(domain)
st.write("Change the inputs to explore a scenario. Results are illustrative planning estimates, not live operational predictions.")

def metrics(items):
    cols = st.columns(len(items))
    for col, (label, value, help_text) in zip(cols, items):
        col.metric(label, value, help=help_text)

def bar_chart(labels, values, title, y_title):
    frame = pd.DataFrame({"Category": labels, "Value": values})
    fig = px.bar(frame, x="Category", y="Value", color="Category", title=title)
    fig.update_layout(showlegend=False, yaxis_title=y_title, xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

def comparison_table(rows):
    st.subheader("Scenario breakdown")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

if domain == "Traffic & Transportation":
    st.subheader("🚦 Traffic capacity planner")
    a, b = st.columns(2)
    demand = a.slider("Traffic demand (%)", 10, 100, 65, key="traffic_demand")
    capacity = b.slider("Road capacity (%)", 10, 120, 75, key="traffic_capacity")
    utilization = round(demand / capacity * 100) if capacity else 0
    gap = max(0, demand - capacity)
    metrics([("Traffic demand", f"{demand}%","Selected demand"),("Road capacity",f"{capacity}%","Available capacity"),("Capacity utilization",f"{utilization}%","Demand divided by capacity")])
    bar_chart(["Demand","Capacity"],[demand,capacity],"Traffic demand vs road capacity","Percent")
    comparison_table([{"Metric":"Demand (%)","Selected scenario":demand},{"Metric":"Capacity (%)","Selected scenario":capacity},{"Metric":"Overload (percentage points)","Selected scenario":gap}])
    if gap: st.error(f"Over capacity by {gap} percentage points. Consider traffic diversion or capacity improvements.")
    else: st.success("Demand is within the selected road capacity.")

    st.divider()
    st.subheader("🌐 City-wide live traffic — Kolhapur")
    st.caption(
        "Live TomTom traffic-flow tiles across the Kolhapur urban map window. "
        "The map is loaded on demand; traffic colours represent observed flow relative to free-flow speed. "
        "Source: TomTom Traffic API • Map data: © OpenStreetMap contributors."
    )
    if st.button("Load Kolhapur live traffic map", key="tomtom_city_traffic"):
        try:
            try:
                tomtom_key = st.secrets["tomtom"]["api_key"]
            except Exception:
                tomtom_key = None
            if not tomtom_key:
                raise TomTomTrafficError(
                    "TomTom key is not configured. Add [tomtom] api_key to .streamlit/secrets.toml."
                )
            with st.spinner("Loading live traffic tiles for Kolhapur..."):
                from tomtom_traffic import fetch_city_traffic_tiles
                import folium
                import base64
                from io import BytesIO

                # Initial city-wide window includes the urban area and a small buffer.
                city_bounds = (16.65, 74.17, 16.76, 74.31)  # south, west, north, east
                tile_png, tile_bounds, tile_count = fetch_city_traffic_tiles(
                    tomtom_key, city_bounds, zoom=13
                )
                traffic_map = folium.Map(
                    location=[16.705, 74.24],
                    zoom_start=12,
                    tiles="OpenStreetMap",
                    control_scale=True,
                )
                folium.raster_layers.ImageOverlay(
                    image=f"data:image/png;base64,{base64.b64encode(tile_png).decode('ascii')}",
                    bounds=[[tile_bounds[0], tile_bounds[1]], [tile_bounds[2], tile_bounds[3]]],
                    opacity=0.82,
                    name="TomTom live traffic",
                    interactive=False,
                    cross_origin=False,
                    zindex=2,
                ).add_to(traffic_map)
                folium.LayerControl(collapsed=False).add_to(traffic_map)
                # Render the Folium document once; keep immutable HTML in session state.
                # Re-rendering a retained Folium object across Streamlit reruns can duplicate JS declarations.
                st.session_state["tomtom_city_traffic_html"] = traffic_map.get_root().render()
                st.session_state.pop("tomtom_city_traffic_map", None)
                st.session_state["tomtom_city_traffic_tiles"] = tile_count
                st.session_state["tomtom_city_traffic_fetched_at"] = datetime.now().astimezone().strftime(
                    "%d %b %Y, %I:%M:%S %p %Z"
                )
        except TomTomTrafficError as exc:
            st.error(f"TomTom city traffic request failed: {exc}")
    if st.session_state.get("tomtom_city_traffic_html"):
        # Display the pre-rendered, immutable Folium HTML to avoid rebuilding its JS.
        import streamlit.components.v1 as components
        components.html(
            st.session_state["tomtom_city_traffic_html"],
            height=620,
            scrolling=False,
        )
        st.caption(
            f"Loaded {st.session_state['tomtom_city_traffic_tiles']} live traffic tiles • "
            f"Fetched: {st.session_state['tomtom_city_traffic_fetched_at']} • "
            "Refresh manually to request updated traffic. No synthetic traffic values are used."
        )

elif domain == "Business & Inventory":
    st.subheader("📦 Inventory and demand planner")
    a,b = st.columns(2)
    stock = a.slider("Available inventory (units)",0,5000,400, key="inventory_stock")
    demand = b.slider("Expected demand (units)",0,5000,550, key="inventory_demand")
    fulfilled = min(stock,demand)
    fill_rate = round(fulfilled/demand*100) if demand else 100
    shortage = max(0,demand-stock)
    surplus = max(0,stock-demand)
    metrics([("Available stock",f"{stock:,}","Inventory units"),("Expected demand",f"{demand:,}","Forecast input"),("Demand fill rate",f"{fill_rate}%","Share of demand that can be fulfilled"),("Shortage",f"{shortage:,} units","Unfulfilled demand")])
    bar_chart(["Stock","Demand","Fulfilled"],[stock,demand,fulfilled],"Inventory position","Units")
    comparison_table([{"Metric":"Available stock","Value":stock},{"Metric":"Expected demand","Value":demand},{"Metric":"Fulfilled demand","Value":fulfilled},{"Metric":"Surplus","Value":surplus},{"Metric":"Shortage","Value":shortage}])
    if shortage: st.warning(f"Replenishment suggestion: arrange at least {shortage} additional units.")
    elif surplus: st.info(f"Potential surplus: {surplus} units. Review purchasing to avoid overstock.")
    else: st.success("Inventory exactly matches demand.")

elif domain == "Logistics & Delivery":
    st.subheader("🚚 Fleet and delivery planner")
    a,b,c = st.columns(3)
    orders = a.slider("Daily delivery orders",1,3000,500,step=25, key="log_orders")
    vehicles = b.slider("Available vehicles",1,150,20, key="log_vehicles")
    capacity_each = c.slider("Deliveries per vehicle per 8-hour day",1,150,30, key="log_capacity")
    d,e,f = st.columns(3)
    distance = d.slider("Average distance per delivery (km)",1,150,20, key="log_distance")
    cost_km = e.slider("Operating cost per km (₹)",1,150,18, key="log_cost")
    hours = f.slider("Operating hours per vehicle per day",1,24,8, key="log_hours")
    effective_capacity_each = max(1, round(capacity_each * hours / 8))
    fleet_capacity = vehicles * effective_capacity_each
    vehicles_needed = (orders + effective_capacity_each - 1) // effective_capacity_each
    utilization = round(orders/fleet_capacity*100) if fleet_capacity else 0
    total_distance = orders * distance
    total_cost = total_distance * cost_km
    metrics([("Fleet capacity",f"{fleet_capacity:,} orders","Vehicles multiplied by effective daily capacity"),("Per-vehicle capacity",f"{effective_capacity_each:,} orders","Adjusted from an 8-hour baseline"),("Fleet utilization",f"{utilization}%","Orders divided by fleet capacity"),("Vehicles needed",str(vehicles_needed),"At the selected operating hours and capacity"),("Estimated daily cost",f"₹{total_cost:,.0f}","Distance multiplied by cost per km")])
    bar_chart(["Orders","Fleet capacity"],[orders,fleet_capacity],"Delivery demand vs fleet capacity","Deliveries")
    comparison_table([{"Metric":"Daily orders","Value":orders},{"Metric":"Fleet capacity","Value":fleet_capacity},{"Metric":"Effective deliveries per vehicle","Value":effective_capacity_each},{"Metric":"Vehicles available","Value":vehicles},{"Metric":"Vehicles required","Value":vehicles_needed},{"Metric":"Total vehicle-kilometres (estimate)","Value":total_distance},{"Metric":"Estimated cost per order (₹)","Value":round(total_cost/orders,2)},{"Metric":"Working hours per vehicle","Value":hours}])
    if orders > fleet_capacity: st.error(f"Fleet shortfall: {orders-fleet_capacity} orders. Add at least {vehicles_needed-vehicles} vehicle(s) at the selected capacity.")
    else: st.success("Available fleet capacity covers the selected order volume.")
    st.info("Planning idea: group nearby deliveries and optimize routes to reduce travel distance. Distance and cost are simplified estimates.")

elif domain == "Energy Management":
    st.subheader("⚡ Energy demand and supply planner")
    a,b,c = st.columns(3)
    demand = a.slider("Daily energy demand (kWh)",100,100000,12000,step=100, key="energy_demand")
    supply = b.slider("Available energy supply (kWh)",100,100000,14000,step=100, key="energy_supply")
    renewable = c.slider("Renewable share of available supply (%)",0,100,35, key="energy_renewable")
    d,e = st.columns(2)
    reduction = d.slider("Demand reduction target (%)",0,60,10, key="energy_reduction")
    tariff = e.slider("Grid electricity tariff (₹/kWh)",1,50,8, key="energy_tariff")
    adjusted = round(demand*(1-reduction/100))
    renewable_available = round(supply * renewable / 100)
    grid_available = max(0, supply - renewable_available)
    renewable_energy = min(adjusted, renewable_available)
    grid_energy = min(max(0, adjusted - renewable_energy), grid_available)
    shortage = max(0, adjusted - renewable_energy - grid_energy)
    grid_cost = grid_energy*tariff
    metrics([("Adjusted demand",f"{adjusted:,} kWh","After demand reduction"),("Supply gap",f"{shortage:,} kWh","Demand not covered by total supply"),("Renewable contribution",f"{renewable_energy:,} kWh","Estimated renewable energy used"),("Estimated grid cost",f"₹{grid_cost:,.0f}","Grid energy multiplied by tariff")])
    bar_chart(["Renewable","Grid"],[renewable_energy,grid_energy],"Estimated energy mix","Energy (kWh)")
    comparison_table([{"Metric":"Original demand (kWh)","Value":demand},{"Metric":"Adjusted demand (kWh)","Value":adjusted},{"Metric":"Available supply (kWh)","Value":supply},{"Metric":"Renewable energy used (kWh)","Value":renewable_energy},{"Metric":"Grid energy required (kWh)","Value":grid_energy},{"Metric":"Energy shortfall (kWh)","Value":shortage},{"Metric":"Estimated grid cost (₹)","Value":grid_cost}])
    if shortage: st.error(f"Supply gap of {shortage:,} kWh remains. Increase supply or reduce demand further.")
    else: st.success(f"Supply covers adjusted demand with {supply-adjusted:,} kWh spare.")
    st.info(f"Planning idea: shift flexible loads away from peak hours and increase renewable availability. Renewable supply available: {renewable_available:,} kWh; grid supply available: {grid_available:,} kWh. This uses a simplified flat-tariff estimate.")

elif domain == "Emergency Planning":
    st.subheader("🚨 Emergency response capacity planner")
    a,b,c = st.columns(3)
    incidents = a.slider("Expected incidents",1,1000,80, key="em_incidents")
    teams = b.slider("Available response teams",1,200,15, key="em_teams")
    team_capacity = c.slider("Incidents handled per team",1,50,5, key="em_team_capacity")
    d,e,f = st.columns(3)
    response_time = d.slider("Average response time (minutes)",1,180,25, key="em_response_time")
    response_target = st.slider("Response-time target (minutes)",1,180,30, key="em_response_target", help="A planning threshold entered by you; it is not a predicted or guaranteed response time.")
    resources = e.slider("Available resource units",1,10000,300, key="em_resources")
    resources_each = f.slider("Resource units needed per incident",1,50,3, key="em_resources_each")
    capacity = teams*team_capacity
    uncovered = max(0,incidents-capacity)
    team_coverage = min(100,round(capacity/incidents*100))
    needed_resources = incidents*resources_each
    resource_coverage = min(100,round(resources/needed_resources*100)) if needed_resources else 100
    workload = round(incidents/teams,1)
    response_gap = response_time - response_target
    metrics([("Incident demand",str(incidents),"Expected incidents"),("Team capacity",str(capacity),"Teams multiplied by handling capacity"),("Team coverage",f"{team_coverage}%","Share of incidents within team capacity"),("Resource coverage",f"{resource_coverage}%","Available resources divided by requirement"),("Response-time target", "Met" if response_gap <= 0 else "Missed", "Entered average response time compared with your target")])
    bar_chart(["Incident demand","Team capacity"],[incidents,capacity],"Emergency demand vs response capacity","Incidents")
    comparison_table([{"Metric":"Expected incidents","Value":incidents},{"Metric":"Available teams","Value":teams},{"Metric":"Incidents per team","Value":workload},{"Metric":"Uncovered incidents","Value":uncovered},{"Metric":"Average response time (minutes)","Value":response_time},{"Metric":"Response-time target (minutes)","Value":response_target},{"Metric":"Response-time gap (minutes; positive means over target)","Value":response_gap},{"Metric":"Resources required","Value":needed_resources},{"Metric":"Resources available","Value":resources}])
    if response_gap <= 0:
        st.success(f"Entered average response time ({response_time} min) meets the selected target ({response_target} min).")
    else:
        st.warning(f"Entered average response time is {response_gap} minute(s) above the selected target. Review the plan; this is not a prediction.")
    if uncovered or resource_coverage < 100: st.warning(f"Capacity gap: {uncovered} incident(s) exceed team capacity; resource coverage is {resource_coverage}%. Consider additional teams and reserve supplies.")
    else: st.success("Selected teams and resources cover the scenario.")
    st.info("Planning idea: stage teams near risk zones and maintain reserve supplies. This is a simulation, not a live emergency dispatch system.")


# --- v0.4: Scenario persistence and PDF export ---
import json
from pathlib import Path
from datetime import datetime
from io import BytesIO

SCENARIO_FILE = Path(__file__).parent / "saved_scenarios.json"

SCENARIO_FILE_READ_ONLY = False

def read_scenarios():
    global SCENARIO_FILE_READ_ONLY
    try:
        if not SCENARIO_FILE.exists():
            return {}
        data = json.loads(SCENARIO_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Scenario library must contain a JSON object.")
        # Keep valid scenarios available, but pause writes if any record is
        # malformed so saving cannot silently discard the original bad data.
        valid_scenarios = {}
        has_malformed_records = False
        for name, item in data.items():
            if (
                isinstance(name, str)
                and isinstance(item, dict)
                and isinstance(item.get("domain"), str)
                and isinstance(item.get("inputs"), dict)
            ):
                valid_scenarios[name] = item
            else:
                has_malformed_records = True

        if has_malformed_records:
            SCENARIO_FILE_READ_ONLY = True
            st.sidebar.warning(
                "Saved scenarios file contains invalid records. Valid scenarios remain available, "
                "but local saving is paused to protect the original file."
            )
        return valid_scenarios
    except (OSError, json.JSONDecodeError, ValueError):
        # Do not let a later save replace a file that could not be read.
        SCENARIO_FILE_READ_ONLY = True
        st.sidebar.warning("Saved scenarios file is invalid or could not be read. Local saving is paused to protect the original file.")
        return {}

def write_scenarios(data):
    # Replace the library atomically to reduce the risk of a truncated JSON file.
    temporary_file = SCENARIO_FILE.with_name(SCENARIO_FILE.name + ".tmp")
    temporary_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temporary_file.replace(SCENARIO_FILE)

# Every slider uses an explicit key so a saved scenario can restore its inputs.
scenario_store = read_scenarios()
active_keys = DOMAIN_INPUT_KEYS
current_keys = active_keys[domain]

st.sidebar.divider()
st.sidebar.subheader("💾 Scenario Library")
saved_for_domain = {
    name: item for name, item in scenario_store.items()
    if item.get("domain") == domain
}
if saved_for_domain:
    selected_saved = st.sidebar.selectbox(
        "Saved scenarios",
        list(saved_for_domain.keys()),
        format_func=lambda scenario_id: saved_for_domain[scenario_id].get("name", scenario_id),
        key="scenario_to_load",
    )
    if st.sidebar.button("Load selected scenario", use_container_width=True):
        st.session_state["nexora_pending_inputs"] = saved_for_domain[selected_saved].get("inputs", {})
        st.rerun()
else:
    st.sidebar.caption("No saved scenarios for this module yet.")

scenario_name = st.text_input("Scenario name", placeholder="e.g. High demand - October")
save_col, pdf_col = st.columns(2)
if save_col.button("💾 Save current scenario", use_container_width=True):
    if SCENARIO_FILE_READ_ONLY:
        st.error("Local saving is paused because the existing scenario file could not be read. Back it up and repair it before saving again.")
    elif not scenario_name.strip():
        st.warning("Enter a scenario name before saving.")
    else:
        snapshot = {key: st.session_state.get(key) for key in current_keys if key in st.session_state}
        scenario_id = f"{domain}::{scenario_name.strip()}"
        scenario_store[scenario_id] = {
            "name": scenario_name.strip(),
            "domain": domain,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "inputs": snapshot,
        }
        try:
            write_scenarios(scenario_store)
            st.success(f"Scenario '{scenario_name.strip()}' saved on this computer.")
        except OSError as exc:
            st.error(f"Could not save scenario: {exc}")

def build_pdf_report():
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError:
        return None
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("NEXORA AI — Simulation Report", styles["Title"]),
        Paragraph(f"Module: {domain}", styles["Heading2"]),
        Paragraph(f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}", styles["Normal"]),
        Spacer(1, 18),
        Paragraph("Scenario inputs", styles["Heading2"]),
    ]
    table_data = [["Input", "Selected value"]]
    for key in current_keys:
        if key in st.session_state:
            table_data.append([key.replace("_", " ").title(), str(st.session_state[key])])
    report_table = Table(table_data, colWidths=[260, 220])
    report_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#203864")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
    ]))

    # Recalculate the same transparent indicators shown in the active module.
    inputs = {key: st.session_state.get(key) for key in current_keys}
    results_data = [["Calculated result", "Value"]]

    def add_result(label, value):
        results_data.append([label, str(value)])

    if domain == "Traffic & Transportation":
        demand = inputs["traffic_demand"]
        capacity = inputs["traffic_capacity"]
        add_result("Capacity utilization", f"{demand / capacity * 100:.1f}%")
        add_result("Over-capacity gap", f"{max(0, demand - capacity)} percentage points")
    elif domain == "Business & Inventory":
        stock = inputs["inventory_stock"]
        demand = inputs["inventory_demand"]
        fulfilled = min(stock, demand)
        add_result("Fulfilled demand", f"{fulfilled:,} units")
        add_result("Demand fill rate", f"{(fulfilled / demand * 100 if demand else 100):.1f}%")
        add_result("Shortage", f"{max(0, demand - stock):,} units")
        add_result("Surplus", f"{max(0, stock - demand):,} units")
    elif domain == "Logistics & Delivery":
        orders = inputs["log_orders"]
        vehicles = inputs["log_vehicles"]
        capacity_each = inputs["log_capacity"]
        effective_capacity_each = max(1, round(capacity_each * inputs["log_hours"] / 8))
        fleet_capacity = vehicles * effective_capacity_each
        vehicles_needed = (orders + effective_capacity_each - 1) // effective_capacity_each
        total_distance = orders * inputs["log_distance"]
        total_cost = total_distance * inputs["log_cost"]
        add_result("Effective deliveries per vehicle", f"{effective_capacity_each:,} orders/day")
        add_result("Fleet capacity", f"{fleet_capacity:,} orders/day")
        add_result("Vehicles required", str(vehicles_needed))
        add_result("Fleet utilization", f"{orders / fleet_capacity * 100:.1f}%")
        add_result("Estimated total distance", f"{total_distance:,} km")
        add_result("Estimated daily operating cost", f"₹{total_cost:,.0f}")
    elif domain == "Energy Management":
        demand = inputs["energy_demand"]
        supply = inputs["energy_supply"]
        renewable_share = inputs["energy_renewable"]
        reduction = inputs["energy_reduction"]
        adjusted = round(demand * (1 - reduction / 100))
        renewable_available = round(supply * renewable_share / 100)
        grid_available = max(0, supply - renewable_available)
        renewable_used = min(adjusted, renewable_available)
        grid_used = min(max(0, adjusted - renewable_used), grid_available)
        shortage = max(0, adjusted - renewable_used - grid_used)
        add_result("Adjusted demand", f"{adjusted:,} kWh")
        add_result("Renewable energy used", f"{renewable_used:,} kWh")
        add_result("Grid energy used", f"{grid_used:,} kWh")
        add_result("Energy shortfall", f"{shortage:,} kWh")
        add_result("Estimated grid cost", f"₹{grid_used * inputs['energy_tariff']:,.0f}")
    elif domain == "Emergency Planning":
        incidents = inputs["em_incidents"]
        teams = inputs["em_teams"]
        team_capacity = teams * inputs["em_team_capacity"]
        resources_needed = incidents * inputs["em_resources_each"]
        resource_coverage = min(100, inputs["em_resources"] / resources_needed * 100)
        add_result("Team handling capacity", f"{team_capacity:,} incidents")
        add_result("Uncovered incidents", f"{max(0, incidents - team_capacity):,}")
        add_result("Team coverage", f"{min(100, team_capacity / incidents * 100):.1f}%")
        add_result("Resource coverage", f"{resource_coverage:.1f}%")
        add_result("Incidents per team", f"{incidents / teams:.1f}")
        add_result("Average response time", f"{inputs['em_response_time']} minutes")
        add_result("Response-time target", f"{inputs['em_response_target']} minutes")
        response_gap = inputs["em_response_time"] - inputs["em_response_target"]
        add_result("Response-time target status", "Met" if response_gap <= 0 else f"Missed by {response_gap} minutes")

    results_table = Table(results_data, colWidths=[260, 220])
    results_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#203864")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
    ]))
    story.extend([
        report_table,
        Spacer(1, 14),
        Paragraph("Calculated results", styles["Heading2"]),
        results_table,
        Spacer(1, 16),
        Paragraph("Note: Results are illustrative planning estimates and are not live operational predictions.", styles["Italic"]),
    ])
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

if pdf_col.button("📄 Prepare PDF report", use_container_width=True):
    pdf_bytes = build_pdf_report()
    if pdf_bytes is None:
        st.error("PDF library missing. Run: pip install reportlab")
    else:
        st.session_state["nexora_pdf_report"] = pdf_bytes
        st.session_state["nexora_pdf_report_domain"] = domain
        st.session_state["nexora_pdf_report_inputs"] = {
            key: st.session_state.get(key) for key in current_keys
        }
        st.success("Your report is ready below.")

# A report is only offered while its domain and inputs still match the
# current screen; otherwise users could download an outdated report by mistake.
current_report_inputs = {key: st.session_state.get(key) for key in current_keys}
report_is_current = (
    st.session_state.get("nexora_pdf_report_domain") == domain
    and st.session_state.get("nexora_pdf_report_inputs") == current_report_inputs
)
if report_is_current and "nexora_pdf_report" in st.session_state:
    st.download_button(
        "⬇️ Download simulation report",
        data=st.session_state["nexora_pdf_report"],
        file_name=f"nexora_{domain.lower().replace(' & ', '_').replace(' ', '_')}_report.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

st.divider()
left,right = st.columns(2)
left.markdown("**NEXORA AI**")
left.caption("Multi-Domain Scenario Simulation Platform")
right.caption("Prototype v0.6 | Cloud-ready decision intelligence")


def calculate_scenario_outcomes(domain_name, inputs):
    """Return comparable numeric outcomes using the same transparent rules as each module."""
    try:
        if domain_name == "Traffic & Transportation":
            demand, capacity = inputs["traffic_demand"], inputs["traffic_capacity"]
            return {
                "Capacity utilization (%)": round(demand / capacity * 100),
                "Over-capacity gap (percentage points)": max(0, demand - capacity),
            }
        if domain_name == "Business & Inventory":
            stock, demand = inputs["inventory_stock"], inputs["inventory_demand"]
            fulfilled = min(stock, demand)
            return {
                "Fulfilled demand (units)": fulfilled,
                "Demand fill rate (%)": round(fulfilled / demand * 100) if demand else 100,
                "Shortage (units)": max(0, demand - stock),
                "Surplus (units)": max(0, stock - demand),
            }
        if domain_name == "Logistics & Delivery":
            orders, vehicles = inputs["log_orders"], inputs["log_vehicles"]
            per_vehicle = max(1, round(inputs["log_capacity"] * inputs["log_hours"] / 8))
            fleet_capacity = vehicles * per_vehicle
            return {
                "Effective deliveries per vehicle": per_vehicle,
                "Fleet capacity (orders)": fleet_capacity,
                "Vehicles required": (orders + per_vehicle - 1) // per_vehicle,
                "Fleet utilization (%)": round(orders / fleet_capacity * 100),
                "Estimated daily cost (₹)": orders * inputs["log_distance"] * inputs["log_cost"],
            }
        if domain_name == "Energy Management":
            demand, supply = inputs["energy_demand"], inputs["energy_supply"]
            adjusted = round(demand * (1 - inputs["energy_reduction"] / 100))
            renewable_available = round(supply * inputs["energy_renewable"] / 100)
            grid_available = max(0, supply - renewable_available)
            renewable_used = min(adjusted, renewable_available)
            grid_used = min(max(0, adjusted - renewable_used), grid_available)
            return {
                "Adjusted demand (kWh)": adjusted,
                "Renewable energy used (kWh)": renewable_used,
                "Grid energy used (kWh)": grid_used,
                "Energy shortfall (kWh)": max(0, adjusted - renewable_used - grid_used),
                "Estimated grid cost (₹)": grid_used * inputs["energy_tariff"],
            }
        if domain_name == "Emergency Planning":
            incidents, teams = inputs["em_incidents"], inputs["em_teams"]
            capacity = teams * inputs["em_team_capacity"]
            resources_needed = incidents * inputs["em_resources_each"]
            return {
                "Team handling capacity": capacity,
                "Uncovered incidents": max(0, incidents - capacity),
                "Team coverage (%)": min(100, round(capacity / incidents * 100)),
                "Resource coverage (%)": min(100, round(inputs["em_resources"] / resources_needed * 100)),
                "Incidents per team": round(incidents / teams, 1),
                "Average response time (minutes)": inputs["em_response_time"],
                "Response-time target (minutes)": inputs["em_response_target"],
                "Response-time gap (minutes; positive means over target)": inputs["em_response_time"] - inputs["em_response_target"],
            }
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return {}
    return {}


# --- v0.5: Decision intelligence dashboard, recommendations and comparison ---
st.divider()
st.header("📊 NEXORA AI | Decision Intelligence")
st.caption("A live overview of the current simulation and saved planning scenarios.")

domain_labels = [
    "Traffic & Transportation", "Business & Inventory",
    "Logistics & Delivery", "Energy Management", "Emergency Planning"
]
saved_counts = {
    label: sum(1 for item in scenario_store.values() if item.get("domain") == label)
    for label in domain_labels
}
overview_cols = st.columns(5)
for col, label in zip(overview_cols, domain_labels):
    col.metric(label, f"{saved_counts[label]} saved", "scenarios in library")

# Recommendations are rule-based and transparent; no external AI service is implied.
recommendations = []
if domain == "Traffic & Transportation":
    if demand > capacity:
        recommendations.append(f"Demand exceeds road capacity by {demand-capacity} percentage points. Test diversion, staggered travel, or added capacity.")
    else:
        recommendations.append("Demand is within selected capacity. Monitor peak-hour variation before increasing road capacity.")
    recommendations.append("Compare a second demand level to identify when congestion first appears.")
elif domain == "Business & Inventory":
    if shortage:
        recommendations.append(f"Plan replenishment of at least {shortage:,} units to meet the entered demand.")
    elif surplus:
        recommendations.append(f"Review purchasing: {surplus:,} units may remain after the entered demand.")
    else:
        recommendations.append("Stock exactly matches demand. Keep a small safety-stock policy if demand is uncertain.")
    recommendations.append("Run low-, expected-, and high-demand scenarios before placing a purchase order.")
elif domain == "Logistics & Delivery":
    if orders > fleet_capacity:
        recommendations.append(f"Fleet capacity is short by {orders-fleet_capacity:,} deliveries. Add vehicles or increase route capacity.")
    else:
        recommendations.append("Current fleet capacity covers the entered orders. Review utilization and driver workload.")
    recommendations.append(f"Estimated operating spend is ₹{total_cost:,.0f}; test route grouping to reduce distance.")
elif domain == "Energy Management":
    if shortage:
        recommendations.append(f"Adjusted demand exceeds supply by {shortage:,} kWh. Increase supply or test a larger demand-reduction target.")
    else:
        recommendations.append(f"Supply covers adjusted demand with {supply-adjusted:,} kWh spare.")
    recommendations.append(f"Estimated grid cost is ₹{grid_cost:,.0f}. Test shifting flexible loads and changing renewable share.")
elif domain == "Emergency Planning":
    if uncovered or resource_coverage < 100:
        recommendations.append(f"Plan for {uncovered} incidents beyond team capacity and improve resource coverage from {resource_coverage}%.")
    else:
        recommendations.append("Entered teams and resources cover the scenario. Validate assumptions with local response planners.")
    recommendations.append("Test a higher-incident scenario to understand reserve-team and resource requirements.")

st.subheader("🧠 Smart recommendations")
for item in recommendations:
    st.info(item)
st.caption("Recommendations are generated from transparent scenario rules, not a trained AI model or live data.")

st.subheader("⚖️ Compare saved scenarios")
comparison_candidates = {
    name: item for name, item in scenario_store.items()
    if item.get("domain") == domain
}
if len(comparison_candidates) >= 2:
    compare_names = list(comparison_candidates.keys())
    display_scenario_name = lambda scenario_id: comparison_candidates[scenario_id].get("name", scenario_id)
    ca, cb = st.columns(2)
    first_name = ca.selectbox("Scenario A", compare_names, format_func=display_scenario_name, key="v05_compare_a")
    second_options = [name for name in compare_names if name != first_name]
    second_name = cb.selectbox("Scenario B", second_options, format_func=display_scenario_name, key="v05_compare_b")
    first_inputs = comparison_candidates[first_name].get("inputs", {})
    second_inputs = comparison_candidates[second_name].get("inputs", {})
    compare_rows = []
    for input_key in active_keys[domain]:
        compare_rows.append({
            "Input": input_key.replace("_", " ").title(),
            "Scenario A": first_inputs.get(input_key, "—"),
            "Scenario B": second_inputs.get(input_key, "—"),
        })
    st.markdown("**Input comparison**")
    st.dataframe(pd.DataFrame(compare_rows), use_container_width=True, hide_index=True)

    first_outcomes = calculate_scenario_outcomes(domain, first_inputs)
    second_outcomes = calculate_scenario_outcomes(domain, second_inputs)
    if first_outcomes and second_outcomes:
        outcome_rows = []
        for metric_name in first_outcomes:
            value_a = first_outcomes[metric_name]
            value_b = second_outcomes.get(metric_name, "—")
            delta = round(value_b - value_a, 2) if isinstance(value_a, (int, float)) and isinstance(value_b, (int, float)) else "—"
            outcome_rows.append({
                "Calculated outcome": metric_name,
                "Scenario A": value_a,
                "Scenario B": value_b,
                "Change (B − A)": delta,
            })
        st.markdown("**Calculated outcome comparison**")
        st.dataframe(pd.DataFrame(outcome_rows), use_container_width=True, hide_index=True)
        st.caption("Change is Scenario B minus Scenario A. These are illustrative calculations from saved inputs, not live forecasts.")
    else:
        st.warning("One or both saved scenarios contain missing or invalid inputs. Re-save them from the active module before comparing outcomes.")
else:
    st.caption("Save at least two scenarios in this module to compare their inputs and calculated outcomes.")

st.caption("v0.5 | Decision-support prototype • Validate assumptions before real-world use.")


# --- v0.6: Supabase cloud sync (optional until credentials are configured) ---
import os

def get_supabase_config():
    try:
        return st.secrets["supabase"]["url"], st.secrets["supabase"]["anon_key"]
    except Exception:
        return os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_ANON_KEY")

def show_cloud_database_error(action, exc):
    error_text = str(exc)
    if "42501" in error_text or "permission denied" in error_text.lower():
        st.sidebar.error(f"Cloud {action} blocked by Supabase permissions (42501). Check the scenarios table grants and RLS policies. See the Supabase setup SQL in README.md.")
    else:
        st.sidebar.error(
            f"Cloud {action} failed. Check your Supabase project URL/key, network connection, "
            "table schema, and project status. Sensitive server details are hidden."
        )

supabase_url, supabase_anon_key = get_supabase_config()
cloud_ready = bool(supabase_url and supabase_anon_key)

if "nexora_supabase" not in st.session_state:
    st.session_state["nexora_supabase"] = None
if "nexora_cloud_user" not in st.session_state:
    st.session_state["nexora_cloud_user"] = None
if "nexora_cloud_scenarios_user" not in st.session_state:
    st.session_state["nexora_cloud_scenarios_user"] = None

# Cloud scenario data must never leak between domains or signed-in accounts.
if st.session_state.get("nexora_cloud_scenarios_domain") != domain:
    st.session_state["nexora_cloud_scenarios"] = []
    st.session_state["nexora_cloud_scenarios_domain"] = domain

st.sidebar.divider()
st.sidebar.subheader("☁️ Cloud Account")
if not cloud_ready:
    st.sidebar.caption("Cloud sync setup pending.")
    st.sidebar.info("Add Supabase URL and anon key in Streamlit secrets to enable cloud sync.")
else:
    try:
        from supabase import create_client
        if st.session_state["nexora_supabase"] is None:
            st.session_state["nexora_supabase"] = create_client(supabase_url, supabase_anon_key)
        supabase_client = st.session_state["nexora_supabase"]
        if st.session_state["nexora_cloud_user"] is None:
            with st.sidebar.form("nexora_cloud_login"):
                cloud_email = st.text_input("Email", key="cloud_email")
                cloud_password = st.text_input("Password", type="password", key="cloud_password")
                login_col, signup_col = st.columns(2)
                login_clicked = login_col.form_submit_button("Sign in")
                signup_clicked = signup_col.form_submit_button("Sign up")
            if login_clicked or signup_clicked:
                try:
                    if not cloud_email.strip() or not cloud_password:
                        st.sidebar.error("Enter email and password.")
                    elif signup_clicked:
                        auth_result = supabase_client.auth.sign_up({"email": cloud_email.strip(), "password": cloud_password})
                        if auth_result.user:
                            st.sidebar.success("Account created. Check your email if confirmation is enabled, then sign in.")
                    else:
                        auth_result = supabase_client.auth.sign_in_with_password({"email": cloud_email.strip(), "password": cloud_password})
                        st.session_state["nexora_cloud_user"] = auth_result.user
                        st.rerun()
                except Exception:
                    st.sidebar.error("Authentication failed. Check the email/password and Supabase Auth settings.")
        else:
            cloud_user = st.session_state["nexora_cloud_user"]
            if st.session_state.get("nexora_cloud_scenarios_user") != cloud_user.id:
                st.session_state["nexora_cloud_scenarios"] = []
                st.session_state["nexora_cloud_scenarios_user"] = cloud_user.id
            st.sidebar.success(f"Signed in: {cloud_user.email}")
            if st.sidebar.button("Sign out", use_container_width=True):
                try:
                    supabase_client.auth.sign_out()
                finally:
                    st.session_state["nexora_cloud_user"] = None
                    st.session_state["nexora_cloud_scenarios"] = []
                    st.session_state["nexora_cloud_scenarios_user"] = None
                    st.rerun()

            st.sidebar.caption("Cloud scenarios are private to your signed-in account.")
            if st.sidebar.button("☁️ Save current scenario to cloud", use_container_width=True):
                if not scenario_name.strip():
                    st.sidebar.warning("Enter a scenario name above first.")
                else:
                    try:
                        cloud_user_id = cloud_user.id
                        cloud_snapshot = {key: st.session_state.get(key) for key in current_keys if key in st.session_state}
                        supabase_client.table("scenarios").insert({
                            "user_id": cloud_user_id,
                            "name": scenario_name.strip(),
                            "domain": domain,
                            "inputs": cloud_snapshot,
                        }).execute()
                        st.sidebar.success("Scenario saved to your cloud account.")
                    except Exception as exc:
                        show_cloud_database_error("save", exc)

            if st.sidebar.button("☁️ Refresh cloud scenarios", use_container_width=True):
                try:
                    cloud_result = supabase_client.table("scenarios").select("id,name,domain,inputs,created_at").eq("user_id", cloud_user.id).eq("domain", domain).order("created_at", desc=True).execute()
                    st.session_state["nexora_cloud_scenarios"] = cloud_result.data or []
                    st.session_state["nexora_cloud_scenarios_domain"] = domain
                except Exception as exc:
                    show_cloud_database_error("scenario loading", exc)

            cloud_items = st.session_state.get("nexora_cloud_scenarios", [])
            if cloud_items:
                cloud_labels = {
                    f'{item.get("name", "Untitled")} • {item.get("created_at", "")[:10]} • #{item.get("id", index)}': item
                    for index, item in enumerate(cloud_items)
                }
                cloud_choice = st.sidebar.selectbox("Cloud scenarios", list(cloud_labels.keys()), key="nexora_cloud_choice")
                if st.sidebar.button("Load cloud scenario", use_container_width=True):
                    selected_inputs = cloud_labels[cloud_choice].get("inputs", {})
                    st.session_state["nexora_pending_inputs"] = selected_inputs if isinstance(selected_inputs, dict) else {}
                    st.rerun()
            else:
                st.sidebar.caption("No cloud scenarios loaded. Select Refresh cloud scenarios.")
    except ImportError:
        st.sidebar.warning("Install the Supabase client: pip install supabase")
    except Exception:
        st.sidebar.error("Could not connect to Supabase. Verify the project URL/key, network, and Supabase project status.")
