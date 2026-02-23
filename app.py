"""
Attribution Waterfall Dashboard — Plotly & Altair visualizations.
Serves multiple waterfall chart types from causalgraph_export_attribution_waterfall.csv
"""
import pandas as pd
from flask import Flask, render_template_string
import plotly.graph_objects as go
import plotly.express as px
import altair as alt
import json
import os

CSV_PATH = os.environ.get(
    "WATERFALL_CSV",
    "/Users/jakenicoll/Desktop/causalgraph_export_attribution_waterfall.csv"
)
TOP_N = 12  # items per waterfall
TOP_N_3D = 64  # items for 3D (grid-friendly)
MAX_NAME_LEN = 45

app = Flask(__name__)


def load_data():
    df = pd.read_csv(CSV_PATH)
    df["name_short"] = df["name"].str[:MAX_NAME_LEN].str.rstrip()
    return df


def lift_waterfall_data(df):
    """Top positive lifts, top negative lifts, others, total."""
    pos = df[df["lift"] > 0].nlargest(TOP_N, "lift")
    neg = df[df["lift"] < 0].nsmallest(TOP_N, "lift")
    rest_pos = df[df["lift"] > 0].drop(pos.index)["lift"].sum()
    rest_neg = df[df["lift"] < 0].drop(neg.index)["lift"].sum()
    rows = []
    rows.append(("Start", 0.0, "total"))
    for _, r in pos.iterrows():
        rows.append((r["name_short"], float(r["lift"]), "relative"))
    if rest_pos > 0:
        rows.append(("Other (positive)", rest_pos, "relative"))
    for _, r in neg.iterrows():
        rows.append((r["name_short"], float(r["lift"]), "relative"))
    if rest_neg < 0:
        rows.append(("Other (negative)", rest_neg, "relative"))
    total = df["lift"].sum()
    rows.append(("Total lift", total, "total"))
    return rows


def cost_waterfall_data(df):
    """Top N by cost as cumulative-style bars (cost as increase from 0)."""
    top = df.nlargest(TOP_N, "cost")
    other_cost = df["cost"].sum() - top["cost"].sum()
    rows = [("Start", 0.0, "total")]
    for _, r in top.iterrows():
        if r["cost"] > 0:
            rows.append((r["name_short"], float(r["cost"]), "relative"))
    if other_cost > 0:
        rows.append(("Other", other_cost, "relative"))
    rows.append(("Total cost", float(df["cost"].sum()), "total"))
    return rows


def roi_waterfall_data(df):
    """Waterfall of ROI contribution (lift/cost where cost>0)."""
    df_roi = df[df["cost"] > 0].copy()
    df_roi["roi_contrib"] = df_roi["lift"]
    top = df_roi.nlargest(TOP_N, "lift")
    rest = df_roi["lift"].sum() - top["lift"].sum()
    rows = [("Start", 0.0, "total")]
    for _, r in top.iterrows():
        rows.append((r["name_short"], float(r["lift"]), "relative"))
    if rest != 0:
        rows.append(("Other", rest, "relative"))
    rows.append(("Total (lift)", float(df_roi["lift"].sum()), "total"))
    return rows


def physics_ai_waterfall_data(df):
    """Total physics vs total AI attribution."""
    p = float(df["physics"].sum())
    a = float(df["ai"].sum())
    return [
        ("Start", 0.0, "total"),
        ("Physics", p, "relative"),
        ("AI", a, "relative"),
        ("Total", p + a, "total"),
    ]


def plotly_waterfall(rows, title, ylabel):
    x = [r[0] for r in rows]
    y = [r[1] for r in rows]
    measure = [r[2] for r in rows]
    fig = go.Figure(go.Waterfall(
        name="",
        orientation="v",
        measure=measure,
        x=x,
        y=y,
        text=[f"{v:,.1f}" if m == "relative" else f"{v:,.1f}" for v, m in zip(y, measure)],
        textposition="outside",
        connector={"line": {"color": "rgb(180,180,180)"}},
        increasing={"marker": {"color": "#2ecc71"}},
        decreasing={"marker": {"color": "#e74c3c"}},
        totals={"marker": {"color": "#3498db"}},
    ))
    fig.update_layout(
        title=title,
        yaxis_title=ylabel,
        showlegend=False,
        template="plotly_dark",
        height=420,
        margin=dict(t=60, b=120, l=60, r=40),
        xaxis_tickangle=-45,
        font=dict(size=11),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": True})


def plotly_waterfall_horizontal(rows, title, xlabel):
    """Horizontal waterfall (bar-like)."""
    x = [r[0] for r in rows]
    y = [r[1] for r in rows]
    measure = [r[2] for r in rows]
    fig = go.Figure(go.Waterfall(
        orientation="h",
        measure=measure,
        y=x,
        x=y,
        text=[f"{v:,.1f}" for v in y],
        textposition="outside",
        connector={"line": {"color": "rgb(180,180,180)"}},
        increasing={"marker": {"color": "#2ecc71"}},
        decreasing={"marker": {"color": "#e74c3c"}},
        totals={"marker": {"color": "#3498db"}},
    ))
    fig.update_layout(
        title=title,
        xaxis_title=xlabel,
        showlegend=False,
        template="plotly_dark",
        height=max(400, len(x) * 28),
        margin=dict(t=60, b=80, l=200, r=80),
        font=dict(size=11),
    )
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": True})


def altair_waterfall_bars(rows, title, value_label):
    """Altair: waterfall-style bar chart (relative values only, with cumulative baseline)."""
    rel = [r for r in rows if r[2] == "relative"]
    if not rel:
        rel = rows
    labels = [r[0] for r in rel]
    values = [r[1] for r in rel]
    cumulative = []
    s = 0
    for v in values:
        cumulative.append(s)
        s += v
    df = pd.DataFrame({"label": labels, "value": values, "start": cumulative})
    df["end"] = df["start"] + df["value"]
    df["color"] = df["value"].apply(lambda x: "positive" if x >= 0 else "negative")

    base = alt.Chart(df).encode(
        x=alt.X("label:N", title="", sort=None, axis=alt.Axis(labelLimit=MAX_NAME_LEN)),
        tooltip=[alt.Tooltip("label:N", title="Name"), alt.Tooltip("value:Q", title=value_label, format=",.2f")],
    )
    bar = base.mark_rect().encode(
        x=alt.X("label:N", sort=None),
        y=alt.Y("start:Q", title=value_label),
        y2=alt.Y2("end:Q"),
        color=alt.Color("color:N", scale=alt.Scale(domain=["positive", "negative"], range=["#2ecc71", "#e74c3c"])),
    )
    rule = base.mark_rule(strokeWidth=1, stroke='#333').encode(y=alt.Y("end:Q"))
    chart = (bar + rule).properties(
        title=title,
        width=700,
        height=380,
    ).configure_axis(labelAngle=-45)
    return json.loads(chart.to_json())


def altair_bridge_chart(rows, title, value_label):
    """Altair: bridge / funnel-style (cumulative line + area)."""
    rel = [r for r in rows if r[2] == "relative"]
    labels = [r[0] for r in rel]
    values = [r[1] for r in rel]
    cumulative = [0]
    for v in values:
        cumulative.append(cumulative[-1] + v)
    df = pd.DataFrame({
        "label": ["Start"] + labels,
        "cumulative": cumulative,
    })
    line = alt.Chart(df).mark_line(point=True, strokeWidth=2).encode(
        x=alt.X("label:N", title="", sort=None),
        y=alt.Y("cumulative:Q", title=value_label),
        tooltip=[alt.Tooltip("label:N"), alt.Tooltip("cumulative:Q", format=",.2f")],
    )
    area = alt.Chart(df).mark_area(opacity=0.3).encode(
        x=alt.X("label:N", sort=None),
        y=alt.Y("cumulative:Q"),
        y2=alt.value(0),
    )
    chart = (area + line).properties(title=title, width=700, height=360).configure_axis(labelAngle=-45)
    return json.loads(chart.to_json())


# ---------- 3D data (WebGL / OpenGL-style) ----------

def data_3d_bars(df):
    """Top N by |lift| for 3D bar field: x, y grid indices, z = scaled height, name, lift, cost, color."""
    df = df.copy()
    df["abs_lift"] = df["lift"].abs()
    top = df.nlargest(TOP_N_3D, "abs_lift")
    n = len(top)
    cols = int(n ** 0.5) or 1
    rows = (n + cols - 1) // cols
    lift_max = top["lift"].abs().max() or 1
    out = []
    for i, (_, r) in enumerate(top.iterrows()):
        row, col = divmod(i, cols)
        z = (float(r["lift"]) / lift_max) * 10  # scale for scene
        out.append({
            "x": col - cols / 2,
            "y": row - rows / 2,
            "z": max(0.1, abs(z)) if z != 0 else 0.1,
            "lift": float(r["lift"]),
            "cost": float(r["cost"]),
            "name": (r["name_short"] if "name_short" in r else str(r["name"])[:MAX_NAME_LEN]),
            "sign": 1 if r["lift"] >= 0 else -1,
        })
    return out


def data_3d_surface_grid(df):
    """Grid of buckets: i, j -> mean lift for surface/terrain."""
    df = df.copy()
    df["abs_lift"] = df["lift"].abs()
    top = df.nlargest(TOP_N_3D, "abs_lift").reset_index(drop=True)
    n = len(top)
    grid_size = 8
    while grid_size * grid_size > n:
        grid_size -= 1
    grid_size = max(2, grid_size)
    # fill grid by row
    z_grid = []
    for i in range(grid_size):
        row = []
        for j in range(grid_size):
            idx = i * grid_size + j
            if idx < len(top):
                row.append(float(top.iloc[idx]["lift"]))
            else:
                row.append(0.0)
        z_grid.append(row)
    return z_grid


def data_3d_scatter(df):
    """Scatter: x=cost, y=physics, z=ai (or lift); top N by |lift|."""
    df = df.copy()
    df["abs_lift"] = df["lift"].abs()
    top = df.nlargest(min(200, len(df)), "abs_lift")
    return [
        {
            "x": float(r["cost"]),
            "y": float(r["physics"]),
            "z": float(r["ai"]),
            "lift": float(r["lift"]),
            "name": (r["name_short"] if "name_short" in r else str(r["name"])[:MAX_NAME_LEN]),
        }
        for _, r in top.iterrows()
    ]


def plotly_3d_surface(df):
    z_grid = data_3d_surface_grid(df)
    fig = go.Figure(data=go.Surface(
        z=z_grid,
        colorscale=[[0, "#0d1117"], [0.5, "#3fb950"], [1, "#f85149"]],
        showscale=True,
    ))
    fig.update_traces(
        contours_z=dict(show=True, usecolormap=True, highlightcolor="lime", project=dict(z=True)),
    )
    fig.update_layout(
        title=dict(text="Lift terrain (wireframe)", font=dict(color="#c9d1d9")),
        scene=dict(
            xaxis=dict(backgroundcolor="#0d1117", gridcolor="#30363d", zerolinecolor="#30363d"),
            yaxis=dict(backgroundcolor="#0d1117", gridcolor="#30363d", zerolinecolor="#30363d"),
            zaxis=dict(backgroundcolor="#0d1117", gridcolor="#30363d", zerolinecolor="#30363d"),
            bgcolor="#0d1117",
            camera=dict(eye=dict(x=1.6, y=1.6, z=1.2)),
        ),
        paper_bgcolor="#0d1117",
        font=dict(color="#c9d1d9", size=11),
        height=500,
        margin=dict(t=50, b=20, l=20, r=20),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": True})


def plotly_3d_wireframe_mesh(df):
    """Explicit wireframe mesh (line-only) for C++/OpenGL look."""
    z_grid = data_3d_surface_grid(df)
    nrows, ncols = len(z_grid), len(z_grid[0])
    x_ = list(range(ncols))
    y_ = list(range(nrows))
    # mesh lines: x lines
    x_lines, y_lines, z_lines = [], [], []
    for i in range(nrows):
        for j in range(ncols - 1):
            x_lines += [x_[j], x_[j + 1], None]
            y_lines += [y_[i], y_[i], None]
            z_lines += [z_grid[i][j], z_grid[i][j + 1], None]
    for j in range(ncols):
        for i in range(nrows - 1):
            x_lines += [x_[j], x_[j], None]
            y_lines += [y_[i], y_[i + 1], None]
            z_lines += [z_grid[i][j], z_grid[i + 1][j], None]
    fig = go.Figure(data=go.Scatter3d(
        x=x_lines, y=y_lines, z=z_lines,
        mode="lines",
        line=dict(color="#3fb950", width=1.2),
        name="mesh",
    ))
    fig.update_layout(
        title=dict(text="Lift mesh (OpenGL-style wireframe)", font=dict(color="#c9d1d9")),
        scene=dict(
            xaxis=dict(backgroundcolor="#0d1117", gridcolor="#21262d", zerolinecolor="#30363d"),
            yaxis=dict(backgroundcolor="#0d1117", gridcolor="#21262d", zerolinecolor="#30363d"),
            zaxis=dict(backgroundcolor="#0d1117", gridcolor="#21262d", zerolinecolor="#30363d"),
            bgcolor="#0d1117",
            camera=dict(eye=dict(x=1.8, y=1.8, z=1.1)),
        ),
        paper_bgcolor="#0d1117",
        font=dict(color="#c9d1d9"),
        height=500,
        margin=dict(t=50, b=20, l=20, r=20),
        showlegend=False,
    )
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": True})


def plotly_3d_scatter_lines(df):
    """3D scatter + line segments for terminal/HUD look."""
    pts = data_3d_scatter(df)[:80]
    if not pts:
        return "<p>No data</p>"
    xs = [p["x"] for p in pts]
    ys = [p["y"] for p in pts]
    zs = [p["z"] for p in pts]
    lift = [p["lift"] for p in pts]
    names = [p["name"] for p in pts]
    fig = go.Figure()
    fig.add_trace(go.Scatter3d(
        x=xs, y=ys, z=zs,
        mode="markers+lines",
        marker=dict(size=4, color=lift, colorscale="RdYlGn", line=dict(width=0.5, color="#0d1117")),
        line=dict(color="rgba(63, 185, 80, 0.3)", width=1),
        text=names,
        hoverinfo="text",
    ))
    fig.update_layout(
        title=dict(text="Cost × Physics × AI (vertex cloud)", font=dict(color="#c9d1d9")),
        scene=dict(
            xaxis_title="cost",
            yaxis_title="physics",
            zaxis_title="ai",
            bgcolor="#0d1117",
            xaxis=dict(gridcolor="#21262d"),
            yaxis=dict(gridcolor="#21262d"),
            zaxis=dict(gridcolor="#21262d"),
            camera=dict(eye=dict(x=1.5, y=1.5, z=1.2)),
        ),
        paper_bgcolor="#0d1117",
        font=dict(color="#c9d1d9"),
        height=500,
        margin=dict(t=50, b=20, l=20, r=20),
        showlegend=False,
    )
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": True})


def plotly_3d_bars(df):
    """Plotly 3D bar (mesh bars) with dark theme."""
    bars = data_3d_bars(df)[:48]
    if not bars:
        return "<p>No data</p>"
    xs = [b["x"] for b in bars]
    ys = [b["y"] for b in bars]
    zs = [b["z"] for b in bars]
    lift = [b["lift"] for b in bars]
    names = [b["name"] for b in bars]
    fig = go.Figure(data=go.Scatter3d(
        x=xs, y=ys, z=zs,
        mode="markers",
        marker=dict(
            size=8,
            color=lift,
            colorscale=[[0, "#f85149"], [0.5, "#0d1117"], [1, "#3fb950"]],
            line=dict(width=0.5, color="#21262d"),
            symbol="square",
        ),
        text=names,
        hoverinfo="text",
    ))
    fig.update_layout(
        title=dict(text="Lift matrix (3D scatter bars)", font=dict(color="#c9d1d9")),
        scene=dict(
            xaxis_title="col",
            yaxis_title="row",
            zaxis_title="|lift|",
            bgcolor="#0d1117",
            xaxis=dict(gridcolor="#21262d"),
            yaxis=dict(gridcolor="#21262d"),
            zaxis=dict(gridcolor="#21262d"),
            camera=dict(eye=dict(x=1.4, y=1.4, z=1.2)),
        ),
        paper_bgcolor="#0d1117",
        font=dict(color="#c9d1d9"),
        height=500,
        margin=dict(t=50, b=20, l=20, r=20),
        showlegend=False,
    )
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": True})


@app.route("/")
def index():
    df = load_data()

    lift_rows = lift_waterfall_data(df)
    cost_rows = cost_waterfall_data(df)
    roi_rows = roi_waterfall_data(df)
    physics_ai_rows = physics_ai_waterfall_data(df)

    plotly_lift = plotly_waterfall(lift_rows, "Lift attribution (waterfall)", "Lift")
    plotly_cost = plotly_waterfall(cost_waterfall_data(df), "Cost attribution (waterfall)", "Cost")
    plotly_roi = plotly_waterfall(roi_rows, "Lift contribution to ROI (waterfall)", "Lift")
    plotly_physics_ai = plotly_waterfall(physics_ai_rows, "Physics vs AI attribution", "Attribution")

    plotly_lift_h = plotly_waterfall_horizontal(lift_rows, "Lift attribution (horizontal)", "Lift")
    plotly_cost_h = plotly_waterfall_horizontal(cost_rows, "Cost (horizontal waterfall)", "Cost")

    altair_lift_bars = altair_waterfall_bars(lift_rows, "Lift by segment (Altair bars)", "Lift")
    altair_cost_bars = altair_waterfall_bars(cost_rows, "Cost by segment (Altair bars)", "Cost")
    altair_lift_bridge = altair_bridge_chart(lift_rows, "Cumulative lift (Altair bridge)", "Cumulative lift")
    altair_cost_bridge = altair_bridge_chart(cost_rows, "Cumulative cost (Altair bridge)", "Cumulative cost")

    return render_template_string(HTML_TEMPLATE,
        plotly_lift=plotly_lift,
        plotly_cost=plotly_cost,
        plotly_roi=plotly_roi,
        plotly_physics_ai=plotly_physics_ai,
        plotly_lift_h=plotly_lift_h,
        plotly_cost_h=plotly_cost_h,
        altair_lift_bars=altair_lift_bars,
        altair_cost_bars=altair_cost_bars,
        altair_lift_bridge=altair_lift_bridge,
        altair_cost_bridge=altair_cost_bridge,
    )


@app.route("/3d")
def page_3d():
    df = load_data()
    bars_3d = data_3d_bars(df)
    plotly_surface = plotly_3d_surface(df)
    plotly_wireframe = plotly_3d_wireframe_mesh(df)
    plotly_scatter = plotly_3d_scatter_lines(df)
    plotly_3d_bar = plotly_3d_bars(df)
    return render_template_string(HTML_3D_TEMPLATE,
        bars_3d_json=bars_3d,
        plotly_surface=plotly_surface,
        plotly_wireframe=plotly_wireframe,
        plotly_scatter=plotly_scatter,
        plotly_3d_bar=plotly_3d_bar,
    )


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Campaign attribution dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/vega@5"></script>
  <script src="https://cdn.jsdelivr.net/npm/vega-lite@5"></script>
  <script src="https://cdn.jsdelivr.net/npm/vega-embed@6"></script>
  <style>
    :root {
      --bg: #0f1419;
      --card: #1a2332;
      --text: #e6edf3;
      --muted: #8b949e;
      --accent: #58a6ff;
      --green: #3fb950;
      --red: #f85149;
    }
    * { box-sizing: border-box; }
    body {
      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 24px 32px 48px;
      line-height: 1.5;
    }
    h1 {
      font-size: 1.75rem;
      font-weight: 600;
      margin: 0 0 8px;
      letter-spacing: -0.02em;
    }
    .subtitle {
      color: var(--muted);
      margin-bottom: 32px;
      font-size: 0.95rem;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(780px, 1fr));
      gap: 28px;
    }
    .card {
      background: var(--card);
      border-radius: 12px;
      padding: 20px;
      border: 1px solid rgba(255,255,255,0.06);
      overflow: hidden;
    }
    .card h2 {
      font-size: 1rem;
      font-weight: 600;
      margin: 0 0 6px;
      color: var(--text);
    }
    .card-desc {
      font-size: 0.85rem;
      color: var(--muted);
      margin: 0 0 12px;
      line-height: 1.4;
    }
    .card .chart {
      min-height: 380px;
      width: 100%;
    }
    .card .chart.plotly { min-height: 420px; }
    .card .chart.altair { width: 100%; }
    .vega-embed summary { color: var(--muted) !important; }
  </style>
</head>
<body>
  <h1>Campaign attribution dashboard</h1>
  <p class="subtitle">How much each campaign adds or subtracts from sales (lift) and what you spent—in one view.</p>

  <div class="grid">
    <section class="card">
      <h2>Which campaigns add the most (or least) to sales?</h2>
      <p class="card-desc">Waterfall: each bar is one campaign’s incremental impact. Green = adding value, red = losing value.</p>
      <div class="chart plotly">{{ plotly_lift | safe }}</div>
    </section>

    <section class="card">
      <h2>Where did we spend the most?</h2>
      <p class="card-desc">Spend by campaign. Tallest bars = biggest spend.</p>
      <div class="chart plotly">{{ plotly_cost | safe }}</div>
    </section>

    <section class="card">
      <h2>Which spend actually drove incremental sales?</h2>
      <p class="card-desc">Lift contribution by campaign. Use this to see ROI story in one chart.</p>
      <div class="chart plotly">{{ plotly_roi | safe }}</div>
    </section>

    <section class="card">
      <h2>Physics-based vs. AI-based attribution</h2>
      <p class="card-desc">Split of total attribution between traditional (physics) and AI-modeled (AI) impact.</p>
      <div class="chart plotly">{{ plotly_physics_ai | safe }}</div>
    </section>

    <section class="card">
      <h2>Campaign impact (horizontal view)</h2>
      <p class="card-desc">Same as the first chart, laid out left-to-right for easier label reading.</p>
      <div class="chart plotly">{{ plotly_lift_h | safe }}</div>
    </section>

    <section class="card">
      <h2>Spend by campaign (horizontal view)</h2>
      <p class="card-desc">Same as the spend waterfall, horizontal layout.</p>
      <div class="chart plotly">{{ plotly_cost_h | safe }}</div>
    </section>

    <section class="card">
      <h2>Campaign impact by segment (bar view)</h2>
      <p class="card-desc">Each bar = one campaign’s lift. Positive = green, negative = red.</p>
      <div class="chart altair" id="altair-lift-bars"></div>
    </section>

    <section class="card">
      <h2>Spend by segment (bar view)</h2>
      <p class="card-desc">Bar height = spend per campaign.</p>
      <div class="chart altair" id="altair-cost-bars"></div>
    </section>

    <section class="card">
      <h2>Cumulative impact over campaigns</h2>
      <p class="card-desc">Running total of lift. Shows how impact builds (or drops) across campaigns.</p>
      <div class="chart altair" id="altair-lift-bridge"></div>
    </section>

    <section class="card">
      <h2>Cumulative spend over campaigns</h2>
      <p class="card-desc">Running total of spend across campaigns.</p>
      <div class="chart altair" id="altair-cost-bridge"></div>
    </section>
  </div>

  <script>
    const specLiftBars = {{ altair_lift_bars | tojson }};
    const specCostBars = {{ altair_cost_bars | tojson }};
    const specLiftBridge = {{ altair_lift_bridge | tojson }};
    const specCostBridge = {{ altair_cost_bridge | tojson }};

    vegaEmbed('#altair-lift-bars', specLiftBars, { actions: false, theme: 'dark' });
    vegaEmbed('#altair-cost-bars', specCostBars, { actions: false, theme: 'dark' });
    vegaEmbed('#altair-lift-bridge', specLiftBridge, { actions: false, theme: 'dark' });
    vegaEmbed('#altair-cost-bridge', specCostBridge, { actions: false, theme: 'dark' });
  <p style="margin-top:32px;"><a href="/3d" style="color:var(--accent);">→ Insane 3D / OpenGL mode</a></p>
  </script>
</body>
</html>
"""


HTML_3D_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Campaign attribution — 3D view</title>
  <script type="importmap">
    { "imports": { "three": "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js", "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/" } }
  </script>
  <style>
    :root {
      --bg: #0a0e12;
      --card: #0d1117;
      --text: #7ee787;
      --muted: #6e7681;
      --amber: #d2a32e;
      --red: #ff7b72;
      --grid: #21262d;
    }
    * { box-sizing: border-box; }
    body {
      font-family: 'JetBrains Mono', 'SF Mono', 'Consolas', monospace;
      background: var(--bg);
      color: var(--text);
      margin: 0;
      padding: 20px 24px 48px;
      line-height: 1.5;
      overflow-x: hidden;
    }
    body::after {
      content: "";
      position: fixed;
      top: 0; left: 0; right: 0; bottom: 0;
      background: repeating-linear-gradient(
        0deg,
        transparent,
        transparent 2px,
        rgba(0,0,0,0.15) 2px,
        rgba(0,0,0,0.15) 4px
      );
      pointer-events: none;
      z-index: 9999;
    }
    h1 {
      font-size: 1.5rem;
      font-weight: 600;
      margin: 0 0 4px;
      color: var(--amber);
      letter-spacing: 0.05em;
      text-transform: uppercase;
    }
    .subtitle {
      color: var(--muted);
      margin-bottom: 24px;
      font-size: 0.85rem;
    }
    .nav a {
      color: var(--amber);
      margin-right: 16px;
    }
    .section {
      background: var(--card);
      border: 1px solid var(--grid);
      margin-bottom: 24px;
      padding: 16px;
      position: relative;
    }
    .section::before {
      content: "// ";
      color: var(--muted);
      font-size: 0.75rem;
    }
    .section h2 {
      font-size: 0.9rem;
      font-weight: 600;
      margin: 0 0 12px;
      color: var(--text);
    }
    .gl-canvas {
      width: 100%;
      height: 480px;
      display: block;
      background: #05080b;
      cursor: pointer;
    }
    .campaign-panel {
      margin-top: 12px;
      padding: 16px;
      background: #0a0e12;
      border: 1px solid var(--grid);
      border-radius: 8px;
      font-size: 0.9rem;
    }
    .campaign-panel .panel-title {
      color: var(--amber);
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 8px;
    }
    .campaign-panel .campaign-name {
      font-weight: 600;
      color: var(--text);
      margin-bottom: 8px;
      line-height: 1.4;
    }
    .campaign-panel .stat {
      display: flex;
      justify-content: space-between;
      margin-bottom: 4px;
      color: var(--muted);
    }
    .campaign-panel .stat span:last-child { color: var(--text); }
    .campaign-panel .empty { color: var(--muted); font-style: italic; }
    .chart-wrap { min-height: 500px; }
    .chart-wrap iframe { width: 100%; height: 520px; border: none; }
    .plotly-graph-div { background: #0d1117 !important; }
  </style>
</head>
<body>
  <h1>Campaign attribution in 3D</h1>
  <p class="subtitle">See which campaigns drive incremental sales (green) vs. underperform (red). Click any bar for details.</p>
  <nav class="nav"><a href="/">← Back to 2D dashboard</a></nav>

  <section class="section">
    <h2>Click any bar to see the campaign</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Each bar is one campaign. Height = impact. Green = adding value, red = losing value. Drag to rotate, scroll to zoom.</p>
    <canvas id="gl-bars" class="gl-canvas"></canvas>
    <div class="campaign-panel" id="campaign-panel">
      <div class="panel-title">Selected campaign</div>
      <div id="panel-content" class="empty">Click a bar to see campaign name, incremental lift, and spend.</div>
    </div>
  </section>

  <section class="section">
    <h2>Same view, wireframe only</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Edges-only view of the same campaign bars. Click a bar in the chart above for details.</p>
    <canvas id="gl-wireframe" class="gl-canvas"></canvas>
  </section>

  <section class="section">
    <h2>Campaign impact as a landscape</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Peaks = campaigns with positive lift; valleys = negative. Rotate to explore.</p>
    <div class="chart-wrap">{{ plotly_surface | safe }}</div>
  </section>

  <section class="section">
    <h2>Impact landscape (wireframe)</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Same landscape with only the grid lines—easy to see structure.</p>
    <div class="chart-wrap">{{ plotly_wireframe | safe }}</div>
  </section>

  <section class="section">
    <h2>Spend vs. modeled impact</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Each point is a campaign (cost, physics, AI). Color = lift. Hover for names.</p>
    <div class="chart-wrap">{{ plotly_scatter | safe }}</div>
  </section>

  <section class="section">
    <h2>Top campaigns by impact (3D)</h2>
    <p style="font-size:0.85rem; color:var(--muted); margin:0 0 8px;">Bar height = impact size. Green = positive, red = negative. Hover for campaign name.</p>
    <div class="chart-wrap">{{ plotly_3d_bar | safe }}</div>
  </section>

  <script type="module">
    import * as THREE from 'three';
    import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
    const barsData = {{ bars_3d_json | tojson }};
    const canvas = document.getElementById('gl-bars');
    const width = canvas.offsetWidth, height = canvas.offsetHeight;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x05080b);
    const camera = new THREE.PerspectiveCamera(55, width / height, 0.1, 1000);
    camera.position.set(18, 14, 18);
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setClearColor(0x05080b);

    const gridHelper = new THREE.GridHelper(24, 24, 0x21262d, 0x161b22);
    scene.add(gridHelper);

    const barObjects = [];
    const boxW = 0.9, boxD = 0.9;
    const defaultWireColorPos = 0x7ee787, defaultWireColorNeg = 0xff7b72;
    const flashColor = 0xd2a32e;

    barsData.forEach(function(b) {
      const h = Math.max(0.2, b.z);
      const geometry = new THREE.BoxGeometry(boxW, h, boxD);
      const wireGeometry = new THREE.EdgesGeometry(geometry);
      const color = b.sign > 0 ? 0x3fb950 : 0xf85149;
      const mat = new THREE.MeshBasicMaterial({ color: color, transparent: true, opacity: 0.35 });
      const mesh = new THREE.Mesh(geometry, mat);
      mesh.position.set(b.x * 1.1, h / 2, b.y * 1.1);
      mesh.userData = { campaign: b.name, lift: b.lift, cost: b.cost, sign: b.sign };
      const lineMat = new THREE.LineBasicMaterial({ color: b.sign > 0 ? defaultWireColorPos : defaultWireColorNeg });
      const wire = new THREE.LineSegments(wireGeometry, lineMat);
      wire.position.copy(mesh.position);
      barObjects.push({ mesh: mesh, wire: wire, defaultWireColor: b.sign > 0 ? defaultWireColorPos : defaultWireColorNeg, scene2Wire: null });
      scene.add(mesh);
      scene.add(wire);
    });
    const clickableMeshes = barObjects.map(function(o) { return o.mesh; });

    let selectedBar = null;

    function clearSelection() {
      if (selectedBar) {
        selectedBar.mesh.scale.set(1, 1, 1);
        selectedBar.mesh.material.opacity = 0.35;
        selectedBar.wire.material.color.setHex(selectedBar.defaultWireColor);
        if (selectedBar.scene2Wire) selectedBar.scene2Wire.material.color.setHex(selectedBar.defaultWireColor);
        selectedBar = null;
      }
    }

    function setSelected(barObj) {
      clearSelection();
      selectedBar = barObj;
      selectedBar.mesh.material.opacity = 0.6;
      selectedBar.wire.material.color.setHex(flashColor);
      if (selectedBar.scene2Wire) selectedBar.scene2Wire.material.color.setHex(flashColor);
    }

    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();
    const panelContent = document.getElementById('panel-content');

    function showCampaign(data) {
      if (!data) {
        panelContent.className = 'empty';
        panelContent.innerHTML = 'Click a bar to see campaign name, incremental lift, and spend.';
        return;
      }
      panelContent.className = '';
      panelContent.innerHTML = ''
        + '<div class="campaign-name">' + escapeHtml(data.campaign) + '</div>'
        + '<div class="stat"><span>Incremental lift (sales impact)</span><span>' + formatNumber(data.lift) + '</span></div>'
        + '<div class="stat"><span>Spend</span><span>' + formatNumber(data.cost) + '</span></div>';
    }
    function escapeHtml(s) {
      const div = document.createElement('div');
      div.textContent = s;
      return div.innerHTML;
    }
    function formatNumber(n) {
      if (n === undefined || n === null) return '—';
      return Number(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    canvas.addEventListener('click', function(event) {
      const rect = canvas.getBoundingClientRect();
      mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(mouse, camera);
      const hits = raycaster.intersectObjects(clickableMeshes);
      if (hits.length > 0) {
        var mesh = hits[0].object;
        var barObj = barObjects.find(function(p) { return p.mesh === mesh; });
        if (barObj) {
          clearSelection();
          showCampaign(barObj.mesh.userData);
          setSelected(barObj);
        }
      }
    });

    const ambient = new THREE.AmbientLight(0x404040);
    scene.add(ambient);
    const light = new THREE.DirectionalLight(0x7ee787, 0.6);
    light.position.set(10, 20, 10);
    scene.add(light);

    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.target.set(0, 2, 0);

    var pulsePeriodMs = 850;
    function animate() {
      requestAnimationFrame(animate);
      if (selectedBar) {
        var t = performance.now() / pulsePeriodMs;
        var scale = 1.05 + 0.07 * Math.sin(2 * Math.PI * t);
        selectedBar.mesh.scale.set(scale, scale, scale);
      }
      controls.update();
      renderer.render(scene, camera);
    }
    animate();

    window.addEventListener('resize', function() {
      const w = canvas.offsetWidth, h = canvas.offsetHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });

    // Scene 2: wireframe-only, also clickable
    const canvas2 = document.getElementById('gl-wireframe');
    const w2 = canvas2.offsetWidth, h2 = canvas2.offsetHeight;
    const scene2 = new THREE.Scene();
    scene2.background = new THREE.Color(0x05080b);
    const camera2 = new THREE.PerspectiveCamera(55, w2 / h2, 0.1, 1000);
    camera2.position.set(18, 14, 18);
    const renderer2 = new THREE.WebGLRenderer({ canvas: canvas2, antialias: true });
    renderer2.setSize(w2, h2);
    renderer2.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    const grid2 = new THREE.GridHelper(24, 24, 0x2d333b, 0x1c2128);
    scene2.add(grid2);
    const clickableMeshes2 = [];
    barsData.forEach(function(b, i) {
      const h = Math.max(0.2, b.z);
      const geometry = new THREE.BoxGeometry(0.9, h, 0.9);
      const wireGeometry = new THREE.EdgesGeometry(geometry);
      const lineMat = new THREE.LineBasicMaterial({ color: b.sign > 0 ? 0x7ee787 : 0xff7b72 });
      const wire = new THREE.LineSegments(wireGeometry, lineMat);
      wire.position.set(b.x * 1.1, h / 2, b.y * 1.1);
      scene2.add(wire);
      if (barObjects[i]) barObjects[i].scene2Wire = wire;
      const hitBox = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ visible: false }));
      hitBox.position.copy(wire.position);
      hitBox.userData = { campaign: b.name, lift: b.lift, cost: b.cost, barIndex: i };
      clickableMeshes2.push(hitBox);
      scene2.add(hitBox);
    });
    const raycaster2 = new THREE.Raycaster();
    const mouse2 = new THREE.Vector2();
    canvas2.addEventListener('click', function(event) {
      const rect = canvas2.getBoundingClientRect();
      mouse2.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
      mouse2.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster2.setFromCamera(mouse2, camera2);
      const hits = raycaster2.intersectObjects(clickableMeshes2);
      if (hits.length > 0) {
        var barObj = barObjects[hits[0].object.userData.barIndex];
        if (barObj) {
          clearSelection();
          showCampaign(barObj.mesh.userData);
          setSelected(barObj);
        }
      }
    });
    const controls2 = new OrbitControls(camera2, canvas2);
    controls2.enableDamping = true;
    controls2.dampingFactor = 0.05;
    controls2.target.set(0, 2, 0);
    function animate2() {
      requestAnimationFrame(animate2);
      controls2.update();
      renderer2.render(scene2, camera2);
    }
    animate2();
    window.addEventListener('resize', function() {
      const w = canvas2.offsetWidth, h = canvas2.offsetHeight;
      camera2.aspect = w / h;
      camera2.updateProjectionMatrix();
      renderer2.setSize(w, h);
    });
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
