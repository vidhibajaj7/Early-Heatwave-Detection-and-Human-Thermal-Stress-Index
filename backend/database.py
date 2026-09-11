import sqlite3
import json


DB_PATH = "heatwave.db"


def get_connection():
    """
    Opens a connection to the SQLite database file. SQLite creates the
    file automatically if it doesn't exist yet -- no separate server
    setup needed, unlike PostgreSQL.
    """
    return sqlite3.connect(DB_PATH)


def initialize_database():
    """
    Creates all tables needed for the project, if they don't already exist.
    Safe to run multiple times -- won't wipe existing data.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Static ward info -- population, literacy, SC% (from census_scraper.py)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS wards (
            ward_id INTEGER PRIMARY KEY,
            ward_name TEXT NOT NULL,
            population REAL,
            literacy_pct REAL,
            sc_pct REAL
        )
    """)

    # One row per pipeline run -- the city-wide weather + WBGT snapshot
    # that a batch of ward risk scores was calculated from.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_snapshots (
            snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
            generated_at TEXT NOT NULL,
            city_wide_peak_wbgt REAL NOT NULL,
            temperature REAL,
            humidity REAL,
            wind_speed REAL,
            solar_radiation REAL,
            city_relative_risk REAL,
            city_predicted_daily_deaths REAL,
            city_excess_deaths REAL,
            city_predicted_hospitalizations REAL
        )
    """)

    # One row per ward per snapshot -- the actual adjusted risk scores
    # your dashboard/alerts will read from.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ward_risks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_id INTEGER NOT NULL,
            ward_id INTEGER NOT NULL,
            raw_wbgt REAL,
            vulnerability_multiplier REAL,
            adjusted_wbgt REAL,
            risk_category TEXT,
            predicted_daily_deaths REAL,
            excess_deaths REAL,
            predicted_hospitalizations REAL,
            FOREIGN KEY (snapshot_id) REFERENCES weather_snapshots (snapshot_id),
            FOREIGN KEY (ward_id) REFERENCES wards (ward_id)
        )
    """)

    # One row per forecast day per pipeline run -- the 3-5 day city-wide
    # mortality/hospitalization outlook from combined_pipeline.py's
    # mortality_forecast_output.json. Kept separate from weather_snapshots
    # (which represents a single "today" snapshot) so historical forecast
    # runs can be compared against what actually happened later.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mortality_forecast (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            generated_at TEXT NOT NULL,
            forecast_date TEXT NOT NULL,
            peak_wbgt REAL,
            risk_category TEXT,
            relative_risk REAL,
            predicted_daily_deaths REAL,
            excess_deaths REAL,
            predicted_hospitalizations REAL,
            extrapolated INTEGER
        )
    """)

    # Tracks admin actions taken in response to ward risk (e.g. activating
    # a cooling center) -- lets you show a history of what was actually
    # done, not just what the risk level was.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_actions (
            action_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ward_id INTEGER NOT NULL,
            action_type TEXT NOT NULL,
            risk_category_at_time TEXT,
            taken_at TEXT NOT NULL DEFAULT (datetime('now')),
            notes TEXT,
            FOREIGN KEY (ward_id) REFERENCES wards (ward_id)
        )
    """)

    conn.commit()
    conn.close()
    print("Database initialized (tables created if they didn't already exist).")


def load_wards_from_csv(csv_path="ward_vulnerability_scraped.csv"):
    """
    One-time load: reads your ward census CSV and inserts/updates the
    wards table. Safe to re-run -- uses INSERT OR REPLACE so re-running
    this after a fresh scrape just updates the numbers.
    """
    import csv

    conn = get_connection()
    cursor = conn.cursor()

    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for row in reader:
            cursor.execute("""
                INSERT OR REPLACE INTO wards (ward_id, ward_name, population, literacy_pct, sc_pct)
                VALUES (?, ?, ?, ?, ?)
            """, (
                int(row["ward_id"]),
                row["ward_name"],
                float(row["population"]),
                float(row["literacy_pct"]),
                float(row["sc_pct"]),
            ))
            count += 1

    conn.commit()
    conn.close()
    print(f"Loaded {count} wards into the database.")


def save_pipeline_output(pipeline_output_path="ward_risk_output.json"):
    """
    Reads the JSON produced by combined_pipeline.py and saves it into
    the database as a new snapshot + one row per ward.
    Call this right after running combined_pipeline.py.
    """
    with open(pipeline_output_path) as f:
        data = json.load(f)

    conn = get_connection()
    cursor = conn.cursor()

    # city_mortality is optional so this function stays backward-compatible
    # with older ward_risk_output.json files that predate mortality_risk.py.
    city_mortality = data.get("city_mortality", {})

    cursor.execute("""
        INSERT INTO weather_snapshots
            (generated_at, city_wide_peak_wbgt, temperature, humidity, wind_speed, solar_radiation,
             city_relative_risk, city_predicted_daily_deaths, city_excess_deaths, city_predicted_hospitalizations)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["generated_at"],
        data["city_wide_peak_wbgt"],
        data["source_weather"]["temperature"],
        data["source_weather"]["humidity"],
        data["source_weather"]["wind_speed"],
        data["source_weather"]["solar_radiation"],
        city_mortality.get("relative_risk"),
        city_mortality.get("predicted_daily_deaths"),
        city_mortality.get("excess_deaths"),
        city_mortality.get("predicted_hospitalizations"),
    ))

    snapshot_id = cursor.lastrowid

    for ward_id, risk in data["wards"].items():
        cursor.execute("""
            INSERT INTO ward_risks
                (snapshot_id, ward_id, raw_wbgt, vulnerability_multiplier, adjusted_wbgt, risk_category,
                 predicted_daily_deaths, excess_deaths, predicted_hospitalizations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            snapshot_id,
            int(ward_id),
            risk["raw_wbgt"],
            risk["vulnerability_multiplier"],
            risk["adjusted_wbgt"],
            risk["risk_category"],
            risk.get("predicted_daily_deaths"),
            risk.get("excess_deaths"),
            risk.get("predicted_hospitalizations"),
        ))

    conn.commit()
    conn.close()
    print(f"Saved snapshot #{snapshot_id} ({data['generated_at']}) with "
          f"{len(data['wards'])} ward risk records to the database.")
    return snapshot_id


def save_mortality_forecast(forecast_output_path="mortality_forecast_output.json"):
    """
    Reads the JSON produced by combined_pipeline.py's 3-5 day forecast
    and saves one row per forecast day into the mortality_forecast table.
    Call this right after running combined_pipeline.py, alongside
    save_pipeline_output().
    """
    with open(forecast_output_path) as f:
        data = json.load(f)

    conn = get_connection()
    cursor = conn.cursor()

    for day in data["days"]:
        cm = day["city_mortality"]
        cursor.execute("""
            INSERT INTO mortality_forecast
                (generated_at, forecast_date, peak_wbgt, risk_category, relative_risk,
                 predicted_daily_deaths, excess_deaths, predicted_hospitalizations, extrapolated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["generated_at"],
            day["date"],
            day["peak_wbgt"],
            day["risk_category"],
            cm["relative_risk"],
            cm["predicted_daily_deaths"],
            cm["excess_deaths"],
            cm["predicted_hospitalizations"],
            1 if cm["extrapolated"] else 0,
        ))

    conn.commit()
    conn.close()
    print(f"Saved {len(data['days'])}-day mortality forecast (generated {data['generated_at']}) to the database.")


def get_latest_mortality_forecast():
    """
    Returns the most recently saved batch of forecast days (identified by
    the most recent generated_at timestamp), ordered by forecast_date.
    This is what an API endpoint or dashboard would call to show the
    "next 3-5 days" outlook.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT forecast_date, peak_wbgt, risk_category, relative_risk,
               predicted_daily_deaths, excess_deaths, predicted_hospitalizations,
               extrapolated, generated_at
        FROM mortality_forecast
        WHERE generated_at = (SELECT MAX(generated_at) FROM mortality_forecast)
        ORDER BY forecast_date ASC
    """)

    rows = cursor.fetchall()
    conn.close()

    forecast = []
    for row in rows:
        forecast.append({
            "forecast_date": row[0],
            "peak_wbgt": row[1],
            "risk_category": row[2],
            "relative_risk": row[3],
            "predicted_daily_deaths": row[4],
            "excess_deaths": row[5],
            "predicted_hospitalizations": row[6],
            "extrapolated": bool(row[7]),
            "generated_at": row[8],
        })
    return forecast


def get_latest_ward_risks():
    """
    Fetches the most recent snapshot's risk data for all wards, joined
    with ward names -- this is the query your frontend/API would actually
    use to display the current risk map.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT ward_risks.ward_id, wards.ward_name, ward_risks.adjusted_wbgt,
               ward_risks.risk_category, weather_snapshots.generated_at,
               ward_risks.predicted_daily_deaths, ward_risks.excess_deaths,
               ward_risks.predicted_hospitalizations
        FROM ward_risks
        JOIN wards ON ward_risks.ward_id = wards.ward_id
        JOIN weather_snapshots ON ward_risks.snapshot_id = weather_snapshots.snapshot_id
        WHERE ward_risks.snapshot_id = (SELECT MAX(snapshot_id) FROM weather_snapshots)
        ORDER BY ward_risks.adjusted_wbgt DESC
    """)

    rows = cursor.fetchall()
    conn.close()
    return rows


if __name__ == "__main__":
    initialize_database()
    load_wards_from_csv()
    save_pipeline_output()
    save_mortality_forecast()

    print("\nMost recent ward risk data (top 5 highest risk):")
    for row in get_latest_ward_risks()[:5]:
        ward_id, ward_name, adjusted_wbgt, risk_category, generated_at, predicted_deaths, excess_deaths, predicted_hosp = row
        print(f"  {ward_name}: {risk_category} (adjusted WBGT {adjusted_wbgt}) -- "
              f"~{predicted_deaths} predicted deaths/day ({excess_deaths} excess), "
              f"~{predicted_hosp} predicted hospitalizations -- as of {generated_at}")

    print("\nCity-wide mortality forecast (next few days):")
    for day in get_latest_mortality_forecast():
        flag = "  [beyond validated WBGT range]" if day["extrapolated"] else ""
        print(f"  {day['forecast_date']}: peak WBGT {day['peak_wbgt']} ({day['risk_category']}) -- "
              f"~{day['predicted_daily_deaths']} predicted deaths, "
              f"{day['excess_deaths']} excess, "
              f"~{day['predicted_hospitalizations']} predicted hospitalizations{flag}")