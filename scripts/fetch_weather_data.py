import requests
import json
import csv
import os
import sys
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding="utf-8")

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(REPO_DIR, "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)

CITIES = [
    {"city": "Riyadh",    "country": "Saudi Arabia", "lat": 24.7136, "lon": 46.6753},
    {"city": "Jeddah",    "country": "Saudi Arabia", "lat": 21.4858, "lon": 39.1925},
    {"city": "Dammam",    "country": "Saudi Arabia", "lat": 26.4207, "lon": 50.0888},
    {"city": "Mecca",     "country": "Saudi Arabia", "lat": 21.3891, "lon": 39.8579},
    {"city": "Medina",    "country": "Saudi Arabia", "lat": 24.5247, "lon": 39.5692},
    {"city": "Dubai",     "country": "UAE",          "lat": 25.2048, "lon": 55.2708},
    {"city": "Abu Dhabi", "country": "UAE",          "lat": 24.4539, "lon": 54.3773},
    {"city": "Sharjah",   "country": "UAE",          "lat": 25.3463, "lon": 55.4209},
    {"city": "Doha",      "country": "Qatar",        "lat": 25.2854, "lon": 51.5310},
    {"city": "Kuwait City","country": "Kuwait",      "lat": 29.3759, "lon": 47.9774},
    {"city": "Muscat",    "country": "Oman",         "lat": 23.5880, "lon": 58.3829},
    {"city": "Manama",    "country": "Bahrain",      "lat": 26.2285, "lon": 50.5860},
]

START_DATE = "2025-06-01"
END_DATE = "2025-09-30"

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

DAILY_PARAMS = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,shortwave_radiation_sum"
HOURLY_PARAMS = "temperature_2m,relative_humidity_2m,direct_radiation"

def fetch_city_weather(city_info):
    city = city_info["city"]
    lat = city_info["lat"]
    lon = city_info["lon"]
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": START_DATE,
        "end_date": END_DATE,
        "daily": DAILY_PARAMS,
        "hourly": HOURLY_PARAMS,
        "timezone": "auto"
    }
    print(f"  Fetching {city} ({lat}, {lon})...", end=" ")
    try:
        resp = requests.get(ARCHIVE_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        print(f"OK ({len(data.get('daily', {}).get('time', []))} days)")
        return data
    except requests.exceptions.RequestException as e:
        print(f"FAILED: {e}")
        return None

def main():
    print(f"=== Open-Meteo Historical Weather Fetch ===")
    print(f"Period: {START_DATE} to {END_DATE}")
    print(f"Cities: {len(CITIES)}\n")

    all_data = {}
    successes = 0
    failures = 0

    for city_info in CITIES:
        data = fetch_city_weather(city_info)
        city_key = f"{city_info['city']}_{city_info['country'].replace(' ', '_')}"
        if data:
            all_data[city_key] = data
            successes += 1
            fname = f"weather_{city_key}.json"
            fpath = os.path.join(RAW_DIR, fname)
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        else:
            failures += 1

    print(f"\n=== Summary: {successes} succeeded, {failures} failed ===")

    if successes == 0:
        print("No data fetched. Exiting.")
        return

    print("\n============================================")
    print("PHASE 2 - DATA PROFILING REPORT")
    print("============================================\n")

    first_key = list(all_data.keys())[0]
    sample = all_data[first_key]
    daily = sample.get("daily", {})
    hourly = sample.get("hourly", {})

    print(f"[1] SCHEMA — Sample from {first_key}")
    print(f"  Daily variables: {list(daily.keys())}")
    print(f"  Hourly variables: {list(hourly.keys())}")
    print(f"  Daily entries (days): {len(daily.get('time', []))}")
    print(f"  Hourly entries (hours): {len(hourly.get('time', []))}")
    print(f"  Daily time range: {daily['time'][0]} -> {daily['time'][-1]}")
    print(f"  Hourly time range: {hourly['time'][0]} -> {hourly['time'][-1]}")

    print(f"\n[2] DATA TYPES PER VARIABLE")
    for var, vals in daily.items():
        if vals:
            print(f"  daily.{var}: {type(vals[0]).__name__} (sample: {vals[0]})")
    for var, vals in hourly.items():
        if vals:
            non_null = [v for v in vals if v is not None]
            if non_null:
                print(f"  hourly.{var}: {type(non_null[0]).__name__} (sample: {non_null[0]})")

    print(f"\n[3] MISSING VALUES ANALYSIS")
    total_days = 0
    total_hours = 0
    for ckey, cdata in all_data.items():
        cdaily = cdata.get("daily", {})
        chourly = cdata.get("hourly", {})
        days_count = len(cdaily.get("time", []))
        hours_count = len(chourly.get("time", []))
        total_days += days_count
        total_hours += hours_count

        for var, vals in cdaily.items():
            if var == "time":
                continue
            null_count = sum(1 for v in vals if v is None)
            if null_count > 0:
                print(f"  {ckey} | daily.{var}: {null_count}/{days_count} missing ({null_count/days_count*100:.1f}%)")

        for var, vals in chourly.items():
            if var == "time":
                continue
            null_count = sum(1 for v in vals if v is None)
            if null_count > 0:
                print(f"  {ckey} | hourly.{var}: {null_count}/{hours_count} missing ({null_count/hours_count*100:.1f}%)")

    all_days_no_missing = True
    for cdata in all_data.values():
        for vals in cdata.get("daily", {}).values():
            if any(v is None for v in vals):
                all_days_no_missing = False
                break
    print(f"  Overall daily missing: {'NONE' if all_days_no_missing else 'FOUND ABOVE'}")

    print(f"\n[4] DUPLICATE DATE CHECK")
    all_dates = {}
    for ckey, cdata in all_data.items():
        times = cdata.get("daily", {}).get("time", [])
        dupes = len(times) - len(set(times))
        all_dates[ckey] = {"total": len(times), "dupes": dupes}
        if dupes > 0:
            print(f"  {ckey}: {dupes} duplicate date(s) found!")
    if all(v["dupes"] == 0 for v in all_dates.values()):
        print("  No duplicate dates across any city [OK]")

    print(f"\n[5] BASIC STATISTICS — All Cities Combined")
    all_max_temps = []
    all_mean_temps = []
    all_humidity = []
    all_radiation = []
    all_precip = []

    for ckey, cdata in all_data.items():
        cdaily = cdata.get("daily", {})
        chourly = cdata.get("hourly", {})
        all_max_temps.extend([v for v in cdaily.get("temperature_2m_max", []) if v is not None])
        all_mean_temps.extend([v for v in cdaily.get("temperature_2m_mean", []) if v is not None])
        all_humidity.extend([v for v in chourly.get("relative_humidity_2m", []) if v is not None])
        all_radiation.extend([v for v in chourly.get("direct_radiation", []) if v is not None])
        all_precip.extend([v for v in cdaily.get("precipitation_sum", []) if v is not None])

    def stats(vals, name):
        if not vals:
            print(f"  {name}: NO DATA")
            return
        n = len(vals)
        mean = sum(vals) / n
        sorted_v = sorted(vals)
        median = sorted_v[n // 2]
        print(f"  {name}: N={n}, Min={min(vals):.1f}, Max={max(vals):.1f}, Mean={mean:.1f}, Median={median:.1f}")

    stats(all_max_temps, "Daily Max Temp (°C)")
    stats(all_mean_temps, "Daily Mean Temp (°C)")
    stats(all_humidity, "Hourly Relative Humidity (%)")
    stats(all_radiation, "Hourly Direct Radiation (W/m²)")
    stats(all_precip, "Daily Precipitation (mm)")

    print(f"\n[6] PER-CITY MAX TEMPERATURE RANGES (Daily Max)")
    for ckey in sorted(all_data.keys()):
        vals = [v for v in all_data[ckey].get("daily", {}).get("temperature_2m_max", []) if v is not None]
        if vals:
            print(f"  {ckey:25s}: min={min(vals):5.1f}°C  max={max(vals):5.1f}°C  mean={sum(vals)/len(vals):5.1f}°C")

    print(f"\n============================================")
    print("PROFILING COMPLETE")
    print(f"Total rows across all JSON files available in: {RAW_DIR}")
    print("============================================")

if __name__ == "__main__":
    main()
