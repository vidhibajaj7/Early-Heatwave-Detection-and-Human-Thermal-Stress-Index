import json
import sys
sys.path.append('../backend')

from weather_fetch import fetch_weather, compute_wbgt_series
from ward_vulnerability import load_ward_data, compute_all_ward_risks
from mortality_risk import estimate_city_mortality, estimate_ward_mortality

FORECAST_DAYS = 5


def get_peak_wbgt_next_24h(wbgt_series):
    """
    Finds the highest WBGT value expected in the next 24 hours of the
    forecast. This is used (rather than just the current hour) because a
    daily risk advisory should reflect the worst conditions people will
    actually be exposed to today, not just whatever the WBGT happens to
    be right now (e.g. if it's currently night-time and cooler).
    """
    next_24h = wbgt_series[:24]
    peak_entry = max(next_24h, key=lambda hour: hour["wbgt"])
    return peak_entry


def get_daily_peaks(wbgt_series, num_days=FORECAST_DAYS):
    """
    Groups the hourly forecast by calendar day and returns the peak-WBGT
    hour for each of the next `num_days` days, in chronological order.
    This is what turns a single "next 24h" snapshot into the 3-5 day
    advance outlook the problem statement asks for.
    """
    days = {}
    for hour in wbgt_series:
        date = hour["time"].split("T")[0]
        days.setdefault(date, []).append(hour)

    peaks = []
    for date in sorted(days.keys())[:num_days]:
        peak_hour = max(days[date], key=lambda h: h["wbgt"])
        peaks.append(peak_hour)
    return peaks


def build_ward_risks_with_mortality(wbgt, ward_data, total_population):
    """
    Runs the existing WBGT-category ward risk calc, then attaches a
    quantified mortality/hospitalization estimate per ward on top of it.

    Uses the RAW city-wide WBGT (not the vulnerability-inflated
    adjusted_wbgt) as the mortality model's input -- vulnerability is
    applied once, to the relative-risk multiplier inside
    estimate_ward_mortality(), so applying it a second time via
    adjusted_wbgt would double-count it.
    """
    ward_risks = compute_all_ward_risks(wbgt, ward_data)

    for ward_id, risk in ward_risks.items():
        info = ward_data[ward_id]
        mortality = estimate_ward_mortality(
            wbgt=wbgt,
            ward_population=info["population"],
            city_total_population=total_population,
            vulnerability_multiplier=risk["vulnerability_multiplier"],
        )
        risk.update(mortality)

    return ward_risks


def run_pipeline():
    print(f"Fetching live weather data ({FORECAST_DAYS}-day forecast)...")
    weather = fetch_weather(forecast_days=FORECAST_DAYS)
    wbgt_series = compute_wbgt_series(weather)

    if not wbgt_series:
        print("No usable weather data returned -- aborting.")
        return

    print("Loading ward vulnerability data...")
    ward_data = load_ward_data("ward_vulnerability_scraped.csv")
    total_population = sum(info["population"] for info in ward_data.values())
    if total_population <= 0:
        print("WARNING: total ward population is 0 -- check ward_vulnerability_scraped.csv. "
              "Mortality estimates will be meaningless until this is fixed.")

    # ---- Today's detailed snapshot (backward-compatible with database.py) ----
    peak_hour = get_peak_wbgt_next_24h(wbgt_series)
    peak_wbgt = peak_hour["wbgt"]
    print(f"Peak WBGT in next 24h: {peak_wbgt} at {peak_hour['time']} "
          f"(city-wide baseline risk: {peak_hour['risk']})")

    print("Calculating per-ward risk and mortality estimates...")
    ward_risks = build_ward_risks_with_mortality(peak_wbgt, ward_data, total_population)
    city_mortality_today = estimate_city_mortality(peak_wbgt)

    output = {
        "generated_at": peak_hour["time"],
        "city_wide_peak_wbgt": peak_wbgt,
        "source_weather": {
            "temperature": peak_hour["temperature"],
            "humidity": peak_hour["humidity"],
            "wind_speed": peak_hour["wind_speed"],
            "solar_radiation": peak_hour["solar_radiation"],
        },
        "city_mortality": city_mortality_today,
        "wards": ward_risks,
    }

    with open("ward_risk_output.json", "w") as f:
        json.dump(output, f, indent=2)

    print(f"Saved per-ward risk + mortality data for {len(ward_risks)} wards to ward_risk_output.json")

    sorted_wards = sorted(ward_risks.items(), key=lambda x: x[1]["adjusted_wbgt"], reverse=True)
    print("\nTop 5 most at-risk wards right now:")
    for ward_id, risk in sorted_wards[:5]:
        print(f"  {risk['ward_name']}: {risk['risk_category']} (adjusted WBGT {risk['adjusted_wbgt']}, "
              f"~{risk['predicted_daily_deaths']} predicted deaths/day, "
              f"{risk['excess_deaths']} excess)")

    # ---- 3-5 day city-wide + per-ward forecast ----
    print(f"\nBuilding {FORECAST_DAYS}-day mortality forecast...")
    daily_peaks = get_daily_peaks(wbgt_series, num_days=FORECAST_DAYS)

    daily_forecast = []
    for peak in daily_peaks:
        wbgt = peak["wbgt"]
        day_ward_risks = build_ward_risks_with_mortality(wbgt, ward_data, total_population)
        daily_forecast.append({
            "date": peak["time"].split("T")[0],
            "peak_time": peak["time"],
            "peak_wbgt": wbgt,
            "risk_category": peak["risk"],
            "source_weather": {
                "temperature": peak["temperature"],
                "humidity": peak["humidity"],
                "wind_speed": peak["wind_speed"],
                "solar_radiation": peak["solar_radiation"],
            },
            "city_mortality": estimate_city_mortality(wbgt),
            "wards": day_ward_risks,
        })

    forecast_output = {
        "generated_at": peak_hour["time"],
        "forecast_days": len(daily_forecast),
        "days": daily_forecast,
    }

    with open("mortality_forecast_output.json", "w") as f:
        json.dump(forecast_output, f, indent=2)

    print(f"Saved {len(daily_forecast)}-day mortality forecast to mortality_forecast_output.json")
    print("\nCity-wide mortality outlook:")
    for day in daily_forecast:
        cm = day["city_mortality"]
        flag = "  [beyond validated WBGT range]" if cm["extrapolated"] else ""
        print(f"  {day['date']}: peak WBGT {day['peak_wbgt']} ({day['risk_category']}) -- "
              f"~{cm['predicted_daily_deaths']} predicted deaths, "
              f"{cm['excess_deaths']} excess, "
              f"~{cm['predicted_hospitalizations']} predicted hospitalizations{flag}")


if __name__ == "__main__":
    run_pipeline()
