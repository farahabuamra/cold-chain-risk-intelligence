# PROJECT_MAP.md

[DATA_STACK]
- Python 3.12+
- DuckDB v1.5.3 (latest stable, 2026-05)
- Pandas (latest stable)
- requests (Open-Meteo API calls)
- numpy (synthetic data generation)
- scikit-learn (risk classification if needed)
- matplotlib / seaborn (visualisation)
- open-meteo Python wrapper or direct HTTP GET (no API key required, CC BY 4.0)

[DATA_FLOW]
- Source 1 (Weather): Open-Meteo Historical API (ERA5 reanalysis, summer months, 12 cities)
- Source 2 (Logistics synthetic): numpy random draws parameterised by real GCC statistics
- Step 1 — Ingestion: pull weather data via HTTP GET → JSON → DuckDB staging tables
- Step 2 — Ingestion: generate synthetic logistics data with 2% null injection → DuckDB
- Step 3 — Cleaning: null detection → shipment completeness scoring → low-confidence flagging
- Step 4 — JOIN: weather (local-time hourly) × telemetry (UTC→local per city offset) → unified scoring table
- Step 5 — PTRS: 4-component risk score (T_risk × PSW + H_risk + S_risk) + EWMA temporal memory
- Step 6 — Validation: 8 assertions (range, classification distribution, UAE/non-UAE, etc.)
- Step 7 — Output: risk_scored table in DuckDB + CSV in data/processed/
- Output: risk-classified route matrix (12 cities × 90 days), actionable protocols list

[PIPELINE_ARCHITECTURE]
- Layer 1 — Ingestion & Validation: COMPLETE (12/12 cities, 122 days each, 0 missing, 0 duplicates)
- Layer 2 — Transformation & Cleaning: COMPLETE (500 shipments, 31,690 telemetry readings, 1.94% nulls injected per PDR study, cleaning pipeline flags + logs)
- Layer 3 — Analysis & Modelling: COMPLETE (PTRS pipeline with 4-component risk score + EWMA temporal memory + 8-assertion validation engine)
- Layer 4 — Output & Visualisation: COMPLETE (2 Tableau-ready CSVs: route risk matrix × 56 routes, operational protocols × 500 shipments)

[KNOWN_DATA_RISKS]
- Weather data: Open-Meteo free tier limited to 10,000 calls/day; 12 cities × multiple variables may approach limit
- Weather data: forecast max 16 days; historical summer data used as 90-day proxy (may not reflect future extremes)
- Synthetic data: generated from distribution parameters, not real operations data — may miss edge cases
- Synthetic data: customs delay parameters are country-level averages, not city or route-specific
- Schema risk: date formats may differ between weather API and synthetic data (need to normalise to ISO 8601)
- Missing data: possible on days with API call failures; decision to mark null not interpolated
- Domain mismatch: UAE <0.3% excursion rate vs 20% industry average — single national average may misrepresent city-level risk
- Timezone split: UAE (Asia/Dubai, UTC+4) and Oman (Asia/Muscat, UTC+4) vs rest of GCC (UTC+3) — must normalise to AST for cross-city JOIN
- Grid snapping: Open-Meteo snaps coords to ERA5 grid; max 8.14km deviation (Manama). Fine for regional model, not for city-district claims.
- Diurnal swing: Medina swings 18.7°C in a single day. Risk model must account for intra-day variation, not just daily max.
- 107 city-days above 45°C across 12 cities — systematic extreme heat, not edge cases
- Humidity bifurcation: Riyadh 10.6% vs Abu Dhabi 58.8% — single humidity parameter in risk model will overfit one city and underfit another
- Radiation unit mismatch: daily shortwave_radiation_sum in MJ/m² vs hourly direct_radiation in W/m² — DO NOT compare directly
- Night-safe illusion: midnight temps drop to 26.4°C, which is close to WHO 15-25°C CRT range — could mislead planners into thinking night shipping is universally safe
- Telemetry loss: 2% nulls injected per PDR benchmark — excursions computed only on non-null readings, not total
- Cold chain excursions 20.22%: matches industry average but may oversimplify route-specific variance
- Non-cold chain excursions 98.72%: expected in GCC summer — may be too pessimistic for night/early-morning transit

[DECISION_LOG]
# Code and pipeline decisions ONLY (architecture, library choice, schema changes)
# Analytical interpretations → ANALYSIS_LOG.md [TECHNICAL_DECISIONS]
- 2026-06-07 | Decision: DuckDB v1.5.3 (not LTS v1.4.4) | Reason: latest stable, bugfix release, no breaking changes
- 2026-06-07 | Decision: Open-Meteo Historical API (ERA5) as 90-day proxy | Reason: free, no API key, data from 1940; forecast limited to 16 days
- 2026-06-07 | Decision: Synthetic logistics data anchored to real GCC stats | Reason: enhances decision credibility vs pure random generation
- 2026-06-07 | Decision: missing weather days = null (not interpolated) | Reason: interpolation would fabricate risk data for decision-maker
- 2026-06-07 | Decision: 12 cities across GCC (5 Saudi, 3 UAE, 1 Qatar, 1 Kuwait, 1 Oman, 1 Bahrain) | Reason: geographic coverage of major pharma hubs
- 2026-06-07 | Decision: normalise all timestamps to AST (UTC+3) before JOIN | Reason: UAE/Oman returned UTC+4 data from Open-Meteo
- 2026-06-07 | Decision: treat dry-heat vs humid-heat cities as separate risk profiles | Reason: Riyadh 10.6% vs Abu Dhabi 58.8% humidity gap
- 2026-06-07 | Decision: use hourly (not daily) data for risk scoring | Reason: diurnal swing up to 18.7°C makes daily max insufficient
- 2026-06-07 | Decision: DO NOT combine shortwave_radiation_sum (MJ/m²) with direct_radiation (W/m²) | Reason: different units and measurement windows
- 2026-06-07 | Decision: N_SHIPMENTS=500 (not 2000) | Reason: performance; 500 gives sufficient statistical power for risk model
- 2026-06-07 | Decision: sequential IDs (S0001-T000001) instead of UUIDs | Reason: 10x faster generation, no analytical value in UUIDs
- 2026-06-07 | Decision: 2% telemetry null injection rate | Reason: based on 98.5% PDR (MDPI Applied Sciences 2025), conservatively rounded up
- 2026-06-07 | Decision: cleaning flags nulls but never deletes | Reason: WHO data quality guideline — nulls may represent real events
- 2026-06-07 | Decision: cargo capacity per shipment modelled as product_category only | Reason: simplifies initial model; volume/value weights deferred to Layer 3
- 2026-06-07 | Decision: Pandas DataFrame → DuckDB for telemetry insert | Reason: DuckDB executemany hung with 30k+ rows on Windows; DataFrame insert works reliably
- 2026-06-07 | Decision: DuckDB timestamp columns as VARCHAR | Reason: avoids timezone parsing issues during bulk insert
- 2026-06-07 | Decision: PTRS formula with EWMA temporal memory | Reason: cold chain τ=0.5h (fast decay), non-cold τ=2h (slow decay)
- 2026-06-07 | Decision: weather lookup via local-time conversion (UTC→local using city offset) | Reason: Open-Meteo returns local-time timestamps; telemetry is UTC
- 2026-06-07 | Decision: solar radiation risk capped at 0.15, humidity risk at 0.20 | Reason: prevents non-thermal factors from dominating T_risk × PSW product
- 2026-06-07 | Decision: numeric severity mapping for category aggregation | Reason: pandas max() on strings does alphabetical sorting ("YELLOW" > "RED")

[ORPHANS & PENDING]
- Wind/humidity variables from Open-Meteo: could refine risk model but deferred to initial version
- Real logistics provider data (DHL, Kuehne+Nagel): not available; synthetic approach confirmed
- Multi-modal risk disaggregation (air vs sea vs road): deferred to Layer 3 analysis
- Cost impact modelling ($ per mitigated route): pending final risk classification output
- Shipment-level cargo value/volume: not yet modelled; would refine excursion cost impact
- Non-cold chain excursions (98.72%): evaluate if realistic or if model needs night-transit adjustment
- Route-specific transit time distributions: currently uniform per country; route pairs could be refined
- Weather lookups: 652/31690 failed (2.06%) — shipments extending past 30-Sep weather window; needs boundary handling for production
- Null telemetry PTRS: mean 0.311 vs non-null 0.123 — ambient-temp substitution (risk_scoring.py:198, tel_temp = ambient_T when is_missing) inflates PTRS 2.5x; null readings get GCC summer ambient ~35°C scored as T_risk ~0.45
- Route risk matrix: 56 unique routes from 500 shipments; Dammam→Kuwait (80% RED) is the riskiest corridor
- Protocol cost: 42.1% operational cost increase if all protocols activated — RED (150% add-on) drives the bulk
