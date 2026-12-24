"""Build the one-page HTML quality scorecard (Stage D).

Reads the persistent run-history (data/processed/run_history.duckdb) and the
latest check run inside it, then writes a single self-contained HTML file to
docs/scorecard.html. No external libraries are loaded: the trend is drawn with
small inline SVG sparklines so the page works offline.

What the page shows:
  1. a header line with the latest run and the overall pass rate,
  2. a table with one row per check: category, severity, the latest offending
     count / total / rate, the pass rate for that check across all runs, and a
     sparkline of its offending count run over run,
  3. a short trend table listing every run and how many error-level checks failed.

Every number comes from the data. Nothing is hardcoded. The data is synthetic
CMS DE-SynPUF, which the page states plainly.

Status rule (same as record_run.py): an error-level check fails when it finds
anything; warn-level checks are informational and always pass.
"""

import os
from datetime import datetime
from html import escape

import duckdb

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HISTORY_DB = os.path.join(ROOT, "data", "processed", "run_history.duckdb")
HISTORY_CSV = os.path.join(ROOT, "outputs", "tables", "run_history.csv")
FRAMEWORK_SQL = os.path.join(ROOT, "sql", "framework")
OUT_HTML = os.path.join(ROOT, "docs", "scorecard.html")


def read_sql(name):
    with open(os.path.join(FRAMEWORK_SQL, name), "r", encoding="utf-8") as f:
        return f.read()


def load_history():
    """Return the run-history rows. Prefer the duckdb file, fall back to the csv.

    The csv fallback is what CI and a fresh clone use, since run_history.duckdb is
    gitignored but the csv is committed.
    """
    if os.path.exists(HISTORY_DB):
        con = duckdb.connect(HISTORY_DB, read_only=True)
        rows = con.execute(read_sql("run_history_dump.sql")).fetchall()
        con.close()
        return rows
    if os.path.exists(HISTORY_CSV):
        con = duckdb.connect()
        rows = con.execute(read_sql("run_history_read_csv.sql").format(path=HISTORY_CSV)).fetchall()
        con.close()
        return rows
    raise SystemExit("no run history found. run: make record-run")


def ordered_runs(rows):
    """Distinct runs oldest to newest, as (run_id, run_timestamp, dataset_label)."""
    seen = {}
    for r in rows:
        run_id, ts, label = r[0], r[1], r[2]
        seen[run_id] = (ts, label)
    return sorted(((rid, ts, label) for rid, (ts, label) in seen.items()), key=lambda x: x[1])


def sparkline(values):
    """A tiny inline SVG line of the offending counts, scaled to its own max."""
    if not values:
        return ""
    width, height = 120, 28
    top = max(values)
    n = len(values)
    step = width / (n - 1) if n > 1 else 0
    points = []
    for i, v in enumerate(values):
        x = i * step
        # 0 at the bottom, max at the top, with a little padding
        y = height - 4 - (v / top * (height - 8) if top > 0 else 0)
        points.append(f"{x:.1f},{y:.1f}")
    line = " ".join(points)
    dots = "".join(
        f'<circle cx="{p.split(",")[0]}" cy="{p.split(",")[1]}" r="2" fill="#2563eb" />'
        for p in points
    )
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="1.5" points="{line}" />'
        f"{dots}</svg>"
    )


def build_rows(rows, runs):
    """Per check: latest values plus the offending series across runs."""
    run_order = [r[0] for r in runs]
    latest_run = run_order[-1]

    checks = {}
    for r in rows:
        (run_id, _ts, _label, check_name, category, severity,
         n_off, n_total, rate, status) = r
        c = checks.setdefault(check_name, {
            "category": category,
            "severity": severity,
            "series": {},
            "status": {},
        })
        c["series"][run_id] = n_off
        c["status"][run_id] = status
        if run_id == latest_run:
            c["latest"] = (n_off, n_total, rate, status)

    out = []
    for check_name, c in checks.items():
        series = [c["series"].get(rid, 0) for rid in run_order]
        statuses = [c["status"].get(rid) for rid in run_order if rid in c["status"]]
        n_pass = sum(1 for s in statuses if s == "pass")
        pass_rate = n_pass / len(statuses) if statuses else 0.0
        latest = c.get("latest", (0, 0, 0.0, "pass"))
        out.append({
            "check_name": check_name,
            "category": c["category"],
            "severity": c["severity"],
            "series": series,
            "pass_rate": pass_rate,
            "latest_off": latest[0],
            "latest_total": latest[1],
            "latest_rate": latest[2],
            "latest_status": latest[3],
        })
    out.sort(key=lambda x: (x["category"], x["check_name"]))
    return out


def render(check_rows, runs, rows):
    latest = runs[-1]
    latest_label = latest[2]
    latest_ts = latest[1]
    if isinstance(latest_ts, str):
        latest_ts_text = latest_ts
    else:
        latest_ts_text = latest_ts.strftime("%Y-%m-%d %H:%M")

    # overall pass rate on the latest run
    latest_checks = [c for c in check_rows]
    n_pass_latest = sum(1 for c in latest_checks if c["latest_status"] == "pass")
    overall_pass = n_pass_latest / len(latest_checks) if latest_checks else 0.0
    n_error_fail = sum(1 for c in latest_checks
                       if c["severity"] == "error" and c["latest_status"] == "fail")

    # per-run error failure counts for the trend table
    run_fail = {}
    for r in rows:
        run_id, status, severity = r[0], r[9], r[5]
        run_fail.setdefault(run_id, 0)
        if severity == "error" and status == "fail":
            run_fail[run_id] += 1

    rows_html = []
    for c in check_rows:
        badge = "ok" if c["latest_status"] == "pass" else "fail"
        sev_class = "sev-error" if c["severity"] == "error" else "sev-warn"
        rows_html.append(
            "<tr>"
            f'<td class="mono">{escape(c["check_name"])}</td>'
            f'<td>{escape(c["category"])}</td>'
            f'<td class="{sev_class}">{escape(c["severity"])}</td>'
            f'<td class="num">{c["latest_off"]:,}</td>'
            f'<td class="num">{c["latest_total"]:,}</td>'
            f'<td class="num">{c["latest_rate"]:.4%}</td>'
            f'<td class="num">{c["pass_rate"]:.0%}</td>'
            f'<td class="status {badge}">{c["latest_status"]}</td>'
            f'<td>{sparkline(c["series"])}</td>'
            "</tr>"
        )

    trend_html = []
    for rid, ts, label in runs:
        ts_text = ts if isinstance(ts, str) else ts.strftime("%Y-%m-%d %H:%M")
        trend_html.append(
            "<tr>"
            f'<td class="mono">{escape(ts_text)}</td>'
            f'<td>{escape(label)}</td>'
            f'<td class="num">{run_fail.get(rid, 0)}</td>'
            "</tr>"
        )

    generated = datetime.now().strftime("%Y-%m-%d %H:%M")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Medicare Claims Data Quality Scorecard</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif; color: #1f2937;
         margin: 0; padding: 24px; background: #f8fafc; }}
  .wrap {{ max-width: 960px; margin: 0 auto; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .sub {{ color: #6b7280; font-size: 13px; margin-bottom: 16px; }}
  .cards {{ display: flex; gap: 12px; margin: 16px 0 20px; flex-wrap: wrap; }}
  .card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px;
           padding: 12px 16px; min-width: 150px; }}
  .card .big {{ font-size: 24px; font-weight: 600; }}
  .card .lbl {{ color: #6b7280; font-size: 12px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff;
           border: 1px solid #e5e7eb; border-radius: 8px; overflow: hidden; }}
  th, td {{ padding: 8px 10px; font-size: 13px; text-align: left;
            border-bottom: 1px solid #f1f5f9; }}
  th {{ background: #f1f5f9; color: #374151; font-weight: 600; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td.mono {{ font-family: ui-monospace, Menlo, monospace; font-size: 12px; }}
  .sev-error {{ color: #b91c1c; font-weight: 600; }}
  .sev-warn {{ color: #92400e; }}
  .status {{ font-weight: 600; }}
  .status.ok {{ color: #15803d; }}
  .status.fail {{ color: #b91c1c; }}
  h2 {{ font-size: 15px; margin: 24px 0 8px; }}
  .note {{ color: #6b7280; font-size: 12px; margin-top: 16px; line-height: 1.5; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Medicare Claims Data Quality Scorecard</h1>
  <div class="sub">Latest run: <strong>{escape(latest_label)}</strong> at {escape(latest_ts_text)}
      &middot; generated {generated}</div>

  <div class="cards">
    <div class="card"><div class="big">{overall_pass:.0%}</div>
         <div class="lbl">checks passing (latest run)</div></div>
    <div class="card"><div class="big">{len(check_rows)}</div>
         <div class="lbl">checks tracked</div></div>
    <div class="card"><div class="big">{n_error_fail}</div>
         <div class="lbl">error-level failures (latest)</div></div>
    <div class="card"><div class="big">{len(runs)}</div>
         <div class="lbl">runs in history</div></div>
  </div>

  <h2>Checks (latest run)</h2>
  <table>
    <thead><tr>
      <th>check</th><th>category</th><th>severity</th>
      <th>offending</th><th>total</th><th>rate</th>
      <th>pass rate</th><th>status</th><th>trend</th>
    </tr></thead>
    <tbody>
      {''.join(rows_html)}
    </tbody>
  </table>

  <h2>Run history</h2>
  <table>
    <thead><tr><th>run</th><th>dataset</th><th>error-level failures</th></tr></thead>
    <tbody>
      {''.join(trend_html)}
    </tbody>
  </table>

  <div class="note">
    Pass rate is the share of recorded runs in which a check passed. Status rule:
    an error-level check fails when it finds anything (offending &gt; 0); warn-level
    checks are informational and always pass. The trend sparkline shows each check's
    offending count across runs, oldest on the left.<br />
    Data is synthetic CMS DE-SynPUF (not real patients). Counts reflect the
    synthetic structure and the planted-error detection runs, not production
    Medicare data.
  </div>
</div>
</body>
</html>
"""


def main():
    rows = load_history()
    runs = ordered_runs(rows)
    if not runs:
        raise SystemExit("run history is empty. run: make record-run")
    check_rows = build_rows(rows, runs)
    html = render(check_rows, runs, rows)

    os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"wrote {OUT_HTML}")
    print(f"  runs in history   {len(runs)}")
    print(f"  checks tracked    {len(check_rows)}")


if __name__ == "__main__":
    main()
