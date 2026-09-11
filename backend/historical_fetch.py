import requests
import json
import sys
sys.path.append('../backend')
from wbgt_utils import calculate_wet_bulb, calculate_globe_temp, calculate_wbgt, wbgt_risk_category

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

AHMEDABAD_LAT = 23.0225
AHMEDABAD_LON = 72.5714

# Known facts from Azhar et al. 2014 (PLoS ONE) about the 2010 Ahmedabad
# heat wave, used here to sanity-check our WBGT calibration:
#   - Study period: May 1-31, 2010
#   - Most intense heat wave period: May 19-25, 2010 (mortality rate ratio 1.76x)
#   - Peak day: May 21, 2010
#   - Reported peak temperature: 44.5-46.8 C
HEATWAVE_PEAK_PERIOD = ("2010-05-19", "2010-05-25")
HEATWAVE_PEAK_DAY = "2010-05-21"


def fetch_historical_weather(start_date, end_date, lat=AHMEDABAD_LAT, lon=AHMEDABAD_LON):
    """
    Pulls historical hourly weather from Open-Meteo's Archive API
    (ERA5 reanalysis data) for the given date range.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,shortwave_radiation",
        "timezone": "Asia/Kolkata",
        "wind_speed_unit": "ms",
    }

    response = requests.get(ARCHIVE_URL, params=params)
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
    Same logic as weather_fetch.py's version -- computes WBGT + risk
    category for every hourly timestep, skipping any hours with missing data.
    """
    results = []
    total_hours = len(weather_data["time"])
    skipped = 0

    for i in range(total_hours):
        T = weather_data["temperature"][i]
        RH = weather_data["humidity"][i]
        wind = weather_data["wind_speed"][i]
        solar = weather_data["solar_radiation"][i]

        if T is None or RH is None or wind is None or solar is None:
            skipped += 1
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

    print(f"Data completeness: {total_hours - skipped} out of {total_hours} hours available "
          f"({skipped} skipped due to missing data)")

    return results


def daily_summary(wbgt_series):
    """
    Groups hourly WBGT data by calendar day and returns each day's peak
    WBGT and peak risk category -- makes it easy to compare day-by-day
    against the known heat wave timeline instead of scanning hourly data.
    """
    days = {}
    for hour in wbgt_series:
        date = hour["time"].split("T")[0]
        if date not in days:
            days[date] = []
        days[date].append(hour)

    summary = {}
    for date, hours in days.items():
        peak_hour = max(hours, key=lambda h: h["wbgt"])
        summary[date] = {
            "peak_wbgt": peak_hour["wbgt"],
            "peak_temperature": peak_hour["temperature"],
            "peak_risk": peak_hour["risk"],
        }
    return summary


if __name__ == "__main__":
    print("Fetching May 2010 historical weather for Ahmedabad...")
    weather = fetch_historical_weather("2010-05-01", "2010-05-31")
    wbgt_series = compute_wbgt_series(weather)

    with open("wbgt_may2010.json", "w") as f:
        json.dump(wbgt_series, f, indent=2)
    print(f"Saved {len(wbgt_series)} hourly records to wbgt_may2010.json")

    daily = daily_summary(wbgt_series)

    with open("wbgt_may2010_daily_summary.json", "w") as f:
        json.dump(daily, f, indent=2)

    print("\nDay-by-day peak WBGT for May 2010:")
    for date in sorted(daily.keys()):
        marker = ""
        if HEATWAVE_PEAK_PERIOD[0] <= date <= HEATWAVE_PEAK_PERIOD[1]:
            marker = "  <-- known peak heat wave period (Azhar et al. 2014)"
        if date == HEATWAVE_PEAK_DAY:
            marker = "  <-- known single worst mortality day (May 21, 2010)"
        info = daily[date]
        print(f"  {date}: peak WBGT {info['peak_wbgt']} "
              f"(temp {info['peak_temperature']}C, risk: {info['peak_risk']}){marker}")

    print("\nCalibration check: does our 'Extreme' (WBGT >= 32) category line up with "
          "the known May 19-25, 2010 heat wave period? Compare the marked rows above.")