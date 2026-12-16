import json
import os
import sys
from datetime import datetime, timedelta, timezone

import numpy as np
import duckdb

sys.stdout.reconfigure(encoding="utf-8")

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_DIR, "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
DB_PATH = os.path.join(DATA_DIR, "cold_chain.duckdb")

TELEMETRY_LOSS_RATE = 0.02
EXCURSION_RATE_BASELINE = 0.20
EXCURSION_RATE_BEST = 0.003
N_SHIPMENTS = 500
SEED = 42

PRODUCTS = [
    {"category": "vaccine",       "temp_min": 2.0,  "temp_max": 8.0,   "cold_chain": True},
    {"category": "insulin",       "temp_min": 2.0,  "temp_max": 8.0,   "cold_chain": True},
    {"category": "biologic",      "temp_min": 2.0,  "temp_max": 8.0,   "cold_chain": True},
    {"category": "small_molecule","temp_min": 15.0, "temp_max": 25.0,  "cold_chain": False},
]

CUSTOMS_HOURS = {
    "Saudi Arabia": {"air": (24, 120), "sea": (72, 336)},
    "UAE":          {"air": (2, 24),   "sea": (48, 96)},
    "Qatar":        {"air": (48, 96),  "sea": (72, 120)},
    "Kuwait":       {"air": (48, 72),  "sea": (72, 96)},
    "Bahrain":      {"air": (24, 48),  "sea": (48, 72)},
    "Oman":         {"air": (48, 72),  "sea": (72, 96)},
}

CITY_COUNTRY = {
    "Abu Dhabi_UAE": "UAE", "Dammam_Saudi_Arabia": "Saudi Arabia", "Doha_Qatar": "Qatar",
    "Dubai_UAE": "UAE", "Jeddah_Saudi_Arabia": "Saudi Arabia", "Kuwait City_Kuwait": "Kuwait",
    "Manama_Bahrain": "Bahrain", "Mecca_Saudi_Arabia": "Saudi Arabia", "Medina_Saudi_Arabia": "Saudi Arabia",
    "Muscat_Oman": "Oman", "Riyadh_Saudi_Arabia": "Saudi Arabia", "Sharjah_UAE": "UAE",
}

CITY_FILES = [
    "weather_Abu Dhabi_UAE.json", "weather_Dammam_Saudi_Arabia.json", "weather_Doha_Qatar.json",
    "weather_Dubai_UAE.json", "weather_Jeddah_Saudi_Arabia.json", "weather_Kuwait City_Kuwait.json",
    "weather_Manama_Bahrain.json", "weather_Mecca_Saudi_Arabia.json", "weather_Medina_Saudi_Arabia.json",
    "weather_Muscat_Oman.json", "weather_Riyadh_Saudi_Arabia.json", "weather_Sharjah_UAE.json",
]

ROUTE_WEIGHTS = {
    "Jeddah_Saudi_Arabia":    {"Dammam_Saudi_Arabia": 0.10, "Riyadh_Saudi_Arabia": 0.15, "Mecca_Saudi_Arabia": 0.08, "Medina_Saudi_Arabia": 0.06, "Dubai_UAE": 0.12, "Abu Dhabi_UAE": 0.04, "Doha_Qatar": 0.04, "Kuwait City_Kuwait": 0.03, "Manama_Bahrain": 0.02, "Muscat_Oman": 0.01},
    "Dubai_UAE":              {"Riyadh_Saudi_Arabia": 0.18, "Jeddah_Saudi_Arabia": 0.12, "Doha_Qatar": 0.08, "Kuwait City_Kuwait": 0.05, "Abu Dhabi_UAE": 0.10, "Sharjah_UAE": 0.06, "Muscat_Oman": 0.04, "Manama_Bahrain": 0.03, "Dammam_Saudi_Arabia": 0.06},
    "Dammam_Saudi_Arabia":    {"Riyadh_Saudi_Arabia": 0.12, "Jeddah_Saudi_Arabia": 0.06, "Dubai_UAE": 0.06, "Manama_Bahrain": 0.04, "Kuwait City_Kuwait": 0.04, "Doha_Qatar": 0.02},
    "Riyadh_Saudi_Arabia":    {"Jeddah_Saudi_Arabia": 0.15, "Dammam_Saudi_Arabia": 0.12, "Dubai_UAE": 0.08, "Mecca_Saudi_Arabia": 0.06, "Medina_Saudi_Arabia": 0.04, "Kuwait City_Kuwait": 0.03},
    "Kuwait City_Kuwait":     {"Dammam_Saudi_Arabia": 0.08, "Riyadh_Saudi_Arabia": 0.06, "Dubai_UAE": 0.04, "Manama_Bahrain": 0.02},
    "Doha_Qatar":             {"Dubai_UAE": 0.08, "Riyadh_Saudi_Arabia": 0.04, "Manama_Bahrain": 0.03, "Jeddah_Saudi_Arabia": 0.02},
    "Manama_Bahrain":         {"Dammam_Saudi_Arabia": 0.06, "Riyadh_Saudi_Arabia": 0.03, "Dubai_UAE": 0.03, "Doha_Qatar": 0.02},
    "Muscat_Oman":            {"Dubai_UAE": 0.06, "Abu Dhabi_UAE": 0.03, "Dammam_Saudi_Arabia": 0.02},
    "Mecca_Saudi_Arabia":     {"Jeddah_Saudi_Arabia": 0.10, "Riyadh_Saudi_Arabia": 0.04, "Medina_Saudi_Arabia": 0.02},
    "Medina_Saudi_Arabia":    {"Jeddah_Saudi_Arabia": 0.06, "Riyadh_Saudi_Arabia": 0.04, "Mecca_Saudi_Arabia": 0.02},
    "Abu Dhabi_UAE":          {"Dubai_UAE": 0.10, "Riyadh_Saudi_Arabia": 0.03, "Muscat_Oman": 0.02},
    "Sharjah_UAE":            {"Dubai_UAE": 0.06, "Abu Dhabi_UAE": 0.03, "Riyadh_Saudi_Arabia": 0.02},
}


def print_header(title):
    print(f"\n{'=' * 80}\n  {title}\n{'=' * 80}")


def print_subheader(title):
    print(f"\n--- {title}")


def load_weather():
    data = {}
    for fname in CITY_FILES:
        with open(os.path.join(RAW_DIR, fname), "r", encoding="utf-8") as f:
            ck = fname.replace("weather_", "").replace(".json", "")
            data[ck] = json.load(f)
    return data


def choose_destination(rng, origin):
    dests = ROUTE_WEIGHTS.get(origin, {})
    if not dests:
        return None
    cities = list(dests.keys())
    weights = np.array(list(dests.values()), dtype=float)
    weights /= weights.sum()
    return cities[rng.choice(len(cities), p=weights)]


def compute_transit_hours(rng, origin, destination):
    dc = CITY_COUNTRY.get(destination, "Saudi Arabia")
    oc = CITY_COUNTRY.get(origin, "Saudi Arabia")
    customs = CUSTOMS_HOURS.get(dc, CUSTOMS_HOURS["Saudi Arabia"])
    base = int(rng.integers(customs["air"][0], customs["air"][1]))
    road = int(rng.integers(200, 1200) / 50)
    return max(4, base + road)


def gen_shipments(rng, weather_data):
    start = datetime(2025, 6, 1, tzinfo=timezone.utc)
    all_keys = list(CITY_COUNTRY.keys())
    sa_keys = [c for c in all_keys if "Saudi_Arabia" in c]
    uae_keys = [c for c in all_keys if "UAE" in c]
    other_keys = [c for c in all_keys if "Saudi_Arabia" not in c and "UAE" not in c]
    product_weights = np.array([0.12, 0.10, 0.13, 0.65])

    shipments = []
    for i in range(N_SHIPMENTS):
        r = rng.random()
        if r < 0.42:
            origin = rng.choice(sa_keys)
        elif r < 0.66:
            origin = rng.choice(uae_keys)
        else:
            origin = rng.choice(other_keys)

        dest = choose_destination(rng, origin)
        if dest is None or dest == origin:
            dest = rng.choice([c for c in all_keys if c != origin])

        day_off = int(rng.integers(0, 122))
        hour_off = int(rng.integers(6, 16))
        dep = start + timedelta(days=day_off, hours=hour_off)
        prod = rng.choice(PRODUCTS, p=product_weights)
        t_hours = compute_transit_hours(rng, origin, dest)

        shipments.append({
            "shipment_id": f"S{i:04d}",
            "origin_city": origin,
            "destination_city": dest,
            "origin_country": CITY_COUNTRY.get(origin, ""),
            "destination_country": CITY_COUNTRY.get(dest, ""),
            "product_category": prod["category"],
            "temp_min_required": prod["temp_min"],
            "temp_max_required": prod["temp_max"],
            "cold_chain": prod["cold_chain"],
            "departure_datetime": dep.isoformat(),
            "arrival_datetime": (dep + timedelta(hours=t_hours)).isoformat(),
            "transit_hours": t_hours,
            "is_uae_route": "UAE" in dest or "UAE" in origin,
        })
    return shipments


def gen_telemetry(rng, shipments, weather_data):
    wl = {}
    for ck, cd in weather_data.items():
        daily = cd["daily"]
        wl[ck] = {daily["time"][i]: {"mx": daily["temperature_2m_max"][i], "mn": daily["temperature_2m_mean"][i]}
                  for i in range(len(daily["time"]))}

    telemetry = []
    tid = 0
    nulls = 0

    for si, s in enumerate(shipments):
        if si > 0 and si % 100 == 0:
            print(f"    ... {si}/{len(shipments)} shipments processed ({len(telemetry)} readings)")

        dep = datetime.fromisoformat(s["departure_datetime"])
        n_hrs = min(s["transit_hours"], 336)
        dwl = wl.get(s["destination_city"], {})
        cc = s["cold_chain"]
        uae = s["is_uae_route"]

        for h in range(n_hrs):
            ts = dep + timedelta(hours=h)
            dk = ts.strftime("%Y-%m-%d")
            ambient = dwl[dk]["mn"] if dk in dwl else None

            if cc:
                if uae:
                    ep = EXCURSION_RATE_BEST
                else:
                    ep = EXCURSION_RATE_BASELINE
                    if ambient is not None:
                        if ambient > 42:
                            ep = min(0.50, ep * 2.0)
                        elif ambient > 38:
                            ep = min(0.35, ep * 1.5)
                exc = rng.random() < ep
                if exc:
                    cf = rng.uniform(0.3, 0.7)
                    tgt = ambient if ambient else 35.0
                    temp = 5.0 + (tgt - 5.0) * cf + rng.normal(0, 2.0)
                else:
                    temp = rng.normal(5.0, 1.5)
                hum = rng.normal(50, 15)
            else:
                if ambient is not None:
                    ins = rng.uniform(0.15, 0.35)
                    temp = ambient - (ambient - 20.0) * ins + rng.normal(0, 2.0)
                else:
                    temp = rng.normal(28, 5)
                hum = rng.normal(40, 15)

            temp = round(max(-5.0, min(60.0, temp)), 2)
            hum = round(max(0.0, min(100.0, hum)), 1)
            exc_flag = temp < s["temp_min_required"] or temp > s["temp_max_required"]

            missing = rng.random() < TELEMETRY_LOSS_RATE
            tid += 1
            if missing:
                telemetry.append((f"T{tid:06d}", s["shipment_id"], ts.isoformat(), None, None, True, False))
                nulls += 1
            else:
                telemetry.append((f"T{tid:06d}", s["shipment_id"], ts.isoformat(), temp, hum, False, bool(exc_flag)))

    return telemetry, tid, nulls


def cleaning_pipeline(telemetry):
    print_header("[CLEANING] Telemetry Cleaning Pipeline")

    total = len(telemetry)
    nulls = sum(1 for t in telemetry if t[5])
    print(f"  Null detection: {nulls}/{total} ({nulls/total*100:.2f}%) [target: 2.00%]")

    comp = {}
    for t in telemetry:
        sid = t[1]
        if sid not in comp:
            comp[sid] = [0, 0, 0]
        comp[sid][0] += 1
        if t[5]:
            comp[sid][1] += 1
        if not t[5] and t[6]:
            comp[sid][2] += 1

    low = 0
    for sid, st in comp.items():
        pct = (1 - st[1] / st[0]) * 100
        st.append(pct)
        st.append(pct < 90.0)
        if pct < 90.0:
            low += 1

    print(f"  Shipment completeness: {len(comp)} total, {low} low-confidence (<90%)")
    avg_c = sum(s[3] for s in comp.values()) / len(comp)
    print(f"  Mean completeness: {avg_c:.2f}%")

    cc_exc = nc_exc = 0
    cc_tot = nc_tot = 0
    for t in telemetry:
        if not t[5]:
            sid = t[1]
            # look up cold_chain: not stored here, handled in query
            pass

    excursions = sum(1 for t in telemetry if not t[5] and t[6])
    non_missing = total - nulls
    print(f"  Excursions: {excursions}/{non_missing} ({excursions/non_missing*100:.2f}%)")

    cl = [
        {"step": "null_detection", "in": total, "out": total, "n": nulls, "action": "flagged, not removed"},
        {"step": "low_confidence_flag", "in": len(comp), "out": len(comp), "n": low, "action": "flagged shipments <90% complete"},
        {"step": "excursion_flagged", "in": total, "out": total, "n": excursions, "action": "flagged excursions"},
    ]
    return cl, comp


def write_to_duckdb(con, shipments, telemetry, cleaning_log, completeness):
    print_header("[DuckDB] Writing to database")

    con.execute("DROP TABLE IF EXISTS logistics_shipments")
    con.execute("DROP TABLE IF EXISTS logistics_telemetry")
    con.execute("DROP TABLE IF EXISTS cleaning_log")
    con.execute("DROP TABLE IF EXISTS shipment_completeness")

    con.execute("CREATE TABLE logistics_shipments (shipment_id VARCHAR, origin_city VARCHAR, destination_city VARCHAR, origin_country VARCHAR, destination_country VARCHAR, product_category VARCHAR, temp_min_required DOUBLE, temp_max_required DOUBLE, cold_chain BOOLEAN, departure_datetime VARCHAR, arrival_datetime VARCHAR, transit_hours INTEGER, is_uae_route BOOLEAN)")

    con.execute("CREATE TABLE logistics_telemetry (telemetry_id VARCHAR, shipment_id VARCHAR, recorded_at VARCHAR, temperature_c DOUBLE, humidity_pct DOUBLE, is_missing BOOLEAN, excursion_flag BOOLEAN)")

    con.execute("CREATE TABLE cleaning_log (step VARCHAR, input_rows INTEGER, output_rows INTEGER, nulls_found INTEGER, action VARCHAR)")

    con.execute("CREATE TABLE shipment_completeness (shipment_id VARCHAR, total_readings INTEGER, missing_readings INTEGER, excursion_count INTEGER, completeness_pct DOUBLE, low_confidence BOOLEAN)")

    s_data = [(s["shipment_id"], s["origin_city"], s["destination_city"], s["origin_country"], s["destination_country"], s["product_category"], s["temp_min_required"], s["temp_max_required"], s["cold_chain"], s["departure_datetime"], s["arrival_datetime"], s["transit_hours"], s["is_uae_route"]) for s in shipments]
    con.executemany("INSERT INTO logistics_shipments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", s_data)
    print(f"  logistics_shipments: {len(s_data)} rows")

    import pandas as pd
    pdf = pd.DataFrame(telemetry, columns=["telemetry_id","shipment_id","recorded_at","temperature_c","humidity_pct","is_missing","excursion_flag"])
    con.register("telemetry_df", pdf)
    con.execute("INSERT INTO logistics_telemetry SELECT * FROM telemetry_df")
    con.unregister("telemetry_df")
    print(f"  logistics_telemetry: {len(telemetry)} rows")

    cl_data = [(c["step"], c["in"], c["out"], c["n"], c["action"]) for c in cleaning_log]
    con.executemany("INSERT INTO cleaning_log VALUES (?,?,?,?,?)", cl_data)
    print(f"  cleaning_log: {len(cl_data)} rows")

    comp_data = [(sid, st[0], st[1], st[2], st[3], st[4]) for sid, st in completeness.items()]
    con.executemany("INSERT INTO shipment_completeness VALUES (?,?,?,?,?,?)", comp_data)
    print(f"  shipment_completeness: {len(comp_data)} rows")


def print_results(con):
    print_header("[RESULTS] Layer 2 - Summary Tables")

    print_subheader("Table 1 - Telemetry Overview")
    r = con.execute("SELECT COUNT(*), SUM(CASE WHEN is_missing THEN 1 ELSE 0 END), ROUND(SUM(CASE WHEN is_missing THEN 1 ELSE 0 END)*100.0/COUNT(*),2), SUM(CASE WHEN NOT is_missing AND excursion_flag THEN 1 ELSE 0 END), ROUND(SUM(CASE WHEN NOT is_missing AND excursion_flag THEN 1 ELSE 0 END)*100.0/NULLIF(SUM(CASE WHEN NOT is_missing THEN 1 ELSE 0 END),0),2) FROM logistics_telemetry").fetchone()
    print(f"  Total={r[0]} Nulls={r[1]} Null%={r[2]}% Excursions={r[3]} Exc%={r[4]}%")

    print_subheader("Table 2 - Shipment Completeness")
    for r in con.execute("SELECT low_confidence, COUNT(*), ROUND(AVG(completeness_pct),2), ROUND(AVG(excursion_count),2) FROM shipment_completeness GROUP BY low_confidence ORDER BY low_confidence").fetchall():
        print(f"  {'Low conf' if r[0] else 'OK':12s} | {r[1]:3d} shipments | avg_comp={r[2]:.2f}% | avg_exc={r[3]:.2f}")

    print_subheader("Table 3 - Excursions by Product Category")
    for r in con.execute("SELECT s.product_category, COUNT(*), SUM(CASE WHEN t.excursion_flag THEN 1 ELSE 0 END), ROUND(SUM(CASE WHEN t.excursion_flag THEN 1 ELSE 0 END)*100.0/NULLIF(COUNT(*),0),2) FROM logistics_telemetry t JOIN logistics_shipments s ON t.shipment_id=s.shipment_id WHERE t.is_missing=FALSE GROUP BY s.product_category ORDER BY 4 DESC").fetchall():
        print(f"  {r[0]:20s} | {r[1]:5d} readings | {r[2]:4d} exc | {r[3]:6.2f}%")

    print_subheader("Table 4 - Top Origins")
    for r in con.execute("SELECT origin_city, COUNT(*) FROM logistics_shipments GROUP BY origin_city ORDER BY 2 DESC LIMIT 5").fetchall():
        print(f"  {r[0]:30s} | {r[1]:3d} shipments")

    print_subheader("Table 5 - Cleaning Log")
    for r in con.execute("SELECT step, input_rows, output_rows, nulls_found, action FROM cleaning_log").fetchall():
        print(f"  {r[0]:25s} | in={r[1]:5d} out={r[2]:5d} nulls={r[3]:4d} | {r[4]}")

    print_subheader("Table 6 - Cold Chain vs Non-Cold Chain")
    for r in con.execute("SELECT s.cold_chain, COUNT(DISTINCT s.shipment_id), COUNT(*), ROUND(AVG(t.temperature_c),2), ROUND(SUM(CASE WHEN t.excursion_flag THEN 1 ELSE 0 END)*100.0/NULLIF(COUNT(*),0),2) FROM logistics_telemetry t JOIN logistics_shipments s ON t.shipment_id=s.shipment_id WHERE t.is_missing=FALSE GROUP BY s.cold_chain").fetchall():
        lbl = "Cold chain (2-8C)" if r[0] else "Non-cold chain (15-25C)"
        print(f"  {lbl:25s} | shipments={r[1]:3d} | readings={r[2]:5d} | avg_temp={r[3]:.2f}C | exc_rate={r[4]:.2f}%")


def main():
    rng = np.random.default_rng(SEED)

    print_header("LAYER 2 - SYNTHETIC LOGISTICS + CLEANING")
    print(f"  Telemetry null rate: {TELEMETRY_LOSS_RATE*100:.1f}% (PDR 98.5% -> 1.5% loss, conservatively 2%)")
    print(f"  Excursion rate: {EXCURSION_RATE_BASELINE*100:.0f}% industry avg, {EXCURSION_RATE_BEST*100:.1f}% UAE best")
    print(f"  Shipments: {N_SHIPMENTS}")

    print_header("[1] Loading weather data")
    weather = load_weather()
    print(f"  {len(weather)} cities loaded")

    print_header("[2] Generating shipments")
    shipments = gen_shipments(rng, weather)
    n_cc = sum(1 for s in shipments if s["cold_chain"])
    print(f"  {len(shipments)} shipments ({n_cc} cold chain, {len(shipments)-n_cc} non-cold chain)")

    print_header("[3] Generating telemetry with {:.1f}% null injection".format(TELEMETRY_LOSS_RATE*100))
    telemetry, total, nulls = gen_telemetry(rng, shipments, weather)
    print(f"  {total} readings, {nulls} nulls ({nulls/total*100:.2f}%)")

    print_header("[4] Cleaning pipeline")
    cl, completeness = cleaning_pipeline(telemetry)

    print_header("[5] Writing to DuckDB")
    con = duckdb.connect(DB_PATH)
    try:
        write_to_duckdb(con, shipments, telemetry, cl, completeness)
        print_results(con)
    finally:
        con.close()

    print(f"\n  DB: {DB_PATH}")
    print_header("LAYER 2 - COMPLETE")


if __name__ == "__main__":
    main()
