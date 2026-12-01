# HeatAlert: Early Heatwave Detection & Human Thermal Stress Index

A prototype dashboard for monitoring heat risk across the 48 wards of Ahmedabad, Gujarat, built for the Smart India Hackathon (SIH) 2026, internal round.

## Dashboard Screenshot

![HeatAlert Dashboard](screenshots/dashboard.png)

## Problem Statement

Ahmedabad faces severe heatwaves every summer. Heat risk is not uniform across a city: dense, low-green-cover neighbourhoods feel much hotter than others. Temperature alone also does not show how dangerous the heat is for people, since humidity and sun exposure matter too.

City authorities and citizens need to know:
- Which wards are at risk, and when, ideally before a heatwave peaks.
- How severe the heat stress is for humans, not just the air temperature.
- Where to go for help: the nearest cooling shelter or hospital, and how to get there.

## What We Built

A full-stack web dashboard and spatial decision support system that brings ward-level heat risk, mortality forecasting, emergency resources, and road routing into one unified view.

### Features
- **Ward-level heat map of Ahmedabad:** Colour-coded across all 48 administrative wards by risk tier (Low <28°C, Moderate 28–32°C, High 32–36°C, Extreme >36°C), based on adjusted WBGT (Wet Bulb Globe Temperature).
- **Human Thermal Stress & Mortality Forecasting:** Computes wet bulb temperature, globe temperature and ward-level vulnerability multipliers (population, literacy, Scheduled Caste population share) to estimate daily heat-related deaths, excess mortality and hospitalizations over a 3–5 day outlook.
- **IoT Sensor Layer:** Displays micro-climate station readings on the map (simulated in this prototype).
- **Emergency Hospital Finder:** Interactive side panel listing local hospitals with contact numbers, ICU bed availability (sample data) and dedicated heat-ward status.
- **Road-based Emergency Routing:** Uses OSRM to calculate real driving routes from a selected ward to the nearest hospital or cooling shelter, plus a direct Google Maps fallback.
- **Admin Action Audit & Tiered Alerts:** Recommends ward-specific interventions, logs official actions to SQLite, and generates role-specific SMS/advisory alerts for ward officers, health workers and hospitals (Twilio SMS integration is included but requires your own API credentials and is not active by default).
- **Multi-language & Mode Controls:** Supports English, Hindi and Gujarati interfaces, alongside a Live / May '24 Demo toggle.

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript, Chart.js |
| **Mapping** | Leaflet.js with Esri Dark Gray / Topo / Satellite map tiles & GeoJSON ward boundaries |
| **Routing** | OSRM (Open Source Routing Machine) & Google Maps Directions |
| **Backend** | Python, FastAPI, Uvicorn, Pydantic |
| **Database & Pipeline** | SQLite (`heatwave.db`), BeautifulSoup4 (Census scraper), Twilio SDK (SMS alerts) |
| **Data & Analysis** | Jupyter Notebooks, CSV/JSON datasets in `/data` |

## Project Structure

```text
├── backend/         # Python FastAPI server, pipeline, and database logic
├── frontend/        # Dashboard UI (index.html, style.css, script.js)
├── data/            # GeoJSON ward boundaries, scraped CSVs, and pipeline outputs
├── notebooks/       # Data exploration and WBGT/mortality model development
└── screenshots/     # Dashboard screenshots for documentation
```

## How to Run

### 1. Clone the repo
```bash
git clone [https://github.com/vidhibajaj7/Early-Heatwave-Detection-and-Human-Thermal-Stress-Index.git](https://github.com/vidhibajaj7/Early-Heatwave-Detection-and-Human-Thermal-Stress-Index.git)
cd Early-Heatwave-Detection-and-Human-Thermal-Stress-Index
```

### 2. Start the backend
```bash
cd backend
pip install -r requirements.txt
uvicorn api_server:app --reload
```

Replace `api_server` with your actual file name if different (for example, `main` if the file is `main.py`). The server prints the port it runs on, usually `http://127.0.0.1:8000`.

### 3. Start the frontend
- **Using VS Code Live Server:** Install the Live Server extension, then right-click `frontend/index.html` and choose **Open with Live Server**.
- **Using Python:** Run `python -m http.server 5500` inside the `frontend` folder and open `http://localhost:5500`.

*(An internet connection is needed for the map tiles and routing. Make sure the backend URL used in `frontend/script.js` matches the port the backend is running on).*

**Optional (SMS alerts):** Set your own Twilio credentials as environment variables to enable real SMS. Without them, alerts are generated but not sent.

## Data & Limitations

This is a prototype built for a hackathon:
- IoT sensor readings, shelter counts and hospital ICU bed availability are sample / simulated data, not live feeds.
- Mortality and hospitalization estimates are model-based projections for demonstration and have not been validated against real health records.
- Heat-risk and thermal stress calculations are for demonstration and should not be used for real public-safety decisions without validation.
- Census-based vulnerability data depends on the scraped sources in `/data` and may not reflect the latest figures.

## Future Scope

- Connect to real weather APIs and real IoT sensors.
- Validate the mortality and hospitalization model against historical health data.
- Add forecast-based early warnings so shelters can be prepared before a heatwave arrives.
- Deploy the dashboard online with live data refresh.
- Reuse the same system for other hazards such as cold waves, air pollution or flooding.