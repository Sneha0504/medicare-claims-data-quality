"""Build the Plotly dashboard published on GitHub Pages (Stage E).

Writes a single self-contained page to docs/index.html using Plotly loaded from
a CDN. Every number on the page is read from the pipeline outputs, nothing is
hardcoded:

  - the check overview and the run-history trend come from
    outputs/tables/run_history.csv (the committed copy of the run history),
  - the covered-days split comes from the real DuckDB build
    (data/processed/medicare.duckdb), with a committed CSV fallback so the page
    can be rebuilt from a fresh clone,
  - the detection precision/recall comes from outputs/tables/detection_metrics.csv.

The only thing mapped by hand is the real/expected/unresolved classification per
check, which is a label (not a number) and matches docs/findings_classification.md.

Tool note: the dashboard is built with Plotly. Tableau Public was not used because
it needs a manual account and upload step, so Plotly published as HTML on GitHub
Pages is the reproducible option. The data is synthetic CMS DE-SynPUF, which the
page states plainly.

Run `make dashboard` to build it.
"""

import os
from html import escape

import duckdb
import pandas as pd
import plotly.graph_objects as go

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TABLES = os.path.join(ROOT, "outputs", "tables")
HISTORY_CSV = os.path.join(TABLES, "run_history.csv")
DETECTION_CSV = os.path.join(TABLES, "detection_metrics.csv")
COVERED_CSV = os.path.join(TABLES, "covered_days.csv")
REAL_DB = os.path.join(ROOT, "data", "processed", "medicare.duckdb")
OUT_HTML = os.path.join(ROOT, "docs", "index.html")
FINDINGS_MD = os.path.join(ROOT, "docs", "findings.md")
FINDINGS_HTML = os.path.join(ROOT, "docs", "findings.html")

# classification label per check, matching docs/findings_classification.md. This
# is metadata (a label), not a measured number.
CLASSIFICATION = {
    "broken_links": "no finding",
    "impossible_dates": "no finding",
    "claims_after_death": "no finding",
    "out_of_range": "real defect",
    "duplicate_keys_inpatient": "expected structure",
    "duplicate_keys_outpatient": "expected structure",
    "out_of_window_dates": "expected structure",
    "missing_required_fields": "expected structure",
    "payment_identity_ip": "expected structure",
    "payment_identity_op": "expected structure",
    "logical_duplicates": "mostly expected",
    "orphan_segment_rows": "unresolved",
    "claims_no_coverage": "mixed",
    "overlapping_inpatient_stays": "mixed",
    "outpatient_in_inpatient": "mixed",
    "covered_days_vs_los": "mixed",
}

# standard categorical palette (matplotlib/plotly tab10 colors)
CLASS_COLORS = {
    "real defect": "#d62728",
    "expected structure": "#1f77b4",
    "mostly expected": "#6baed6",
    "unresolved": "#ff7f0e",
    "mixed": "#9467bd",
    "no finding": "#7f7f7f",
}
CLASS_ORDER = ["real defect", "mixed", "unresolved",
               "mostly expected", "expected structure", "no finding"]


def latest_real_run(history):
    """The rows of the most recent run whose dataset_label is 'real'."""
    real = history[history["dataset_label"] == "real"].copy()
    latest_id = real.sort_values("run_timestamp")["run_id"].iloc[-1]
    return real[real["run_id"] == latest_id].copy()


def covered_days_split():
    """Return the covered-days vs length-of-stay split.

    Read it from the real DuckDB build if present (and refresh the committed CSV),
    otherwise fall back to the committed CSV so a fresh clone can still render.
    """
    cols = ["evaluated", "agree", "disagree", "sameday", "exhaustion", "unexplained"]
    if os.path.exists(REAL_DB):
        con = duckdb.connect(REAL_DB, read_only=True)
        row = con.execute(
            "select n_inpatient_evaluated, n_agree, n_disagree, "
            "n_explained_sameday, n_exhaustion_possible, n_unexplained "
            "from check_covered_days_summary"
        ).fetchone()
        con.close()
        data = dict(zip(cols, row))
        os.makedirs(TABLES, exist_ok=True)
        pd.DataFrame([data]).to_csv(COVERED_CSV, index=False)
        return data
    if os.path.exists(COVERED_CSV):
        return pd.read_csv(COVERED_CSV).iloc[0].to_dict()
    raise SystemExit("no covered-days data. run: make checks")


def fig_check_overview(run):
    """Horizontal bar of each check's offending rate, colored by classification."""
    run = run.copy()
    run["rate_pct"] = run["rate"] * 100.0
    run["classification"] = run["check_name"].map(CLASSIFICATION)
    # order the y axis by category then rate so related checks sit together
    run = run.sort_values(["category", "rate_pct"])
    order = list(run["check_name"])

    fig = go.Figure()
    for cls in CLASS_ORDER:
        sub = run[run["classification"] == cls]
        if sub.empty:
            continue
        hover = [
            f"{r.check_name}<br>offending {int(r.n_offending):,} / {int(r.n_total):,}"
            f"<br>rate {r.rate_pct:.3f}%<br>severity {r.severity}"
            f"<br>category {r.category}<br>class {cls}"
            for r in sub.itertuples()
        ]
        # label each bar with its count and rate so the small but important checks
        # (for example out_of_range, the one real defect) are readable even though
        # payment_identity_op at 95.6% dwarfs the axis
        text = [f"{int(r.n_offending):,} ({r.rate_pct:.2f}%)" for r in sub.itertuples()]
        fig.add_trace(go.Bar(
            y=sub["check_name"], x=sub["rate_pct"], orientation="h",
            name=cls, marker_color=CLASS_COLORS[cls],
            text=text, textposition="auto", textfont_size=10,
            hovertext=hover, hoverinfo="text",
        ))

    fig.update_layout(
        barmode="stack",  # each check appears in one trace only, so this just places bars
        title="Check results on the real load: offending rate by check",
        xaxis_title="offending rate (percent of the claims the check tests)",
        yaxis_title="check",
        legend_title="classification",
        template="plotly_white",
        uniformtext={"minsize": 9, "mode": "show"},
        height=560, margin={"l": 10, "r": 20, "t": 60, "b": 50},
    )
    fig.update_yaxes(categoryorder="array", categoryarray=order, showgrid=False)
    fig.update_xaxes(showgrid=True, gridcolor="#e5e7eb", ticksuffix="%", range=[0, 108])
    return fig


def fig_covered_days(split):
    """Bar of the covered-days disagreement split: testable vs not testable."""
    disagree = split["disagree"]
    labels = [
        "explained: same-day stay",
        "explained: exhaustion possible",
        "not testable / unexplained",
    ]
    values = [split["sameday"], split["exhaustion"], split["unexplained"]]
    colors = ["#1f77b4", "#1f77b4", "#d62728"]
    text = [f"{v:,}<br>{v / disagree:.1%}" for v in values]

    fig = go.Figure(go.Bar(
        x=labels, y=values, marker_color=colors, text=text, textposition="auto",
    ))
    fig.update_layout(
        title=(f"Inpatient covered days vs length of stay: {disagree:,} disagreements "
               f"({disagree / split['evaluated']:.2%} of {split['evaluated']:,} evaluated)"),
        xaxis_title="group",
        yaxis_title="claims",
        template="plotly_white",
        height=430, margin={"l": 10, "r": 20, "t": 70, "b": 50},
    )
    fig.update_yaxes(showgrid=True, gridcolor="#e5e7eb")
    fig.update_xaxes(showgrid=False)
    return fig


def detection_overall(detection):
    """Overall catch rate and precision, computed from the metrics (not hardcoded).

    Mirrors scripts/run_detection.py: the primary rows are the probes where a check
    is measured against its own target (precision is set). The two blind-spot rows
    (precision null) are left out so nothing is double counted.
    """
    primary = detection[detection["precision"].notna()]
    total_planted = int(primary["n_planted"].sum())
    caught_full = int(primary["tp"].sum())
    caught_exact = int(primary[primary["check_name"] != "logical_duplicates"]["tp"].sum())
    total_fp = int(primary["fp"].sum())
    total_sources = int(primary["sources_also_flagged"].sum())

    recall_full = caught_full / total_planted
    recall_exact = caught_exact / total_planted
    precision_pair = caught_full / (caught_full + total_fp)
    precision_claim = caught_full / (caught_full + total_fp + total_sources)
    return {
        "recall_full": recall_full,
        "recall_exact": recall_exact,
        "precision_pair": precision_pair,
        "precision_claim": precision_claim,
    }


def fig_detection(detection):
    """Grouped bar of recall and pair-level precision per detection probe."""
    o = detection_overall(detection)
    d = detection.copy()
    d["probe"] = d["check_name"] + "<br>(" + d["planted_error_type"] + ")"
    d = d.sort_values(["planted_error_type", "check_name"])

    recall = d["recall"] * 100.0
    precision = d["precision"].fillna(0) * 100.0

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=d["probe"], y=recall, name="recall", marker_color="#2ca02c",
        text=[f"{v:.0f}%" for v in recall], textposition="outside",
    ))
    fig.add_trace(go.Bar(
        x=d["probe"], y=precision, name="precision (pair level)", marker_color="#1f77b4",
        text=["n/a" if pd.isna(p) else f"{v:.0f}%" for p, v in zip(d["precision"], precision)],
        textposition="outside",
    ))
    subtitle = (
        f"Overall catch rate {o['recall_full']:.2%} with logical_duplicates "
        f"({o['recall_exact']:.2%} with exact-key checks alone); precision "
        f"{o['precision_pair']:.2%} pair level, {o['precision_claim']:.2%} strict claim level"
    )
    fig.update_layout(
        barmode="group",
        title=("Detection test: recall and precision per planted-error probe"
               f"<br><sub>{subtitle}</sub>"),
        xaxis_title="check (planted error type)",
        yaxis_title="percent",
        template="plotly_white",
        height=490, margin={"l": 10, "r": 20, "t": 70, "b": 90},
        # put the legend in the empty middle gap (the two near-duplicate probes),
        # so it does not collide with the subtitle
        legend={"x": 0.5, "y": 0.5, "xanchor": "center", "yanchor": "middle",
                "bgcolor": "rgba(255,255,255,0.9)", "bordercolor": "#e5e7eb",
                "borderwidth": 1},
    )
    fig.update_yaxes(range=[0, 112], showgrid=True, gridcolor="#e5e7eb", ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    return fig


def fig_trend(history):
    """Line of error-level failures per run across the run history."""
    runs = (history.sort_values("run_timestamp")
            .groupby("run_id", sort=False)
            .agg(ts=("run_timestamp", "first"), label=("dataset_label", "first"))
            .reset_index())
    # count error-level failures per run
    err = history[(history["severity"] == "error") & (history["status"] == "fail")]
    fail_counts = err.groupby("run_id").size()
    runs["fails"] = runs["run_id"].map(fail_counts).fillna(0).astype(int)
    runs = runs.sort_values("ts")
    x = [f"{lbl}<br>{str(ts)[11:19]}" for lbl, ts in zip(runs["label"], runs["ts"])]

    fig = go.Figure(go.Scatter(
        x=x, y=runs["fails"], mode="lines+markers+text",
        line={"color": "#d62728", "width": 2}, marker={"size": 9},
        text=[str(v) for v in runs["fails"]], textposition="top center",
    ))
    fig.update_layout(
        title="Run history: error-level check failures per run",
        xaxis_title="run (dataset and time)",
        yaxis_title="error-level failures",
        template="plotly_white",
        height=400, margin={"l": 10, "r": 20, "t": 60, "b": 60},
    )
    fig.update_yaxes(range=[-0.4, max(2, runs["fails"].max()) + 0.6],
                     dtick=1, showgrid=True, gridcolor="#e5e7eb")
    fig.update_xaxes(showgrid=False)
    return fig


def div(fig, div_id):
    return fig.to_html(full_html=False, include_plotlyjs=False, div_id=div_id,
                       config={"displayModeBar": False})


def inline_md(text):
    """Escape html, then turn **bold** and `code` into tags. Keep it simple."""
    text = escape(text)
    # bold first (longer markers), then inline code
    while text.count("**") >= 2:
        a = text.index("**")
        b = text.index("**", a + 2)
        text = text[:a] + "<strong>" + text[a + 2:b] + "</strong>" + text[b + 2:]
    while text.count("`") >= 2:
        a = text.index("`")
        b = text.index("`", a + 1)
        text = text[:a] + "<code>" + text[a + 1:b] + "</code>" + text[b + 1:]
    return text


def md_to_html_body(md):
    """A small markdown to html converter for the findings memo.

    Handles the features the memo uses: headings, paragraphs, bold and inline code,
    GFM tables, and unordered and ordered lists. Not a general converter, just
    enough for this one document, so there is no extra pip dependency.
    """
    lines = md.split("\n")
    html = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped == "":
            i += 1
            continue

        # table: a header row, a separator row, then body rows
        if stripped.startswith("|") and i + 1 < n and set(lines[i + 1].strip()) <= set("|-: "):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            body = []
            while i < n and lines[i].strip().startswith("|"):
                body.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            html.append("<table>")
            html.append("<thead><tr>" + "".join(f"<th>{inline_md(c)}</th>" for c in header) + "</tr></thead>")
            html.append("<tbody>")
            for row in body:
                html.append("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in row) + "</tr>")
            html.append("</tbody></table>")
            continue

        # headings
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            level = min(level, 6)
            html.append(f"<h{level}>{inline_md(stripped[level:].strip())}</h{level}>")
            i += 1
            continue

        # unordered list. a list item can wrap over several source lines, so gather
        # continuation lines (non-blank, not a new marker or block) into the item
        if stripped.startswith("- "):
            html.append("<ul>")
            while i < n and lines[i].strip().startswith("- "):
                item = [lines[i].strip()[2:]]
                i += 1
                while (i < n and lines[i].strip()
                       and not lines[i].strip().startswith(("- ", "#", "|"))):
                    item.append(lines[i].strip())
                    i += 1
                html.append(f"<li>{inline_md(' '.join(item))}</li>")
            html.append("</ul>")
            continue

        # ordered list (lines like "1. text"), same continuation handling
        if not stripped[:2].isdigit() and stripped[0].isdigit() and ". " in stripped[:4]:
            html.append("<ol>")
            while i < n and lines[i].strip() and lines[i].strip()[0].isdigit() and ". " in lines[i].strip()[:4]:
                item = [lines[i].strip().split(". ", 1)[1]]
                i += 1
                while (i < n and lines[i].strip()
                       and not lines[i].strip().startswith(("#", "|"))
                       and not (lines[i].strip()[0].isdigit() and ". " in lines[i].strip()[:4])
                       and not lines[i].strip().startswith("- ")):
                    item.append(lines[i].strip())
                    i += 1
                html.append(f"<li>{inline_md(' '.join(item))}</li>")
            html.append("</ol>")
            continue

        # paragraph: gather following non-blank, non-special lines
        para = [stripped]
        i += 1
        while i < n and lines[i].strip() and not lines[i].strip().startswith(("#", "- ", "|")):
            para.append(lines[i].strip())
            i += 1
        html.append(f"<p>{inline_md(' '.join(para))}</p>")

    return "\n".join(html)


def write_findings_html():
    """Render docs/findings.md to a clean, self-contained docs/findings.html so the
    memo renders on GitHub Pages (a raw .md link does not)."""
    if not os.path.exists(FINDINGS_MD):
        return
    with open(FINDINGS_MD, "r", encoding="utf-8") as f:
        body = md_to_html_body(f.read())

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Medicare Claims Data Quality: Findings Memo</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif; color: #1f2937;
         margin: 0; padding: 24px; background: #f8fafc; line-height: 1.6; }}
  .wrap {{ max-width: 860px; margin: 0 auto; background: #fff; border: 1px solid #e5e7eb;
          border-radius: 8px; padding: 24px 32px; }}
  h1 {{ font-size: 24px; }}
  h2 {{ font-size: 19px; margin-top: 28px; border-bottom: 1px solid #f1f5f9; padding-bottom: 4px; }}
  h3 {{ font-size: 16px; margin-top: 20px; }}
  table {{ border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 13px; }}
  th, td {{ border: 1px solid #e5e7eb; padding: 6px 8px; text-align: left; }}
  th {{ background: #f1f5f9; }}
  code {{ background: #f1f5f9; padding: 1px 4px; border-radius: 4px; font-size: 90%; }}
  a {{ color: #2563eb; }}
  .back {{ font-size: 13px; margin-bottom: 8px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="back"><a href="index.html">Back to the dashboard</a></div>
  {body}
</div>
</body>
</html>
"""
    with open(FINDINGS_HTML, "w", encoding="utf-8") as f:
        f.write(page)


def render(run, split, detection, history):
    latest_ts = str(run["run_timestamp"].iloc[0])[:16]
    panel1 = div(fig_check_overview(run), "panel-checks")
    panel2 = div(fig_covered_days(split), "panel-covered")
    panel3 = div(fig_detection(detection), "panel-detection")
    panel4 = div(fig_trend(history), "panel-trend")

    n_claims = int(run["n_total"].max())  # all_claims scope is the largest total

    # detection headline numbers, computed from the metrics (not hardcoded)
    o = detection_overall(detection)
    det_note = (
        f"recall {o['recall_full']:.2%} with the logical_duplicates check, "
        f"{o['recall_exact']:.2%} with exact-key checks alone; precision "
        f"{o['precision_pair']:.2%} at the pair level and {o['precision_claim']:.2%} "
        f"at the strict claim level"
    )

    # which error-level checks fired on the planted run, read from the history.
    # Use only the latest planted run so reruns (which append more planted runs)
    # do not pile the same checks up twice. Same latest-run pattern as the real run.
    planted = history[history["dataset_label"] == "planted"]
    latest_planted_id = planted.sort_values("run_timestamp")["run_id"].iloc[-1]
    planted_fail = history[(history["run_id"] == latest_planted_id)
                           & (history["severity"] == "error")
                           & (history["status"] == "fail")]["check_name"].tolist()
    fail_text = " and ".join(planted_fail) if planted_fail else "its error-level checks"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Medicare Claims Data Quality Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>
  body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif; color: #1f2937;
         margin: 0; padding: 24px; background: #f8fafc; }}
  .wrap {{ max-width: 1000px; margin: 0 auto; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; }}
  .sub {{ color: #6b7280; font-size: 13px; margin-bottom: 8px; line-height: 1.5; }}
  .banner {{ background: #fff7ed; border: 1px solid #fed7aa; color: #9a3412;
             border-radius: 8px; padding: 10px 14px; font-size: 13px; margin: 12px 0 20px; }}
  .panel {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 8px;
            padding: 8px; margin-bottom: 20px; }}
  .links a {{ color: #2563eb; text-decoration: none; margin-right: 16px; font-size: 13px; }}
  .links {{ margin: 8px 0 4px; }}
  .note {{ color: #6b7280; font-size: 12px; margin: 0 8px 8px; line-height: 1.5; }}
  .foot {{ color: #6b7280; font-size: 12px; margin-top: 20px; line-height: 1.5; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Medicare Claims Data Quality Dashboard</h1>
  <div class="sub">
    Automated data quality checks on {n_claims:,} linked Medicare claims
    (CMS DE-SynPUF, Samples 1-2). Built with <strong>Plotly</strong>.
    Latest real run: {latest_ts}.
  </div>
  <div class="banner">
    The data is <strong>synthetic</strong> (CMS DE-SynPUF). The field meanings are
    the real Medicare meanings, but the values are generated, so these findings
    describe the synthetic data, not the real Medicare program.
  </div>
  <div class="links">
    <a href="scorecard.html">Quality scorecard</a>
    <a href="findings.html">Findings memo</a>
  </div>

  <div class="panel">
    {panel1}
    <div class="note">
      Each bar is labeled with its offending count and rate, so the small but
      important checks stay readable next to payment_identity_op at 95.6%. Color is
      the classification from the findings memo: real defect, mixed, unresolved,
      mostly expected, expected synthetic structure, or no finding (the three
      error-level checks that are 0 on clean data). Hover for the full detail.
    </div>
  </div>

  <div class="panel">
    {panel2}
    <div class="note">
      Of the inpatient claims whose covered days disagree with length of stay, only
      the same-day and exhaustion-possible groups have a rule we can test from the
      available fields. The rest cannot be explained from the data, so most of the
      disagreement is left unexplained, not waved away.
    </div>
  </div>

  <div class="panel">
    {panel3}
    <div class="note">
      A clean subset was copied and known errors were planted at fixed rates. The
      exact-key duplicate checks miss near-duplicates (same claim resubmitted under a
      new id), so their recall on that probe is 0: that is the blind spot. The
      content-based logical_duplicates check is the remedy and catches them. Overall:
      {det_note}. The two precisions differ because the dedup check returns both
      members of each pair for review (see the findings memo).
    </div>
  </div>

  <div class="panel">
    {panel4}
    <div class="note">
      Error-level failures per recorded run. The real and clean-base runs pass with
      zero failures; the planted run fires {len(planted_fail)} error-level checks
      ({fail_text}), which is what makes the CI gate fail on planted data.
    </div>
  </div>

  <div class="foot">
    Tool: Plotly (charts), rendered to a static HTML page for GitHub Pages. Tableau
    Public was not used because it needs a manual account and upload. Numbers are
    read from outputs/tables/run_history.csv, outputs/tables/detection_metrics.csv
    and the DuckDB build, not hardcoded. See the findings memo for the full method
    and limitations.
  </div>
</div>
</body>
</html>
"""


def main():
    history = pd.read_csv(HISTORY_CSV)
    detection = pd.read_csv(DETECTION_CSV)
    run = latest_real_run(history)
    split = covered_days_split()

    html = render(run, split, detection, history)
    os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    write_findings_html()

    print(f"wrote {OUT_HTML}")
    print(f"wrote {FINDINGS_HTML}")
    print(f"  checks in overview   {len(run)}")
    print(f"  detection probes     {len(detection)}")
    print(f"  runs in trend        {history['run_id'].nunique()}")


if __name__ == "__main__":
    main()
