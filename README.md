# Pharmaceutical Cold Chain Risk Intelligence (GCC)

A risk-scoring project for temperature-sensitive pharmaceutical shipments across 12 GCC cities, built to answer one question:
**when a shipment is flagged HIGH RISK, is the flag a real temperature excursion, or an artifact of how the data was processed?**

Real ERA5 weather data is combined with **synthetic** shipment and sensor records. The Pipeline Temperature Risk Score (PTRS) classifies 500 shipments into GREEN / YELLOW / ORANGE / RED and drives per-shipment operational protocols and a route risk matrix.

> **Synthetic data notice.** No real shipment or sensor data was available. All shipment records and telemetry are generated from distribution parameters. The project demonstrates a risk-classification methodology; it does not predict real operational outcomes.

## Headline finding

Auditing my own model's output showed that **missing sensor readings were being replaced with the outside air temperature before scoring**, which inflated risk for those readings.

| Check (reproducible with `analysis/verify_findings.py`) | Result |
|---|---|
| Missing telemetry readings | 616 of 31,690 (1.94%) |
| Shipments with at least one missing reading | 64.6% |
| Mean risk score: missing (substituted) vs. actual readings | 0.311 vs. 0.123 (about 2.5x) |
| RED shipments | 122 of 500 (24.4%) |
| RED shipments whose RED hours are *all* on substituted readings | 39 |
| RED shipments with RED hours on real readings only | 23 |
| RED shipments with RED hours on both substituted and real readings | 60 (39 + 23 + 60 = 122) |

The 39 is counted on the already-scored hourly table. The pipeline was **not** re-scored without the substitution, so the real effect may be larger (the EWMA carries elevated risk into later hours).

**Why it matters for the decision.** A RED flag backed by a real excursion should trigger a product-stability review against the manufacturer's data. A RED flag backed by missing data is first a data-integrity question (sensor, logging, route conditions). Treating both the same wastes investigation time and quarantine cost.

Example shipments (see `video/` for the visuals):
- **S0131** (vaccine, Dubai to Riyadh, 56 hourly readings): 54 of 56 within 2-8 C, mean 5.29 C, no missing readings. One reading at hour 47 reached 24.84 C and the next hour returned to 2.47 C. RED is driven by that real reading.
- **S0020** (insulin, Sharjah to Dubai): one missing reading replaced with the ambient 37.0 C, scored RED.

## Data

| Source | Type | Notes |
|---|---|---|
| Open-Meteo Historical API (ERA5 reanalysis) | Real | Hourly temperature, humidity, solar radiation; 12 cities; Jun-Sep 2025. Licence: CC BY 4.0 |
| Shipment records and telemetry | Synthetic | 500 shipments, 31,690 readings, 56 routes; ~2% telemetry loss injected |
| Cost multipliers per protocol tier | Modelled | Not real costs |

Weather attribution: contains modified Copernicus Climate Change Service information (ERA5), accessed via Open-Meteo.

**Read [`docs/DATA_SOURCES_AND_CAVEATS.md`](docs/DATA_SOURCES_AND_CAVEATS.md)** for which generator parameters have no traceable primary source and which references were verified.

## Repository layout

```
data/
  raw/                      ERA5 weather JSON, one file per city
  processed/                CSVs for Tableau / analysis
    pbi/                    star-schema CSVs (Dim_Shipment, Dim_Date, Fact_Shipment, Fact_Telemetry)
  cold_chain.duckdb         DuckDB database used by the pipeline
scripts/
  fetch_weather_data.py     downloads and profiles ERA5 weather JSON
  generate_logistics_data.py synthetic shipments, telemetry and DuckDB load
  risk_scoring.py           PTRS scoring and validation
  output_tables.py          route and protocol tables
analysis/
  verify_findings.py        recomputes the headline numbers from the CSVs
  verify_findings_output.txt
dashboard/
  index.html                interactive dashboard (open in a browser, works offline)
  build_dashboard.py        regenerates index.html and the static charts
  charts/                   static PNG charts used below
docs/
  DATA_SOURCES_AND_CAVEATS.md
  presentation/             slide deck
  process/                  planning and decision logs (PROJECT_MAP, ANALYSIS_LOG, protocols)
video/                      captions, thumbnail and charts for the walkthrough video
logs/                       execution logs of the pipeline layers
```

## Dashboard

Open `dashboard/index.html` in any browser. It is a single self-contained file (no internet, no extra libraries): filter by product category and cold chain, inspect any shipment hour by hour, and see which RED flags rest on real readings and which on substituted ones. Host it on GitHub Pages if you want a public link.

![Shipment S0131](dashboard/charts/shipment_S0131.png)
![Shipment S0020](dashboard/charts/shipment_S0020.png)
![What the RED flags are made of](dashboard/charts/red_flag_basis.png)

Rebuild it from the CSVs with `python dashboard/build_dashboard.py` (needs pandas, numpy, matplotlib).

## Pipeline

1. **Ingestion and validation:** ERA5 weather for 12 cities x 122 days (0 missing, 0 duplicates).
2. **Synthetic logistics and cleaning:** 500 shipments, telemetry with ~2% loss; nulls are flagged, never deleted.
3. **PTRS scoring:** 4-component score with EWMA temporal memory, validated with 6 assertions.
4. **Output:** route risk matrix (56 routes) and operational protocol table (500 shipments).

> Run the pipeline scripts in this order: `python scripts/fetch_weather_data.py` (weather download), `python scripts/generate_logistics_data.py` (synthetic logistics and cleaning), `python scripts/risk_scoring.py` (PTRS scoring), then `python scripts/output_tables.py` (route and protocol tables).

## Reproduce the findings

```bash
pip install -r requirements.txt
python analysis/verify_findings.py
python dashboard/build_dashboard.py
```

## Known limitations

1. **Synthetic data** (see notice above). Parameters come from published estimates and are not independently validated.
2. **Null-substitution artifact** described in the headline finding. Ambient-temperature substitution at scoring time (`risk_scoring.py`, line 209) inflates risk for affected readings.
3. **Weather window boundary:** 652 of 31,690 weather lookups failed because shipment timestamps extended past the Sep 30 weather data boundary; those readings were scored without weather input.
4. **Single-spike sensitivity:** a shipment is classified by its worst hour, so one reading can turn a mostly normal trip RED (34 RED shipments have exactly one RED hour).
5. **ERA5 grid snapping:** coordinates snap to the reanalysis grid (up to about 8 km), which is adequate for a regional model, not for city-district claims.
6. Non-cold-chain (small_molecule) shipments are simulated close to ambient temperature: 98.7% of their non-missing readings fall outside 15-25 °C. Results for this group reflect the generator design, not real operations.
7. **Fixed weather fallback:** When the weather lookup fails, the code uses fixed defaults (0.5 °C, 50% humidity, 0 radiation). If telemetry is also missing, 0.5 °C is scored as the shipment temperature.

## Roadmap
**Next: data integrity**
- Re-score without ambient substitution and report how many shipments change category
- Replace the fixed weather fallback and extend the weather window
- Redesign the temperature simulation for non-cold-chain products
**Then: model validation**
- Compare PTRS with simple baselines (time out of range, mean kinetic temperature)
- Sensitivity analysis on the worst-hour classification rule
- Unit tests for the scoring functions
**Later: expansion**
- Product-specific stability budgets
- A separate "data quality" flag alongside the temperature risk flag
- Configurable parameters and automated checks on every commit

## Author

Farah AbuAmra, pharmacist and health data analyst.

## Licence

Code and documentation: MIT (see `LICENSE`). Weather data: CC BY 4.0 via Open-Meteo, see attribution above.
