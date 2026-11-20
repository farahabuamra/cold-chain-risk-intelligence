"""Reproduce the headline numbers used in the project video and README.

Run from the repository root:
    python analysis/verify_findings.py

Reads only the CSVs in data/processed/pbi/. No network access needed.
All shipment records are synthetic; the weather inputs come from real ERA5 data.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "data" / "processed" / "pbi"
tel = pd.read_csv(PBI / "Fact_Telemetry.csv")
shp = pd.read_csv(PBI / "Dim_Shipment.csv")

SEV = {"GREEN": 0, "YELLOW": 1, "ORANGE": 2, "RED": 3}
tel["sev"] = tel["risk_category"].map(SEV)
tel["is_red"] = tel["risk_category"].eq("RED")

print("=== Dataset ===")
n_ship, n_rows = tel["shipment_id"].nunique(), len(tel)
n_miss = int(tel["is_missing"].sum())
print(f"shipments: {n_ship} | telemetry readings: {n_rows:,}")
print(f"missing readings: {n_miss} ({n_miss / n_rows:.2%})")
share = tel.groupby("shipment_id")["is_missing"].any().mean()
print(f"shipments with at least one missing reading: {share:.1%}")

print("\n=== Effect of substituting ambient temperature for missing readings ===")
miss_mean = tel.loc[tel.is_missing, "PTRS"].mean()
real_mean = tel.loc[~tel.is_missing, "PTRS"].mean()
print(f"mean risk score, missing readings : {miss_mean:.3f}")
print(f"mean risk score, actual readings  : {real_mean:.3f}")
print(f"ratio: {miss_mean / real_mean:.2f}x")
chk = tel[tel.is_missing]
same = (chk.telemetry_temp == chk.ambient_temp).mean()
print(f"missing rows whose telemetry_temp equals ambient_temp (substituted): {same:.1%}")

print("\n=== RED shipments (all product types) ===")
g = tel.groupby("shipment_id").agg(worst=("sev", "max"), red_hours=("is_red", "sum"))
g["red_on_missing"] = tel[tel.is_red & tel.is_missing].groupby("shipment_id").size()
g["red_on_missing"] = g["red_on_missing"].fillna(0)
red = g[g.worst == 3]
only_missing = int((red.red_hours == red.red_on_missing).sum())
only_real = int((red.red_on_missing == 0).sum())
mixed = len(red) - only_missing - only_real
print(f"RED shipments: {len(red)} of {n_ship} ({len(red) / n_ship:.1%})")
print(f"  all RED hours on missing (substituted) readings : {only_missing}")
print(f"  RED hours on real readings only                  : {only_real}")
print(f"  mixed                                            : {mixed}")
print("caveat: counted on the already-scored hourly table; NOT re-scored without the substitution,")
print("        so the true effect may be larger (the EWMA carries elevated risk into later hours).")
print(f"RED shipments with exactly one RED hour: {int((red.red_hours == 1).sum())}")
print(f"cross-check with Dim_Shipment.worst_category: {(shp.worst_category == 'RED').sum()} RED")

print("\n=== Example shipment S0131 (vaccine) ===")
s = tel[tel.shipment_id == "S0131"].reset_index(drop=True)
inr = s.telemetry_temp.between(2, 8)
print(f"readings: {len(s)} | within 2-8 C: {int(inr.sum())} | missing: {int(s.is_missing.sum())}")
print(f"mean temp: {s.telemetry_temp.mean():.2f} C")
i = int(s.telemetry_temp.idxmax())
print(f"max reading: {s.telemetry_temp.max():.2f} C at hour {i}; next hour: {s.telemetry_temp.iloc[i + 1]:.2f} C")
print(f"worst category: {s.risk_category.map(SEV).max()} (3 = RED)")

print("\n=== Example shipment S0020 (insulin, Sharjah -> Dubai) ===")
x = tel[(tel.shipment_id == "S0020") & tel.is_missing]
print(x[["recorded_at", "telemetry_temp", "ambient_temp", "risk_category"]].to_string(index=False))
