# DISTRIBUTION NOTE:
# reading_level (risk_category column): GREEN ~52%, YELLOW ~42%, ORANGE ~4%, RED ~2%
#   -> unit: individual hourly telemetry readings
# shipment_level (worst_category column): GREEN ~2%, YELLOW ~70%, ORANGE ~3%, RED ~24%
#   -> unit: per-shipment aggregated worst-case classification
# These are NOT interchangeable. Use shipment_level for operational decisions
# (protocol activation, cost impact) and reading_level for model diagnostics.

import os
import sys

import pandas as pd
import duckdb

sys.stdout.reconfigure(encoding="utf-8")

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_DIR, "data")
PROC_DIR = os.path.join(DATA_DIR, "processed")
os.makedirs(PROC_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "cold_chain.duckdb")


def print_header(title):
    print(f"\n{'=' * 80}\n  {title}\n{'=' * 80}")


def print_subheader(title):
    print(f"\n--- {title}")


# ── PROTOCOL DEFINITIONS ───────────────────────

PROTOCOLS = {
    ("RED", True): {
        "protocol": "حجر صحي إجباري — Quarantine Hold",
        "action": "عزل فوري عند الوصول. فحص ثبات الدواء (Stability Test) قبل الإفراج. إخطار الشركة المصنعة والمستورد. تفعيل مسار الإتلاف إن تأكد التلف.",
        "cost_multiplier": 2.5,
        "trigger": "PTRS > 0.50 OR أي قراءة >40°C لمنتج بارд",
    },
    ("RED", False): {
        "protocol": "فحص جودة عاجل — Urgent Quality Check",
        "action": "أخذ عينات عند الوصول. فحص فيزيائي-كيميائي سريع. تعليق التوزيع لحين نتيجة الفحص. إخطار المستلم النهائي بالتأخير المحتمل.",
        "cost_multiplier": 1.8,
        "trigger": "PTRS > 0.60 OR أي قراءة >50°C",
    },
    ("ORANGE", True): {
        "protocol": "تفعيل التبريد الاحتياطي — Backup Cooling",
        "action": "تشغيل نظام التبريد البديل. إعادة توجيه لأقرب مرفق تبريد مركزي. تقييم المسار المتبقي وإعادة جدولة التسليم.",
        "cost_multiplier": 1.5,
        "trigger": "PTRS 0.25-0.50 لمنتج بارд",
    },
    ("ORANGE", False): {
        "protocol": "مراقبة مكثفة — Enhanced Monitoring",
        "action": "فحص دوري كل 6 ساعات. تجهيز خيار النقل المبرد البديل. تنبيه فريق الجودة للمتابعة الحية.",
        "cost_multiplier": 1.3,
        "trigger": "PTRS 0.35-0.60 لمنتج عادي",
    },
    ("YELLOW", True): {
        "protocol": "مراقبة قياسية — Standard Watch",
        "action": "تنبيه فريق الجودة. تجهيز فحص عند الوصول (اختياري). لا تغيير في مسار التوزيع.",
        "cost_multiplier": 1.1,
        "trigger": "PTRS 0.08-0.25 لمنتج بارд",
    },
    ("YELLOW", False): {
        "protocol": "مراقبة قياسية — Standard Watch",
        "action": "تنبيه فريق الجودة. لا إجراءات إضافية مطلوبة.",
        "cost_multiplier": 1.05,
        "trigger": "PTRS 0.12-0.35 لمنتج عادي",
    },
    ("GREEN", True): {
        "protocol": "تسليم عادي — Normal Delivery",
        "action": "لا إجراءات إضافية. تسليم مباشر للمستلم.",
        "cost_multiplier": 1.0,
        "trigger": "PTRS < 0.08 للبارд",
    },
    ("GREEN", False): {
        "protocol": "تسليم عادي — Normal Delivery",
        "action": "لا إجراءات إضافية.",
        "cost_multiplier": 1.0,
        "trigger": "PTRS < 0.12 للعادي",
    },
}

SEVERITY = {"GREEN": 0, "YELLOW": 1, "ORANGE": 2, "RED": 3}
REV_SEV = {0: "GREEN", 1: "YELLOW", 2: "ORANGE", 3: "RED"}


def main():
    print_header("LAYER 4 - OUTPUT & VISUALISATION (Tableau-Ready)")
    con = duckdb.connect(DB_PATH)

    # ── 1. Load scored data ─────────────────────
    print_header("[1] Loading risk_scored + shipments")
    rs = con.execute("SELECT * FROM risk_scored").fetchdf()
    s_df = con.execute("SELECT * FROM logistics_shipments").fetchdf()
    print(f"  risk_scored: {len(rs)} rows")
    print(f"  shipments:   {len(s_df)} rows")

    # ── 2. TABLEAU ROUTE RISK MATRIX ────────────
    print_header("[2] Building route risk matrix")

    cat_ord = {"GREEN": 0, "YELLOW": 1, "ORANGE": 2, "RED": 3}
    rs["_cat_num"] = rs["risk_category"].map(cat_ord)

    # Per-route aggregation
    route = rs.groupby(["shipment_id", "destination_city"]).agg(
        max_cat=("_cat_num", "max"),
        max_ptrs=("PTRS", "max"),
        mean_ptrs=("PTRS", "mean"),
        total_hours=("recorded_at", "count"),
    ).reset_index()

    # Merge shipment origin
    route = route.merge(s_df[["shipment_id", "origin_city", "product_category", "cold_chain", "transit_hours"]],
                        on="shipment_id", how="left")

    route["max_cat_label"] = route["max_cat"].map(REV_SEV)
    route["risk_score"] = route["max_cat"] * 0.25 + route["mean_ptrs"] * 0.50 + route["max_ptrs"] * 0.25

    # Route matrix: aggregate to origin→destination level
    matrix = route.groupby(["origin_city", "destination_city"]).agg(
        total_shipments=("shipment_id", "count"),
        red_shipments=("max_cat", lambda x: (x >= 3).sum()),
        orange_shipments=("max_cat", lambda x: (x == 2).sum()),
        yellow_shipments=("max_cat", lambda x: (x == 1).sum()),
        green_shipments=("max_cat", lambda x: (x == 0).sum()),
        avg_ptrs=("mean_ptrs", "mean"),
        max_ptrs_route=("max_ptrs", "max"),
        avg_transit_hours=("transit_hours", "mean"),
        cold_chain_pct=("cold_chain", "mean"),
        avg_risk_score=("risk_score", "mean"),
    ).reset_index()

    # Percentages
    for col in ["red", "orange", "yellow", "green"]:
        matrix[f"{col}_pct"] = (matrix[f"{col}_shipments"] / matrix["total_shipments"] * 100).round(1)

    # Risk tier for heatmap (0-100 scale)
    matrix["heatmap_score"] = (matrix["avg_risk_score"] * 100).round(1)

    # Sort by risk
    matrix = matrix.sort_values("avg_risk_score", ascending=False).reset_index(drop=True)

    # Save
    matrix_path = os.path.join(PROC_DIR, "tableau_route_risk_matrix.csv")
    matrix.to_csv(matrix_path, index=False)
    print(f"  Saved: {matrix_path} ({len(matrix)} routes)")
    print(f"  Columns: {list(matrix.columns)}")
    print_subheader("Top 5 riskiest routes:")
    for _, r in matrix.head(5).iterrows():
        print(f"    {r['origin_city']:28s} -> {r['destination_city']:28s} | "
              f"shipments={r['total_shipments']:2d} | heatmap={r['heatmap_score']:5.1f} | "
              f"red={r['red_pct']:5.1f}% | avg_ptrs={r['avg_ptrs']:.3f}")

    # ── 3. TABLEAU OPERATIONAL PROTOCOLS ─────────
    print_header("[3] Building operational protocol table")

    # Per-shipment worst category
    ship_risk = route.groupby("shipment_id").agg(
        max_cat=("max_cat", "max"),
        max_ptrs=("max_ptrs", "max"),
        mean_ptrs=("mean_ptrs", "mean"),
    ).reset_index()

    ship_risk["worst_category"] = ship_risk["max_cat"].map(REV_SEV)

    protocols = ship_risk.merge(
        s_df[["shipment_id", "origin_city", "destination_city", "origin_country",
              "destination_country", "product_category", "cold_chain", "transit_hours",
              "is_uae_route"]],
        on="shipment_id", how="left"
    )

    # Map protocol
    def get_protocol(row):
        cat = row["worst_category"]
        cc = bool(row["cold_chain"])
        key = (cat, cc)
        p = PROTOCOLS.get(key, PROTOCOLS[("GREEN", False)])
        row["protocol_name"] = p["protocol"]
        row["protocol_action"] = p["action"]
        row["cost_multiplier"] = p["cost_multiplier"]
        row["trigger_condition"] = p["trigger"]
        return row

    protocols = protocols.apply(get_protocol, axis=1)

    # Flag for priority
    protocols["priority"] = protocols["worst_category"].map(
        {"RED": "Critical", "ORANGE": "High", "YELLOW": "Medium", "GREEN": "Low"}
    )

    # Sort: RED/ORANGE first
    protocols = protocols.sort_values("max_cat", ascending=False).reset_index(drop=True)

    # Save
    prot_path = os.path.join(PROC_DIR, "tableau_operational_protocols.csv")
    out_cols = ["shipment_id", "origin_city", "destination_city", "origin_country",
                "destination_country", "product_category", "cold_chain",
                "worst_category", "max_ptrs", "mean_ptrs", "transit_hours",
                "protocol_name", "protocol_action", "cost_multiplier",
                "trigger_condition", "priority"]
    protocols[out_cols].to_csv(prot_path, index=False)
    print(f"  Saved: {prot_path} ({len(protocols)} shipments)")
    print_subheader("Sample RED protocols:")
    for _, r in protocols[protocols["worst_category"] == "RED"].head(3).iterrows():
        print(f"    {r['shipment_id']} | {r['product_category']:15s} | {r['worst_category']:8s} | "
              f"PTRS={r['max_ptrs']:.3f} | {r['protocol_name'][:40]}")

    # ── 4. PROTOCOL COST IMPACT SUMMARY ─────────
    print_header("[4] Cost impact summary")
    cost_by_cat = protocols.groupby("worst_category").agg(
        shipments=("shipment_id", "count"),
        avg_multiplier=("cost_multiplier", "mean"),
    ).reset_index().sort_values("avg_multiplier", ascending=False)
    for _, r in cost_by_cat.iterrows():
        base = r["shipments"]
        mult = r["avg_multiplier"]
        added = (mult - 1.0) * 100
        print(f"    {r['worst_category']:8s}: {base:3d} shipments | cost_mult={mult:.2f}x | +{added:.0f}% operating cost")

    total_added = ((cost_by_cat["avg_multiplier"] - 1.0) * cost_by_cat["shipments"]).sum()
    total_ships = cost_by_cat["shipments"].sum()
    avg_waste = total_added / total_ships * 100 if total_ships else 0
    print(f"\n  Estimated operational cost increase vs baseline: +{avg_waste:.1f}%")
    print(f"  (Protocol-triggered interventions on {total_ships} shipments)")

    con.close()
    print_header("LAYER 4 - COMPLETE")


if __name__ == "__main__":
    main()
