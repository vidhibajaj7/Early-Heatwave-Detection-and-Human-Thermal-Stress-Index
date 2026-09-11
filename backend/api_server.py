from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sys
sys.path.append('../backend')
from database import get_connection, get_latest_mortality_forecast
from wbgt_utils import calculate_wet_bulb, calculate_globe_temp, calculate_wbgt, wbgt_risk_category
from ward_vulnerability import load_ward_data, compute_all_ward_risks
from mortality_risk import estimate_city_mortality, estimate_ward_mortality
from admin_panel import get_ward_recommendations, log_admin_action, get_action_history
from pydantic import BaseModel

app = FastAPI(title="Ahmedabad Heatwave Risk API")

# CORS: allows your React frontend (running on a different port, e.g.
# localhost:3000) to actually call this API (running on localhost:8000).
# Without this, browsers block the request by default for security reasons.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for hackathon/demo purposes; restrict this in production
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/simulate")
def simulate_wbgt(temperature: float, humidity: float, wind_speed: float, solar_radiation: float):
    """
    "What-if" simulator: takes hypothetical weather conditions and returns
    what the risk would be for every ward under those conditions --
    without touching the database or needing a live weather fetch.

    Example: /api/simulate?temperature=42&humidity=55&wind_speed=2&solar_radiation=800

    Great for demos -- lets someone try "what if it hits 45C" live and
    instantly see which wards would flip to Extreme.
    """
    if not (0 <= humidity <= 100):
        raise HTTPException(status_code=400, detail="humidity must be between 0 and 100")

    Tw = calculate_wet_bulb(temperature, humidity)
    Tg = calculate_globe_temp(temperature, solar_radiation, wind_speed)
    wbgt = calculate_wbgt(Tw, Tg, temperature)
    baseline_risk = wbgt_risk_category(wbgt)
    city_mortality = estimate_city_mortality(wbgt)

    ward_data = load_ward_data("ward_vulnerability_scraped.csv")
    total_population = sum(info["population"] for info in ward_data.values())
    ward_risks = compute_all_ward_risks(wbgt, ward_data)

    wards = []
    for ward_id, risk in ward_risks.items():
        info = ward_data[ward_id]
        mortality = estimate_ward_mortality(
            wbgt=wbgt,
            ward_population=info["population"],
            city_total_population=total_population,
            vulnerability_multiplier=risk["vulnerability_multiplier"],
        ) if total_population > 0 else None

        wards.append({
            "ward_id": int(ward_id),
            "ward_name": risk["ward_name"],
            "adjusted_wbgt": risk["adjusted_wbgt"],
            "risk_category": risk["risk_category"],
            "predicted_daily_deaths": mortality["predicted_daily_deaths"] if mortality else None,
            "excess_deaths": mortality["excess_deaths"] if mortality else None,
            "predicted_hospitalizations": mortality["predicted_hospitalizations"] if mortality else None,
        })
    wards.sort(key=lambda w: w["adjusted_wbgt"], reverse=True)

    category_counts = {"Low": 0, "Moderate": 0, "High": 0, "Extreme": 0}
    for w in wards:
        if w["risk_category"] in category_counts:
            category_counts[w["risk_category"]] += 1

    return {
        "input": {
            "temperature": temperature,
            "humidity": humidity,
            "wind_speed": wind_speed,
            "solar_radiation": solar_radiation,
        },
        "city_wide_wbgt": round(wbgt, 2),
        "city_wide_risk": baseline_risk,
        "city_mortality": city_mortality,
        "risk_breakdown": category_counts,
        "wards": wards,
    }


class AdminActionRequest(BaseModel):
    ward_id: int
    action_type: str
    risk_category_at_time: str | None = None
    notes: str | None = None


@app.get("/api/admin/recommendations")
def admin_recommendations():
    """
    Returns every ward's latest risk plus a recommended action -- this
    is the main list an admin dashboard would show (e.g. "Ward 14:
    Extreme -- Activate cooling centers, restrict outdoor work").
    """
    return {"recommendations": get_ward_recommendations()}


@app.post("/api/admin/actions")
def admin_take_action(request: AdminActionRequest):
    """
    Logs that an admin actually took an action for a ward (e.g. clicked
    "Activate cooling centers" in the dashboard). Creates a real,
    persistent audit trail in the database.
    """
    action_id = log_admin_action(
        ward_id=request.ward_id,
        action_type=request.action_type,
        risk_category_at_time=request.risk_category_at_time,
        notes=request.notes,
    )
    return {"action_id": action_id, "status": "logged"}


@app.get("/api/admin/actions")
def admin_action_history(ward_id: int | None = None, limit: int = 50):
    """
    Returns past logged admin actions, optionally filtered to one ward.
    """
    return {"actions": get_action_history(ward_id=ward_id, limit=limit)}


@app.get("/")
def root():
    return {"message": "Ahmedabad Heatwave Risk API is running"}


@app.get("/api/ward-risks")
def get_ward_risks():
    """
    Returns the most recent risk data for all 48 wards.
    This is the main endpoint the frontend map will call.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT ward_risks.ward_id, wards.ward_name, wards.population,
               wards.literacy_pct, wards.sc_pct,
               ward_risks.raw_wbgt, ward_risks.vulnerability_multiplier,
               ward_risks.adjusted_wbgt, ward_risks.risk_category,
               weather_snapshots.generated_at,
               ward_risks.predicted_daily_deaths, ward_risks.excess_deaths,
               ward_risks.predicted_hospitalizations
        FROM ward_risks
        JOIN wards ON ward_risks.ward_id = wards.ward_id
        JOIN weather_snapshots ON ward_risks.snapshot_id = weather_snapshots.snapshot_id
        WHERE ward_risks.snapshot_id = (SELECT MAX(snapshot_id) FROM weather_snapshots)
        ORDER BY ward_risks.ward_id ASC
    """)

    rows = cursor.fetchall()
    conn.close()

    if not rows:
        raise HTTPException(status_code=404, detail="No ward risk data found. Run the pipeline first.")

    wards = []
    for row in rows:
        wards.append({
            "ward_id": row[0],
            "ward_name": row[1],
            "population": row[2],
            "literacy_pct": row[3],
            "sc_pct": row[4],
            "raw_wbgt": row[5],
            "vulnerability_multiplier": row[6],
            "adjusted_wbgt": row[7],
            "risk_category": row[8],
            "generated_at": row[9],
            "predicted_daily_deaths": row[10],
            "excess_deaths": row[11],
            "predicted_hospitalizations": row[12],
        })

    return {"wards": wards}


@app.get("/api/mortality-forecast")
def get_mortality_forecast():
    """
    Returns the most recently generated 3-5 day city-wide mortality and
    hospitalization outlook -- the "predict spikes 3 to 5 days in advance"
    piece of the problem statement. Each day includes an `extrapolated`
    flag: True means that day's WBGT falls outside the range the
    underlying model was actually calibrated on (see mortality_risk.py),
    so the frontend should show a lower-confidence indicator for it
    rather than presenting it with the same certainty as an in-range day.
    """
    forecast = get_latest_mortality_forecast()
    if not forecast:
        raise HTTPException(status_code=404, detail="No mortality forecast found. Run the pipeline first.")
    return {"forecast": forecast}


@app.get("/api/ward-risks/{ward_id}")
def get_single_ward_risk(ward_id: int):
    """
    Returns risk data for a single ward -- used when a user clicks a
    specific ward on the map to see its details.
    """
    data = get_ward_risks()
    for ward in data["wards"]:
        if ward["ward_id"] == ward_id:
            return ward
    raise HTTPException(status_code=404, detail=f"Ward {ward_id} not found")


@app.get("/api/summary")
def get_summary():
    """
    Quick city-wide summary -- how many wards are in each risk category.
    Useful for a dashboard header ("3 wards at Extreme risk right now").
    """
    data = get_ward_risks()
    counts = {"Low": 0, "Moderate": 0, "High": 0, "Extreme": 0}
    for ward in data["wards"]:
        category = ward["risk_category"]
        if category in counts:
            counts[category] += 1

    return {
        "total_wards": len(data["wards"]),
        "risk_breakdown": counts,
        "generated_at": data["wards"][0]["generated_at"] if data["wards"] else None,
    }