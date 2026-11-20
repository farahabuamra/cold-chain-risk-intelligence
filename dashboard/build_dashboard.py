"""Build the interactive dashboard and static charts from the processed CSVs.

Run from the repository root:
    python dashboard/build_dashboard.py

Outputs
    dashboard/index.html        self-contained interactive dashboard (no internet, no extra libraries)
    dashboard/charts/*.png      static charts used in the README
Requires: pandas, numpy, matplotlib.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "data" / "processed" / "pbi"
OUT = ROOT / "dashboard"
(OUT / "charts").mkdir(parents=True, exist_ok=True)

shp = pd.read_csv(PBI / "Dim_Shipment.csv")
tel = pd.read_csv(PBI / "Fact_Telemetry.csv")
routes = pd.read_csv(ROOT / "data" / "processed" / "tableau_route_risk_matrix.csv")

SEV = {"GREEN": 0, "YELLOW": 1, "ORANGE": 2, "RED": 3}
TIERS = ["GREEN", "YELLOW", "ORANGE", "RED"]
short = lambda c: c.split("_")[0]
eng = lambda s: s.split("—")[-1].strip()

# ---- RED basis per shipment: what the RED hours are made of ----
tel["is_red"] = tel.risk_category.eq("RED")
g = tel.groupby("shipment_id").agg(red_hours=("is_red", "sum"))
g["red_missing"] = tel[tel.is_red & tel.is_missing].groupby("shipment_id").size()
g["red_missing"] = g.red_missing.fillna(0)
def basis(r, worst):
    if worst != "RED": return "not_red"
    if r.red_hours == r.red_missing: return "missing_only"
    if r.red_missing == 0: return "real_only"
    return "mixed"
shp = shp.merge(g, left_on="shipment_id", right_index=True)
shp["basis"] = [basis(r, r.worst_category) for r in shp.itertuples()]

# ---- compact data for the page ----
ships = []
for r in shp.itertuples():
    ships.append(dict(id=r.shipment_id, o=short(r.origin_city), d=short(r.destination_city),
        p=r.product_category, c=bool(r.cold_chain), w=r.worst_category, pr=r.priority, pn=eng(r.protocol_name),
        cm=float(r.cost_multiplier), th=int(r.transit_hours), mp=round(float(r.mean_PTRS), 3),
        xp=round(float(r.max_PTRS), 3), mh=int(r.missing_hours), b=r.basis,
        lo=float(r.temp_min_required), hi=float(r.temp_max_required), t0=r.departure_datetime[:16].replace("T", " ")))
series = {}
for sid, d in tel.groupby("shipment_id", sort=False):
    series[sid] = dict(t=[int(round(v * 10)) for v in d.telemetry_temp],
                       a=[int(round(v * 10)) for v in d.ambient_temp],
                       m=[int(i) for i, v in enumerate(d.is_missing) if v])
data = dict(ships=ships, series=series, tiers=TIERS)

# ---- headline numbers (also printed) ----
n = len(shp); red = int((shp.worst_category == "RED").sum())
miss_rows = int(tel.is_missing.sum())
mean_miss = tel.loc[tel.is_missing, "PTRS"].mean(); mean_real = tel.loc[~tel.is_missing, "PTRS"].mean()
uplift = shp.cost_multiplier.mean() - 1
print(f"shipments {n} | RED {red} | missing readings {miss_rows} | risk {mean_miss:.3f} vs {mean_real:.3f} | cost uplift {uplift:.1%}")
data["kpi"] = dict(miss_rows=miss_rows, rows=len(tel), mean_miss=round(float(mean_miss), 3), mean_real=round(float(mean_real), 3))

# ---- static charts ----
NAVY, SLATE, CREAM, BURG = "#142841", "#798DA6", "#FFEED2", "#490B1A"
TCOL = {"GREEN": "#B9C6D6", "YELLOW": SLATE, "ORANGE": "#3F5A7C", "RED": BURG}
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": SLATE})
cnt = shp.worst_category.value_counts().reindex(TIERS).fillna(0).astype(int)

fig, ax = plt.subplots(figsize=(7, 4))
bars = ax.bar(TIERS, cnt.values, color=[TCOL[t] for t in TIERS])
for b_, v in zip(bars, cnt.values): ax.text(b_.get_x() + b_.get_width() / 2, v + 4, str(v), ha="center", color=NAVY, fontweight="bold")
ax.set_ylabel("Shipments"); ax.set_title("Shipments by risk tier (n = 500, synthetic)", loc="left", color=NAVY, fontweight="bold")
fig.tight_layout(); fig.savefig(OUT / "charts" / "risk_tier_distribution.png", dpi=160); plt.close(fig)

bc = shp[shp.basis != "not_red"].basis.value_counts()
parts = [("missing_only", "All RED hours on\nmissing (substituted) readings", BURG, "white"),
         ("mixed", "Mixed", SLATE, "white"), ("real_only", "Real readings only", "#B9C6D6", NAVY)]
fig, ax = plt.subplots(figsize=(8, 2.8)); left = 0
for k, lab, col, tc in parts:
    v = int(bc.get(k, 0)); ax.barh(0, v, left=left, color=col, edgecolor="white")
    ax.text(left + v / 2, 0, str(v), ha="center", va="center", color=tc, fontsize=20, fontweight="bold")
    ax.text(left + v / 2, -0.62, lab, ha="center", va="top", fontsize=10, color=NAVY); left += v
ax.set_xlim(0, left); ax.set_ylim(-1.3, 0.6); ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_xlabel(f"RED shipments (total {left})"); ax.set_title("What are the RED flags made of?", loc="left", color=NAVY, fontweight="bold")
fig.tight_layout(); fig.savefig(OUT / "charts" / "red_flag_basis.png", dpi=160); plt.close(fig)

def shipment_chart(sid, fname, note):
    s = tel[tel.shipment_id == sid].reset_index(drop=True); lo, hi = 2, 8
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.axhspan(lo, hi, color=SLATE, alpha=0.3, lw=0, label="Allowed 2-8 °C")
    ax.plot(s.ambient_temp, color=SLATE, lw=2, label="Outside air")
    ok = s[~s.is_missing]; ax.plot(ok.index, ok.telemetry_temp, color=NAVY, lw=2, marker="o", ms=3, label="Sensor reading")
    mi = s[s.is_missing]
    if len(mi): ax.scatter(mi.index, mi.telemetry_temp, s=130, facecolor="white", edgecolor=BURG, lw=2.5, zorder=5, label="Missing reading, filled with air temp")
    top = ok.telemetry_temp.idxmax(); 
    if ok.telemetry_temp.max() > 12: ax.annotate(f"{ok.telemetry_temp.max():.1f} °C", (top, ok.telemetry_temp.max()), (top - 14, ok.telemetry_temp.max() + 3), arrowprops=dict(arrowstyle="-", color=NAVY), color=NAVY, fontweight="bold")
    ax.set_xlabel("Hour of transit"); ax.set_ylabel("Temperature (°C)"); ax.set_ylim(0, 45)
    ax.set_title(note, loc="left", color=NAVY, fontweight="bold", fontsize=12); ax.legend(frameon=False, fontsize=9, loc="center left", bbox_to_anchor=(0, 0.62))
    fig.tight_layout(); fig.savefig(OUT / "charts" / fname, dpi=160); plt.close(fig)
shipment_chart("S0131", "shipment_S0131.png", "S0131 (vaccine): 54 of 56 readings in range, one real spike at hour 47")
shipment_chart("S0020", "shipment_S0020.png", "S0020 (insulin): one missing reading filled with air temperature")

cities = sorted(set(shp.origin_city.map(short)) | set(shp.destination_city.map(short)))
pv = shp.assign(r=(shp.worst_category == "RED").astype(int), o=shp.origin_city.map(short), d=shp.destination_city.map(short))
share = pv.groupby(["o", "d"]).r.mean().unstack().reindex(index=cities, columns=cities)
rn = pv.groupby(["o", "d"]).size(); NMIN, NMAX = int(rn.min()), int(rn.max())
fig, ax = plt.subplots(figsize=(9, 7))
im = ax.imshow(share.values, cmap="Blues", vmin=0, vmax=1)
ax.set_xticks(range(len(cities)), cities, rotation=60, ha="right"); ax.set_yticks(range(len(cities)), cities)
ax.set_xlabel("Destination"); ax.set_ylabel("Origin"); ax.spines[:].set_visible(False)
cb = fig.colorbar(im, ax=ax, shrink=0.7); cb.set_label("Share of shipments RED")
ax.set_title(f"Route risk: share of RED shipments ({NMIN}-{NMAX} shipments per route)", loc="left", color=NAVY, fontweight="bold")
fig.tight_layout(); fig.savefig(OUT / "charts" / "route_red_share.png", dpi=160); plt.close(fig)

# ---- interactive page ----
tpl = (OUT / "template.html").read_text(encoding="utf-8")
html = tpl.replace("__NRANGE__", f"{NMIN} to {NMAX}").replace("__DATA__", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
(OUT / "index.html").write_text(html, encoding="utf-8")
print("wrote dashboard/index.html", round((OUT / "index.html").stat().st_size / 1024), "KB")
