from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import geopandas as gpd
import numpy as np  
from wbgt_utils import calculate_wet_bulb, calculate_globe_temp, calculate_wbgt, wbgt_risk_category

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Existing endpoints
@app.get("/api/wards")
def get_wards():
    # Put your existing wards code here
    pass


@app.post("/api/trigger-alert")
def trigger_alert(alert_data: dict):
    # Put your existing alert code here
    pass


# WBGT calculation endpoint
@app.post("/api/calculate-wbgt")
def calculate_wbgt_endpoint(data: dict):

    hourly_data = data.get("hourly_data", [])

    max_wbgt = -999
    peak_hour = None

    # Calculate WBGT for every hour
    for hour in hourly_data:

        T = hour["temperature_2m"]
        RH = hour["relative_humidity_2m"]
        wind = hour["wind_speed_10m"]
        radiation = hour["shortwave_radiation"]

        # Calculate temperatures
        Tw = calculate_wet_bulb(T, RH)
        Tg = calculate_globe_temp(T, radiation, wind)

        # Calculate WBGT
        wbgt = calculate_wbgt(Tw, Tg, T)

        # Find maximum WBGT
        if wbgt > max_wbgt:
            max_wbgt = wbgt
            peak_hour = hour["date"]

    # Find risk category
    risk = wbgt_risk_category(max_wbgt)

    return {
        "success": True,
        "peak_wbgt": round(max_wbgt, 1),
        "risk_level": risk,
        "peak_hour": peak_hour
    }