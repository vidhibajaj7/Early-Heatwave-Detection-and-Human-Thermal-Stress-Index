import requests
import sys
sys.path.append('../backend')
from wbgt_utils import calculate_wet_bulb, calculate_globe_temp, calculate_wbgt, wbgt_risk_category

# Ahmedabad approximate center coordinates.
# Later you can loop this over each ward's centroid lat/lon
# once you've pulled them from the Wards.geojson file.
AHMEDABAD_LAT = 23.0225
AHMEDABAD_LON = 72.5714

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_weather(lat=AHMEDABAD_LAT, lon=AHMEDABAD_LON, forecast_days=5):
    """
    Pulls current + hourly forecast weather data from Open-Meteo.
    Returns temperature (C), relative humidity (%), wind speed (m/s),
    and shortwave solar radiation (W/m^2).

    forecast_days defaults to 5 (not 3) so the pipeline can produce the
    3-5 day advance mortality/hospitalization outlook the SIH problem
    statement asks for, rather than only a same-day snapshot. Open-Meteo
    supports up to 16.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation",
        "timezone": "Asia/Kolkata",
        "forecast_days": forecast_days,
        "wind_speed_unit": "ms",  # m/s, to match calculate_globe_temp's expected units
    }

    response = requests.get(FORECAST_URL, params=params)
    response.raise_for_status()
    data = response.json()

    hourly = data["hourly"]
    return {
        "time": hourly["time"],
        "temperature": hourly["temperature_2m"],
        "humidity": hourly["relative_humidity_2m"],
        "wind_speed": hourly["wind_speed_10m"],
        "solar_radiation": hourly["shortwave_radiation"],
    }


def compute_wbgt_series(weather_data):
    """
    Takes the dict returned by fetch_weather() and computes WBGT +
    risk category for every hourly timestep.
    Returns a list of dicts, one per hour.
    """
    results = []

    for i in range(len(weather_data["time"])):
        T = weather_data["temperature"][i]
        RH = weather_data["humidity"][i]
        wind = weather_data["wind_speed"][i]
        solar = weather_data["solar_radiation"][i]

        # Skip hours with missing data (Open-Meteo sometimes returns None)
        if T is None or RH is None or wind is None or solar is None:
            continue

        Tw = calculate_wet_bulb(T, RH)
        Tg = calculate_globe_temp(T, solar, wind)
        wbgt = calculate_wbgt(Tw, Tg, T)
        risk = wbgt_risk_category(wbgt)

        results.append({
            "time": weather_data["time"][i],
            "temperature": T,
            "humidity": RH,
            "wind_speed": wind,
            "solar_radiation": solar,
            "wbgt": round(wbgt, 2),
            "risk": risk,
        })

    return results


if __name__ == "__main__":
    import json

    weather = fetch_weather()
    wbgt_series = compute_wbgt_series(weather)

    # Save the full dataset to a JSON file so other parts of the project
    # (frontend, database, etc.) can read it.
    with open("wbgt_output.json", "w") as f:
        json.dump(wbgt_series, f, indent=2)

    print(f"Saved {len(wbgt_series)} hourly records to wbgt_output.json")

    # Still print the first 24 hours as a quick sanity check
    for hour in wbgt_series[:24]:
        print(hour)