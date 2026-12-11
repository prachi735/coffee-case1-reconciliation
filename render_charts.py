"""Generate Case 1 SVG charts directly from SQLite query outputs."""
import argparse
import csv
import math
import sqlite3
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
DEFAULT_ANALYST_DIR = ROOT / "data" / "analyst"
DEFAULT_SQL_DIR = ROOT / "sql"
DEFAULT_ASSETS_DIR = ROOT / "assets"

CSV_TABLES = {
    "orders": "shopify_orders.csv",
    "google": "google_ads.csv",
    "impressions": "meta_impression.csv",
    "conversions": "meta_conversion.csv",
}


def load_analyst_db(analyst_dir: Path, sql_dir: Path) -> sqlite3.Connection:
    """Load analyst CSVs into an in-memory SQLite DB and create shared views."""
    db = sqlite3.connect(":memory:")
    for table, filename in CSV_TABLES.items():
        with (analyst_dir / filename).open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames
            if not fields:
                raise ValueError(f"Missing CSV header in {analyst_dir / filename}")
            cols = ", ".join(f'"{name}"' for name in fields)
            placeholders = ", ".join("?" for _ in fields)
            db.execute(f"CREATE TABLE {table} ({cols})")
            db.executemany(
                f"INSERT INTO {table} VALUES ({placeholders})",
                ([row[name] for name in fields] for row in reader),
            )
    db.executescript((sql_dir / "order_classification.sql").read_text(encoding="utf-8"))
    return db


def fetch_chart_data(analyst_dir: Path, sql_dir: Path) -> tuple[dict, list[dict]]:
    """Run memo_metrics.sql and daily_metrics.sql and return typed row dicts."""
    db = load_analyst_db(analyst_dir, sql_dir)
    try:
        cur = db.execute((sql_dir / "memo_metrics.sql").read_text(encoding="utf-8"))
        metrics = dict(zip([d[0] for d in cur.description], cur.fetchone()))

        cur = db.execute((sql_dir / "daily_metrics.sql").read_text(encoding="utf-8"))
        daily_cols = [d[0] for d in cur.description]
        daily = [dict(zip(daily_cols, row)) for row in cur.fetchall()]
    finally:
        db.close()
    return metrics, daily


def fmt_signed(value: int) -> str:
    return f"+{value}" if value > 0 else str(value)


def fmt_coord(value: float) -> str:
    text = f"{value:.1f}"
    return text[:-2] if text.endswith(".0") else text


def render_waterfall_svg(metrics: dict) -> str:
    """Render the Raw-to-Aligned reconciliation waterfall strictly from SQL metrics."""
    recorded = metrics["recorded_orders"]
    booked = metrics["booked_orders"]
    raw_claims = metrics["google_as_reported"] + metrics["meta_as_reported"]
    aligned_claims = metrics["google_aligned"] + metrics["meta_aligned"]
    google_delta = metrics["google_aligned"] - metrics["google_as_reported"]
    meta_delta = metrics["meta_aligned"] - metrics["meta_as_reported"]

    raw_gap = metrics["raw_gap"]
    x_adj = metrics["date_adjustment_x"]
    y_adj = metrics["eligibility_adjustment_y"]
    aligned_gap = metrics["aligned_gap"]
    subtotal_after_x = raw_gap + x_adj

    values = [0, raw_gap, subtotal_after_x, aligned_gap]
    y_min = min(-40, math.floor(min(values) / 20) * 20)
    y_max = max(140, math.ceil(max(values) / 20) * 20)
    plot_top, plot_bottom = 110.0, 362.0
    scale = (plot_bottom - plot_top) / (y_max - y_min)

    def y_of(val: float) -> float:
        return plot_bottom - (val - y_min) * scale

    zero_y = y_of(0)
    grid_lines = []
    y_labels = []
    for tick in range(y_min, y_max + 1, 20):
        ty = fmt_coord(y_of(tick))
        if tick != 0:
            grid_lines.append(f'    <line x1="88" y1="{ty}" x2="880" y2="{ty}"/>')
        label = f"+{tick}" if tick > 0 else str(tick)
        y_labels.append(f'    <text x="78" y="{fmt_coord(y_of(tick) + 4)}">{label}</text>')

    bar1_top, bar1_bottom = min(y_of(0), y_of(raw_gap)), max(y_of(0), y_of(raw_gap))
    bar2_top, bar2_bottom = min(y_of(raw_gap), y_of(subtotal_after_x)), max(y_of(raw_gap), y_of(subtotal_after_x))
    bar3_top, bar3_bottom = min(y_of(subtotal_after_x), y_of(aligned_gap)), max(y_of(subtotal_after_x), y_of(aligned_gap))
    bar4_top, bar4_bottom = min(y_of(0), y_of(aligned_gap)), max(y_of(0), y_of(aligned_gap))

    subtotal_y = fmt_coord(min(y_of(raw_gap), y_of(subtotal_after_x)) - 10)
    x_label_y = fmt_coord(bar2_bottom + 20 if x_adj < 0 else bar2_top - 10)
    y_label_y = fmt_coord(bar3_top - 10)
    raw_label_y = fmt_coord(bar1_top - 10)
    aligned_label_y = fmt_coord(bar4_top - 10)

    subtitle = escape(
        f"Modest raw gap ({fmt_signed(raw_gap)}) masks two larger opposing effects: "
        f"date-basis shift ({fmt_signed(x_adj)}) and finance exclusions ({fmt_signed(y_adj)})"
    )
    elig_sub = escape(
        f"{metrics['excluded_test']} test + {metrics['excluded_unpaid']} unpaid + "
        f"{metrics['excluded_early_cancel']} early cancel"
    )
    footer = escape(
        f"Reconciliation identity: Raw gap ({fmt_signed(raw_gap)}) + "
        f"Date-basis shift ({fmt_signed(x_adj)}) + "
        f"Eligibility adjustment ({fmt_signed(y_adj)}) = "
        f"Aligned gap ({fmt_signed(aligned_gap)})."
    )

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 460" width="920" height="460" role="img" aria-labelledby="title desc">',
        '  <title id="title">November 2025 Purchase Reconciliation Waterfall</title>',
        f'  <desc id="desc">Waterfall chart bridging the Raw Gap ({fmt_signed(raw_gap)}) through Date-Basis Shift ({fmt_signed(x_adj)}) and Eligibility Exclusions ({fmt_signed(y_adj)}) to the Aligned Gap ({fmt_signed(aligned_gap)}).</desc>',
        '  <style>',
        '    .font { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }',
        '    .title { font-size: 20px; font-weight: 700; fill: #0f172a; }',
        '    .subtitle { font-size: 13px; fill: #475569; }',
        '    .axis-label { font-size: 12px; fill: #64748b; }',
        '    .bar-title { font-size: 13px; font-weight: 600; fill: #0f172a; }',
        '    .bar-sub { font-size: 11px; fill: #475569; }',
        '    .val-pos { font-size: 15px; font-weight: 700; fill: #0f172a; }',
        '    .val-neg { font-size: 15px; font-weight: 700; fill: #b91c1c; }',
        '    .val-add { font-size: 15px; font-weight: 700; fill: #0369a1; }',
        '    .footer { font-size: 11.5px; fill: #475569; }',
        '    .legend-text { font-size: 12px; fill: #334155; }',
        '  </style>',
        '',
        '  <!-- Card background -->',
        '  <rect x="0.5" y="0.5" width="919" height="459" rx="12" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>',
        '',
        '  <!-- Header -->',
        '  <text x="40" y="38" class="font title">November 2025 Purchase Reconciliation Waterfall</text>',
        f'  <text x="40" y="59" class="font subtitle">{subtitle}</text>',
        '',
        '  <!-- Legend -->',
        '  <rect x="40" y="75" width="12" height="12" rx="2" fill="#334155"/>',
        '  <text x="58" y="85" class="font legend-text">Gap total</text>',
        '  <rect x="145" y="75" width="12" height="12" rx="2" fill="#dc2626"/>',
        '  <text x="163" y="85" class="font legend-text">Negative adjustment (date shift)</text>',
        '  <rect x="380" y="75" width="12" height="12" rx="2" fill="#0284c7"/>',
        '  <text x="398" y="85" class="font legend-text">Positive adjustment (eligibility exclusions)</text>',
        '',
        '  <!-- Gridlines -->',
        '  <g stroke="#e2e8f0" stroke-width="1">',
        *grid_lines,
        '  </g>',
        '  <!-- Zero baseline -->',
        f'  <line x1="88" y1="{fmt_coord(zero_y)}" x2="880" y2="{fmt_coord(zero_y)}" stroke="#64748b" stroke-width="1.5"/>',
        '',
        '  <!-- Y-axis labels -->',
        '  <g class="font axis-label" text-anchor="end">',
        *y_labels,
        '  </g>',
        '  <text x="26" y="236" class="font axis-label" text-anchor="middle" transform="rotate(-90 26 236)">Excess claims over orders</text>',
        '',
        '  <!-- Waterfall connector lines -->',
        '  <g stroke="#94a3b8" stroke-width="1.5" stroke-dasharray="4 4">',
        f'    <line x1="265" y1="{fmt_coord(y_of(raw_gap))}" x2="345" y2="{fmt_coord(y_of(raw_gap))}"/>',
        f'    <line x1="455" y1="{fmt_coord(y_of(subtotal_after_x))}" x2="535" y2="{fmt_coord(y_of(subtotal_after_x))}"/>',
        f'    <line x1="645" y1="{fmt_coord(y_of(aligned_gap))}" x2="725" y2="{fmt_coord(y_of(aligned_gap))}"/>',
        '  </g>',
        '',
        '  <!-- Bar 1: Raw Gap -->',
        f'  <rect x="155" y="{fmt_coord(bar1_top)}" width="110" height="{fmt_coord(bar1_bottom - bar1_top)}" rx="4" fill="#334155"/>',
        f'  <text x="210" y="{raw_label_y}" class="font val-pos" text-anchor="middle">{fmt_signed(raw_gap)}</text>',
        '',
        '  <!-- Bar 2: Date-Basis Shift -->',
        f'  <rect x="345" y="{fmt_coord(bar2_top)}" width="110" height="{fmt_coord(bar2_bottom - bar2_top)}" rx="4" fill="#dc2626"/>',
        f'  <text x="400" y="{x_label_y}" class="font val-neg" text-anchor="middle">{fmt_signed(x_adj)}</text>',
        f'  <text x="400" y="{subtotal_y}" class="font bar-sub" text-anchor="middle">Subtotal after X: {fmt_signed(subtotal_after_x)}</text>',
        '',
        '  <!-- Bar 3: Eligibility Exclusions -->',
        f'  <rect x="535" y="{fmt_coord(bar3_top)}" width="110" height="{fmt_coord(bar3_bottom - bar3_top)}" rx="4" fill="#0284c7"/>',
        f'  <text x="590" y="{y_label_y}" class="font val-add" text-anchor="middle">{fmt_signed(y_adj)}</text>',
        '',
        '  <!-- Bar 4: Aligned Gap -->',
        f'  <rect x="725" y="{fmt_coord(bar4_top)}" width="110" height="{fmt_coord(bar4_bottom - bar4_top)}" rx="4" fill="#0f172a"/>',
        f'  <text x="780" y="{aligned_label_y}" class="font val-pos" text-anchor="middle">{fmt_signed(aligned_gap)}</text>',
        '',
        '  <!-- X-axis category labels -->',
        '  <g class="font" text-anchor="middle">',
        '    <text x="210" y="384" class="bar-title">Raw Gap</text>',
        f'    <text x="210" y="400" class="bar-sub">{raw_claims} claims - {recorded} recorded</text>',
        '',
        '    <text x="400" y="384" class="bar-title">Date-Basis Shift (X)</text>',
        f'    <text x="400" y="400" class="bar-sub">Google {fmt_signed(google_delta)}, Meta {fmt_signed(meta_delta)}</text>',
        '',
        '    <text x="590" y="384" class="bar-title">Eligibility Rules (Y)</text>',
        f'    <text x="590" y="400" class="bar-sub">{elig_sub}</text>',
        '',
        '    <text x="780" y="384" class="bar-title">Aligned Gap</text>',
        f'    <text x="780" y="400" class="bar-sub">{aligned_claims} claims - {booked} booked</text>',
        '  </g>',
        '',
        '  <!-- Footer -->',
        '  <line x1="40" y1="422" x2="880" y2="422" stroke="#e2e8f0" stroke-width="1"/>',
        f'  <text x="40" y="443" class="font footer">{footer}</text>',
        '</svg>',
    ]
    return "\n".join(lines) + "\n"


def render_daily_overlap_svg(metrics: dict, daily: list[dict]) -> str:
    """Render the daily claims, recorded orders, and overlap bounds chart from SQL."""
    recorded_total = metrics["recorded_orders"]
    booked_total = metrics["booked_orders"]
    google_total = metrics["google_aligned"]
    meta_total = metrics["meta_aligned"]
    combined_total = google_total + meta_total
    lower_total = metrics["overlap_lower"]
    upper_total = metrics["overlap_upper"]
    distinct_min = combined_total - upper_total
    distinct_max = combined_total - lower_total

    max_val = max(
        max(row["recorded"] for row in daily),
        max(row["combined_claims"] for row in daily),
    )
    y_top_val = max(70, math.ceil(max_val / 10) * 10)
    plot_top, plot_bottom = 110.0, 390.0
    scale = (plot_bottom - plot_top) / y_top_val

    def y_of(val: int) -> float:
        return plot_bottom - val * scale

    def x_of(idx: int) -> int:
        return 80 + idx * 29

    grid_lines = []
    y_labels = []
    for tick in range(0, y_top_val + 1, 10):
        ty = fmt_coord(y_of(tick))
        if tick > 0:
            grid_lines.append(f'    <line x1="72" y1="{ty}" x2="935" y2="{ty}"/>')
        y_labels.append(f'    <text x="64" y="{fmt_coord(y_of(tick) + 4)}">{tick}</text>')

    bf_idx = next(i for i, row in enumerate(daily) if row["day"] == "2025-11-28")
    bf_row = daily[bf_idx]
    bf_x = x_of(bf_idx)

    tick_indices = [0, 4, 9, 14, 19, 24, bf_idx, 29]
    x_ticks = []
    for idx in tick_indices:
        day_num = int(daily[idx]["day"].split("-")[2])
        x = x_of(idx)
        if idx == bf_idx:
            x_ticks.append(f'    <line x1="{x}" y1="390" x2="{x}" y2="396" stroke="#d97706" stroke-width="1.5"/>')
            x_ticks.append(f'    <text x="{x}" y="413" fill="#92400e" font-weight="600">Nov {day_num}</text>')
        else:
            x_ticks.append(f'    <line x1="{x}" y1="390" x2="{x}" y2="396" stroke="#64748b"/>')
            x_ticks.append(f'    <text x="{x}" y="413">Nov {day_num}</text>')

    upper_pts = [f"{x_of(i)},{fmt_coord(y_of(r['overlap_upper']))}" for i, r in enumerate(daily)]
    lower_pts = [f"{x_of(i)},{fmt_coord(y_of(r['overlap_lower']))}" for i, r in enumerate(daily)]
    band_pts = " ".join(upper_pts + list(reversed(lower_pts)))
    claims_pts = " ".join(f"{x_of(i)},{fmt_coord(y_of(r['combined_claims']))}" for i, r in enumerate(daily))
    orders_pts = " ".join(f"{x_of(i)},{fmt_coord(y_of(r['recorded']))}" for i, r in enumerate(daily))

    order_circles = []
    claim_circles = []
    for i, r in enumerate(daily):
        cx = x_of(i)
        order_r = "3.8" if i == bf_idx else "2.8"
        claim_r = "3.4" if i == bf_idx else "2.5"
        order_circles.append(f'<circle cx="{cx}" cy="{fmt_coord(y_of(r["recorded"]))}" r="{order_r}"/>')
        claim_circles.append(f'<circle cx="{cx}" cy="{fmt_coord(y_of(r["combined_claims"]))}" r="{claim_r}"/>')

    bf_callout = escape(
        f"{bf_row['recorded']} recorded · {bf_row['combined_claims']} claims · "
        f"bounds [{bf_row['overlap_lower']}, {bf_row['overlap_upper']}]"
    )
    footer = escape(
        f"Monthly totals (Nov 1–30, America/New_York): Recorded = {recorded_total} · "
        f"Booked = {booked_total} · Google = {google_total} · Meta = {meta_total} · "
        f"Feasible overlap = [{lower_total}, {upper_total}] · "
        f"Distinct credited orders = {distinct_min}–{distinct_max}."
    )

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 500" width="980" height="500" role="img" aria-labelledby="title desc">',
        '  <title id="title">November 2025 Daily Claims, Recorded Orders and Overlap Bounds</title>',
        '  <desc id="desc">Line and band chart for November 1 to 30, 2025 showing daily Shopify recorded orders, combined Google and Meta conversion-date claims, Black Friday highlight on November 28, and the daily overlap bounds [L_d, U_d].</desc>',
        '  <style>',
        '    .font { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }',
        '    .title { font-size: 20px; font-weight: 700; fill: #0f172a; }',
        '    .subtitle { font-size: 13px; fill: #475569; }',
        '    .axis-label { font-size: 12px; fill: #64748b; }',
        '    .legend-text { font-size: 12px; fill: #334155; }',
        '    .callout { font-size: 11.5px; font-weight: 600; fill: #92400e; }',
        '    .callout-sub { font-size: 11px; fill: #78350f; }',
        '    .footer { font-size: 11.5px; fill: #475569; }',
        '  </style>',
        '',
        '  <!-- Card background -->',
        '  <rect x="0.5" y="0.5" width="979" height="499" rx="12" fill="#ffffff" stroke="#e2e8f0" stroke-width="1"/>',
        '',
        '  <!-- Header -->',
        '  <text x="40" y="38" class="font title">November 2025 Daily Claims, Recorded Orders &amp; Overlap Bounds</text>',
        '  <text x="40" y="59" class="font subtitle">Conversion-date claims (Google + Meta) vs. Shopify recorded orders (S_d), with daily feasible overlap [L_d, U_d]</text>',
        '',
        '  <!-- Legend -->',
        '  <g class="font legend-text">',
        '    <line x1="40" y1="84" x2="64" y2="84" stroke="#0f172a" stroke-width="2.6"/>',
        '    <circle cx="52" cy="84" r="3" fill="#0f172a"/>',
        f'    <text x="72" y="88">Shopify recorded orders (S = {recorded_total})</text>',
        '',
        '    <line x1="290" y1="84" x2="314" y2="84" stroke="#ea580c" stroke-width="2.4"/>',
        '    <circle cx="302" cy="84" r="3" fill="#ea580c"/>',
        f'    <text x="322" y="88">Google + Meta conv.-date claims (G + M = {combined_total})</text>',
        '',
        '    <rect x="615" y="77" width="16" height="14" rx="2" fill="#0ea5e9" fill-opacity="0.22" stroke="#0284c7" stroke-width="1.2" stroke-dasharray="3 2"/>',
        f'    <text x="639" y="88">Daily overlap bounds [L, U] = [{lower_total}, {upper_total}]</text>',
        '  </g>',
        '',
        f'  <!-- Black Friday highlight column (Nov 28, x = {bf_x}) -->',
        f'  <rect x="{bf_x - 14}" y="110" width="28" height="280" fill="#fef3c7" fill-opacity="0.75"/>',
        f'  <line x1="{bf_x}" y1="110" x2="{bf_x}" y2="390" stroke="#d97706" stroke-width="1" stroke-dasharray="4 3"/>',
        '',
        '  <!-- Horizontal gridlines -->',
        '  <g stroke="#e2e8f0" stroke-width="1">',
        *grid_lines,
        '  </g>',
        '  <line x1="72" y1="390" x2="935" y2="390" stroke="#64748b" stroke-width="1.4"/>',
        '',
        '  <!-- Y-axis ticks & labels -->',
        '  <g class="font axis-label" text-anchor="end">',
        *y_labels,
        '  </g>',
        '  <text x="26" y="250" class="font axis-label" text-anchor="middle" transform="rotate(-90 26 250)">Orders / Claims per day</text>',
        '',
        '  <!-- X-axis day tick marks and labels -->',
        '  <g class="font axis-label" text-anchor="middle">',
        *x_ticks,
        '  </g>',
        '',
        '  <!-- Shaded daily overlap band [L_d, U_d] -->',
        f'  <polygon fill="#0ea5e9" fill-opacity="0.20" points="{band_pts}"/>',
        '',
        '  <!-- Upper bound U_d -->',
        f'  <polyline fill="none" stroke="#0284c7" stroke-width="1.6" stroke-dasharray="4 3" points="{" ".join(upper_pts)}"/>',
        '',
        '  <!-- Lower bound L_d -->',
        f'  <polyline fill="none" stroke="#0369a1" stroke-width="1.6" points="{" ".join(lower_pts)}"/>',
        '',
        '  <!-- Google + Meta conversion-date claims (g_d + m_d) -->',
        f'  <polyline fill="none" stroke="#ea580c" stroke-width="2.3" points="{claims_pts}"/>',
        '',
        '  <!-- Shopify recorded orders (S_d) -->',
        f'  <polyline fill="none" stroke="#0f172a" stroke-width="2.6" points="{orders_pts}"/>',
        '',
        '  <!-- Markers for Shopify recorded orders -->',
        '  <g fill="#0f172a">',
        *(f"    {c}" for c in order_circles),
        '  </g>',
        '',
        '  <!-- Markers for Platform claims -->',
        '  <g fill="#ea580c">',
        *(f"    {c}" for c in claim_circles),
        '  </g>',
        '',
        '  <!-- Black Friday annotation -->',
        '  <g class="font" text-anchor="end">',
        f'    <text x="{bf_x - 21}" y="128" class="callout">Black Friday (Nov 28)</text>',
        f'    <text x="{bf_x - 21}" y="144" class="callout-sub">{bf_callout}</text>',
        '  </g>',
        '',
        '  <!-- Footer -->',
        '  <line x1="40" y1="452" x2="935" y2="452" stroke="#e2e8f0" stroke-width="1"/>',
        f'  <text x="40" y="473" class="font footer">{footer}</text>',
        '</svg>',
    ]
    return "\n".join(lines) + "\n"


def render_all(
    analyst_dir: Path = DEFAULT_ANALYST_DIR,
    sql_dir: Path = DEFAULT_SQL_DIR,
) -> dict[str, str]:
    """Render both Case 1 SVG charts from SQLite outputs."""
    metrics, daily = fetch_chart_data(analyst_dir, sql_dir)
    return {
        "reconciliation-waterfall.svg": render_waterfall_svg(metrics),
        "daily-overlap-bounds.svg": render_daily_overlap_svg(metrics, daily),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analyst-dir", type=Path, default=DEFAULT_ANALYST_DIR)
    parser.add_argument("--sql-dir", type=Path, default=DEFAULT_SQL_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_ASSETS_DIR)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify committed SVG charts match SQL-generated output without modifying files",
    )
    args = parser.parse_args()

    rendered = render_all(args.analyst_dir, args.sql_dir)
    if args.check:
        mismatches = []
        for filename, content in rendered.items():
            target = args.out_dir / filename
            if not target.is_file() or target.read_text(encoding="utf-8") != content:
                mismatches.append(filename)
        if mismatches:
            print(f"SVG chart mismatch: {', '.join(mismatches)}", file=sys.stderr)
            sys.exit(1)
        print("All SVG charts match SQL-generated output.")
        return

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in rendered.items():
        (args.out_dir / filename).write_text(content, encoding="utf-8", newline="\n")
    print(f"Rendered {len(rendered)} SQL-driven SVG charts to {args.out_dir}")


if __name__ == "__main__":
    main()
