"""
The Hidden Truth: Visualizing Makeup Shade Gaps in 3D Color Space
Interactive dashboard built with Plotly Dash.

Before the first run:   python prepare_data.py
Start the dashboard:    python app.py      then open http://127.0.0.1:8050
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, ctx, dcc, html, no_update

# ---------------------------------------------------------------- data
shades = pd.read_csv("data/shades_clean.csv")
gaps = pd.read_csv("data/gaps.csv")
band_summary = pd.read_csv("data/band_summary.csv")

DARK_MAX, LIGHT_MIN = 50, 70
NEUTRAL_GRAY = "rgb(128,128,128)"     # strip background: CIELAB L* ~ 54, no hue
SWATCH_OUTLINE = "rgba(255,255,255,0.75)"  # thin outline so mid-tones separate from the gray
SELECT_COLOR = "#1f5fbf"              # UI highlight (blue, not a skin tone)
TEXT = "#222222"
BANDS = ["light", "medium", "dark"]   # same light -> dark order as every x-axis

product_size = shades.groupby("product_id").size()
brand_list = sorted(shades["brand"].unique())

dark_share = (shades["band"] == "dark").mean()
light_share = (shades["band"] == "light").mean()
brands_no_dark = (shades.groupby("brand")["band"].apply(lambda s: (s == "dark").sum()) == 0).sum()
n_brands = shades["brand"].nunique()


def band_med(metric_col, b):
    row = band_summary[(band_summary.metric == metric_col) & (band_summary.band == b)].iloc[0]
    return row["median"], row["ci_low"], row["ci_high"]


ratio_dl = band_med("gap_dL", "dark")[0] / band_med("gap_dL", "light")[0]
ratio_de = band_med("gap_de2000", "dark")[0] / band_med("gap_de2000", "light")[0]

METRICS = {
    "de": ("gap_de2000", "Gap to next shade (ΔE 2000)", "perceived difference (ΔE 2000)"),
    "dl": ("gap_dL", "Gap to next shade (ΔL*)", "lightness step (ΔL*)"),
}

PHOTO_CAVEAT = ("About the colors: every color comes from a product photo swatch on Sephora or Ulta, "
                "so studio lighting and photo processing can shift L*, a* and b* for every shade. "
                "All numbers on this page describe the photographed colors, not measured skin-on colors.")


# ---------------------------------------------------------------- figures
def strip_figure(brand, product):
    """Each row = one product. Each square = one shade in its true color, placed at its L*."""
    if brand:
        pids = shades.loc[shades.brand == brand, "product_id"].unique().tolist()
        title = f"{brand}: every product"
    else:
        pids = product_size.sort_values(ascending=False).head(20).index.tolist()
        title = "The 20 largest shade ranges"
    pids = sorted(pids, key=lambda p: product_size[p])
    data = shades[shades.product_id.isin(pids)].copy()
    labels = {p: f"{p.split(' | ')[0]} – {p.split(' | ')[1][:34]} ({product_size[p]})" for p in pids}
    data["row"] = data["product_id"].map(labels)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=data["L"], y=data["row"], mode="markers",
        marker=dict(symbol="square", size=13, color=data["hex"], line=dict(width=1, color=SWATCH_OUTLINE)),
        customdata=np.stack([data["brand"], data["product_id"], data["shade_label"],
                             data["hex"], data["a"], data["b"]], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]}<br>"
                      "%{customdata[3]}  ·  L* %{x:.1f}, a* %{customdata[4]:.1f}, b* %{customdata[5]:.1f}"
                      "<extra></extra>",
        showlegend=False,
    ))
    if product and product in labels:
        fig.add_shape(type="rect", xref="paper", x0=0, x1=1, yref="y",
                      y0=pids.index(product) - 0.45, y1=pids.index(product) + 0.45,
                      line=dict(color="white", width=2), fillcolor="rgba(0,0,0,0)")
    fig.add_vline(x=DARK_MAX, line=dict(color="rgba(255,255,255,0.55)", dash="dot", width=1))
    fig.add_vline(x=LIGHT_MIN, line=dict(color="rgba(255,255,255,0.55)", dash="dot", width=1))
    fig.update_layout(
        title=dict(text=title, x=0.01, font=dict(size=15, color=TEXT)),
        plot_bgcolor=NEUTRAL_GRAY, paper_bgcolor="white",
        height=max(260, 30 * len(pids) + 110), margin=dict(l=10, r=20, t=45, b=50),
        xaxis=dict(title="Lightness L*  (light → dark)", range=[100, 12], showgrid=False,
                   zeroline=False, color=TEXT),
        yaxis=dict(showgrid=False, color=TEXT, automargin=True, tickfont=dict(size=11)),
        hoverlabel=dict(bgcolor="white"),
    )
    return fig


def gap_figure(metric, brand, product):
    col, ylabel, _ = METRICS[metric]
    fig = go.Figure()
    fig.add_vrect(x0=DARK_MAX, x1=LIGHT_MIN, fillcolor="rgba(0,0,0,0.04)", line_width=0)
    for xc, name in [(85, "light"), ((DARK_MAX + LIGHT_MIN) / 2, "medium"), (31, "dark")]:
        fig.add_annotation(x=xc, y=1.0, yref="paper", yanchor="bottom", text=name, showarrow=False,
                           font=dict(size=12, color="#666"))
    fig.add_trace(go.Scattergl(
        x=gaps["L_mid"], y=gaps[col], mode="markers",
        marker=dict(size=4, color="rgba(110,110,110,0.22)"),
        customdata=np.stack([gaps["brand"], gaps["product_id"], gaps["from_label"], gaps["to_label"]], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} → %{customdata[3]}"
                      "<br>gap: %{y:.2f}<extra></extra>",
        name="each pair of neighboring shades",
    ))
    bins = np.arange(15, 101, 5)
    b = pd.cut(gaps["L_mid"], bins)
    med = gaps.groupby(b, observed=True)[col].median()
    cnt = gaps.groupby(b, observed=True)[col].size()
    med = med[cnt >= 15]
    fig.add_trace(go.Scatter(
        x=[iv.mid for iv in med.index], y=med.values, mode="lines+markers",
        line=dict(color=TEXT, width=2.5), marker=dict(size=6, color=TEXT),
        name="median gap", hovertemplate="median gap at L* %{x}: %{y:.2f}<extra></extra>",
    ))
    if brand:
        sel = gaps[gaps.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        fig.add_trace(go.Scatter(
            x=sel["L_mid"], y=sel[col], mode="markers",
            marker=dict(size=8, color=SELECT_COLOR, line=dict(color="white", width=1)),
            customdata=np.stack([sel["brand"], sel["product_id"], sel["from_label"], sel["to_label"]], axis=-1),
            hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} → %{customdata[3]}"
                          "<br>gap: %{y:.2f}<extra></extra>",
            name=product.split(" | ")[1] if product else brand,
        ))
    ymax = gaps[col].quantile(0.97) * 1.15
    fig.update_layout(
        title=dict(text="Every gap between neighboring shades", x=0.01, y=0.97, yanchor="top",
                   font=dict(size=15, color=TEXT)),
        plot_bgcolor="white", paper_bgcolor="white", height=440,
        margin=dict(l=70, r=20, t=80, b=50),
        xaxis=dict(title="Lightness L* of the pair  (light → dark)", range=[100, 12],
                   showgrid=False, color=TEXT),
        yaxis=dict(title=dict(text=ylabel, standoff=8), range=[0, ymax], gridcolor="#eee", color=TEXT),
        legend=dict(orientation="h", y=-0.2, x=0),
    )
    return fig


def band_figure(metric, brand, product):
    """Median gap per lightness band with a 95% bootstrap interval: the headline claim, shown directly."""
    col, ylabel, label = METRICS[metric]
    meds, lows, highs = zip(*[band_med(col, b) for b in BANDS])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=BANDS, y=meds, mode="markers",
        marker=dict(size=14, color=TEXT, symbol="diamond"),
        error_y=dict(type="data", symmetric=False,
                     array=[h - m for h, m in zip(highs, meds)],
                     arrayminus=[m - l for m, l in zip(meds, lows)],
                     color=TEXT, thickness=2, width=10),
        customdata=np.stack([lows, highs], axis=-1),
        hovertemplate="%{x}: median %{y:.2f}<br>95% interval %{customdata[0]:.2f} – %{customdata[1]:.2f}"
                      "<extra></extra>",
        name="all products (95% interval)",
    ))
    for b, m in zip(BANDS, meds):
        fig.add_annotation(x=b, y=m, text=f"{m:.2f}", showarrow=False, xshift=30,
                           font=dict(size=13, color=TEXT))
    if brand:
        sel = gaps[gaps.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        bm = sel.groupby("band")[col].median().reindex(BANDS)
        fig.add_trace(go.Scatter(
            x=BANDS, y=bm.values, mode="markers",
            marker=dict(size=12, color=SELECT_COLOR, line=dict(color="white", width=1.5)),
            hovertemplate="%{x}: median %{y:.2f}<extra></extra>",
            name=product.split(" | ")[1] if product else brand,
        ))
    ratio = meds[2] / meds[0]
    ymax = max(max(highs), np.nanmax(fig.data[-1].y) if brand else 0) * 1.3
    fig.update_layout(
        title=dict(text=f"Dark gaps are {ratio:.1f}× light gaps", x=0.02, y=0.97, yanchor="top",
                   font=dict(size=15, color=TEXT)),
        plot_bgcolor="white", paper_bgcolor="white", height=440,
        margin=dict(l=70, r=20, t=80, b=50),
        xaxis=dict(title="Lightness band", color=TEXT, categoryorder="array", categoryarray=BANDS),
        yaxis=dict(title=dict(text=f"Median {label}", standoff=8), range=[0, ymax],
                   gridcolor="#eee", color=TEXT),
        legend=dict(orientation="h", y=-0.2, x=0),
    )
    return fig


def cloud_figure(brand, product, lrange):
    """3D task: compare undertones (a*, b*) of shades that share the same lightness (an L* slice)."""
    lo, hi = lrange
    in_slab = shades["L"].between(lo, hi)
    fig = go.Figure()
    out = shades[~in_slab]
    fig.add_trace(go.Scatter3d(
        x=out["a"], y=out["b"], z=out["L"], mode="markers",
        marker=dict(size=1.6, color="rgb(105,105,105)", opacity=0.18), hoverinfo="skip", showlegend=False,
    ))
    sl = shades[in_slab]
    fig.add_trace(go.Scatter3d(
        x=sl["a"], y=sl["b"], z=sl["L"], mode="markers",
        marker=dict(size=3.6, color=sl["hex"], opacity=1, line=dict(width=0)),
        customdata=np.stack([sl["brand"], sl["product_id"], sl["shade_label"], sl["hue"]], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]}<br>"
                      "L* %{z:.1f} · hue %{customdata[3]}°<extra></extra>",
        showlegend=False,
    ))
    # translucent planes marking the slice
    ga, gb = np.meshgrid([-2, 40], [-2, 52])
    for z in (lo, hi):
        fig.add_trace(go.Surface(x=ga, y=gb, z=np.full_like(ga, z, dtype=float), showscale=False,
                                 colorscale=[[0, "white"], [1, "white"]], opacity=0.12, hoverinfo="skip"))
    if brand:
        sel = shades[shades.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        fig.add_trace(go.Scatter3d(
            x=sel["a"], y=sel["b"], z=sel["L"], mode="markers",
            marker=dict(size=6, color=sel["hex"], opacity=1, line=dict(color=SELECT_COLOR, width=3)),
            customdata=np.stack([sel["brand"], sel["product_id"], sel["shade_label"], sel["hue"]], axis=-1),
            hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]}<br>"
                          "L* %{z:.1f} · hue %{customdata[3]}°<extra></extra>",
            showlegend=False,
        ))
    axis = dict(backgroundcolor="rgb(150,150,150)", gridcolor="rgba(255,255,255,0.3)", color=TEXT,
                showspikes=False)
    fig.update_layout(
        title=dict(text=f"Undertone at equal lightness: shades with L* {lo}–{hi}", x=0.01,
                   font=dict(size=15, color=TEXT)),
        paper_bgcolor="white", height=520, margin=dict(l=0, r=0, t=45, b=0),
        scene=dict(
            xaxis=dict(title="a* (green → red)", range=[-2, 40], **axis),
            yaxis=dict(title="b* (blue → yellow)", range=[-2, 52], **axis),
            zaxis=dict(title="L* (lightness)", range=[10, 100], **axis),
            aspectmode="manual", aspectratio=dict(x=1, y=1, z=1.2),
            camera=dict(eye=dict(x=1.1, y=-1.3, z=1.9)),
        ),
        uirevision="keep-camera",
    )
    return fig


def undertone_readout(brand, product, lrange):
    lo, hi = lrange
    sl = shades[shades["L"].between(lo, hi)]
    if sl.empty:
        return [html.P("No shades in this lightness range.")]
    h5, h95 = sl["hue"].quantile([0.05, 0.95])
    redder = sl.loc[sl["hue"] <= sl["hue"].quantile(0.25)]
    yellower = sl.loc[sl["hue"] >= sl["hue"].quantile(0.75)]
    items = [
        html.Div([html.Span(f"{len(sl):,}", className="ro-value"),
                  html.Span(f" shades from {sl.brand.nunique()} brands have L* {lo}–{hi}")]),
        html.Div([html.Span(f"{h5:.0f}°–{h95:.0f}°", className="ro-value"),
                  html.Span(" hue-angle spread (middle 90%). Lower = redder/pinker, higher = more yellow/golden.")]),
        html.Div([html.Span("Redder quarter: ", className="ro-label")] +
                 [html.Span(className="chip", style={"background": c}) for c in redder.sort_values("hue")["hex"].head(8)]),
        html.Div([html.Span("Most golden quarter: ", className="ro-label")] +
                 [html.Span(className="chip", style={"background": c})
                  for c in yellower.sort_values("hue", ascending=False)["hex"].head(8)]),
    ]
    if brand:
        sel = sl[sl.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        who = product.split(" | ")[1] if product else brand
        if sel.empty:
            items.append(html.Div(f"{who} has no shades in this lightness range.", className="ro-sel"))
        else:
            items.append(html.Div(f"{who}: {len(sel)} shades here, hue {sel.hue.min():.0f}°–{sel.hue.max():.0f}° "
                                  f"(all products: {sl.hue.min():.0f}°–{sl.hue.max():.0f}°).", className="ro-sel"))
    return items


# ---------------------------------------------------------------- layout
def stat(value, label):
    return html.Div([html.Div(value, className="stat-value"), html.Div(label, className="stat-label")],
                    className="stat")


app = Dash(__name__, title="The Hidden Truth – Makeup Shade Gaps")

app.layout = html.Div(className="page", children=[
    html.H1("The Hidden Truth: Visualizing Makeup Shade Gaps in 3D Color Space"),
    html.P([html.B("Main findings: "),
            f"only {dark_share:.0%} of foundation shades are dark, {brands_no_dark} of {n_brands} brands carry "
            f"no dark shade at all, and within a product the step between neighboring dark shades is "
            f"{ratio_dl:.1f}× larger in lightness ({ratio_de:.1f}× larger in perceived color difference) than "
            f"between light shades. A shade count hides this: it says how many shades there are, not how far "
            f"apart they are."], className="lede"),
    html.Div(className="stats", children=[
        stat(f"{len(shades):,}", f"shades from {n_brands} brands and {shades.product_id.nunique()} products"),
        stat(f"{dark_share:.0%}", f"of shades are dark (L* < {DARK_MAX}); {light_share:.0%} are light (L* > {LIGHT_MIN})"),
        stat(f"{brands_no_dark} of {n_brands}", "brands carry no dark shade at all"),
        stat(f"{ratio_dl:.1f}×", f"larger lightness step between neighboring dark shades than light shades "
                                 f"({ratio_de:.2f}× in perceived difference, ΔE 2000)"),
    ]),
    html.P(PHOTO_CAVEAT, className="caveat"),
    html.Div(className="controls", children=[
        html.Div([html.Label("Brand"),
                  dcc.Dropdown(id="brand", options=[{"label": b, "value": b} for b in brand_list],
                               placeholder="All brands (showing the 20 largest ranges)", clearable=True)],
                 className="control"),
        html.Div([html.Label("Product"),
                  dcc.Dropdown(id="product", options=[], placeholder="Pick a brand first", clearable=True)],
                 className="control"),
        html.Div([html.Label("Gap measure"),
                  dcc.RadioItems(id="metric", value="de", inline=True,
                                 options=[{"label": " Perceived difference (ΔE 2000)", "value": "de"},
                                          {"label": " Lightness step (ΔL*)", "value": "dl"}])],
                 className="control wide"),
        html.Button("Reset", id="reset", className="reset"),
    ]),
    html.P("Click any square, dot or point to select that product in every view.", className="hint"),

    html.Div(className="card", children=[
        dcc.Graph(id="strips", config={"displayModeBar": False}),
        html.P("Each square is one shade in its photographed color, placed by lightness. "
               "Squares crowd together on the light side and spread apart on the dark side. "
               "A thin white outline separates mid-tone shades from the neutral gray background.",
               className="note"),
    ]),

    html.Div(className="row", children=[
        html.Div(className="card grow", children=[
            dcc.Graph(id="gaps", config={"displayModeBar": False}),
            html.P(id="gap-note", className="note"),
        ]),
        html.Div(className="card side", children=[
            dcc.Graph(id="bands", config={"displayModeBar": False}),
            html.P("Diamond = median gap in each band. Bar = 95% interval from resampling products "
                   "(1,000 bootstrap samples). The dark and light intervals do not overlap under either measure.",
                   className="note"),
        ]),
    ]),

    html.Div(className="row", children=[
        html.Div(className="card grow", children=[
            dcc.Graph(id="cloud", config={"displayModeBar": False}),
        ]),
        html.Div(className="card side panel", children=[
            html.H3("Task: compare undertones at the same lightness"),
            html.P("Two shades can share the same lightness but differ in undertone (pink, neutral or golden). "
                   "Lightness alone cannot show that, but a horizontal slice of CIELAB space can: inside "
                   "the slice, a* and b* show undertone. Choose a lightness range, then rotate the 3D view "
                   "to look down on the slice.", className="note"),
            html.Label("Lightness slice (L*)", className="slider-label"),
            dcc.RangeSlider(id="lrange", min=15, max=95, step=1, value=[35, 45], allowCross=False,
                            marks={20: "20", 35: "dark", 50: "50", 60: "medium", 70: "70", 85: "light", 95: "95"},
                            tooltip={"placement": "bottom"}),
            html.Div(className="quick", children=[
                html.Button("Dark slice", id="q-dark", className="qbtn"),
                html.Button("Medium slice", id="q-med", className="qbtn"),
                html.Button("Light slice", id="q-light", className="qbtn"),
            ]),
            html.Div(id="undertone", className="readout"),
            html.P("Why the two gap measures differ: neighboring light shades barely change in lightness "
                   "(median ΔL* 0.81 vs 2.19 for dark), but they still change in undertone and color strength "
                   "about as much as dark neighbors do (median a*b* distance 4.7 vs 5.5). ΔE 2000 counts that "
                   "undertone change, so the dark-vs-light difference is smaller in ΔE 2000 (1.3×) than in "
                   "ΔL* (2.7×). Across the whole range, dark shades also sit at redder hue angles than light ones.",
                   className="note"),
        ]),
    ]),
    html.P(["Data: The Pudding, “The Naked Truth” (2021), via TidyTuesday 2021-03-30. ", PHOTO_CAVEAT],
           className="footer"),
])


# ---------------------------------------------------------------- callbacks
@app.callback(
    Output("brand", "value"), Output("product", "value"), Output("product", "options"),
    Input("brand", "value"), Input("product", "value"), Input("reset", "n_clicks"),
    Input("strips", "clickData"), Input("gaps", "clickData"), Input("cloud", "clickData"),
    prevent_initial_call=True,
)
def sync_selection(brand, product, _reset, c1, c2, c3):
    trig = ctx.triggered_id

    def options(b):
        if not b:
            return []
        ps = sorted(shades.loc[shades.brand == b, "product_id"].unique())
        return [{"label": f"{p.split(' | ')[1]} ({product_size[p]} shades)", "value": p} for p in ps]

    if trig == "reset":
        return None, None, []
    if trig == "brand":
        return brand, None, options(brand)
    if trig == "product":
        return no_update, product, no_update
    click = {"strips": c1, "gaps": c2, "cloud": c3}[trig]
    if not click or "customdata" not in click["points"][0]:
        return no_update, no_update, no_update
    cd = click["points"][0]["customdata"]
    b, p = cd[0], cd[1]
    return b, p, options(b)


@app.callback(
    Output("lrange", "value"),
    Input("q-dark", "n_clicks"), Input("q-med", "n_clicks"), Input("q-light", "n_clicks"),
    prevent_initial_call=True,
)
def quick_slice(_d, _m, _l):
    return {"q-dark": [35, 45], "q-med": [55, 65], "q-light": [75, 85]}[ctx.triggered_id]


@app.callback(
    Output("strips", "figure"), Output("gaps", "figure"), Output("bands", "figure"), Output("gap-note", "children"),
    Input("brand", "value"), Input("product", "value"), Input("metric", "value"),
)
def update_figures(brand, product, metric):
    col, _, label = METRICS[metric]
    meds = {b: band_med(col, b)[0] for b in BANDS}
    note = (f"What it shows: the black median line climbs toward the dark end. Median {label}: "
            f"dark {meds['dark']:.2f}, medium {meds['medium']:.2f}, light {meds['light']:.2f}, so jumping "
            f"to the next shade is a bigger change for dark shades. Each gray dot is one pair of neighboring "
            f"shades in a product with 5+ shades.")
    if brand:
        sel = gaps[gaps.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        d = sel.loc[sel.band == "dark", col].median()
        l = sel.loc[sel.band == "light", col].median()
        who = product.split(" | ")[1] if product else brand
        if not sel.empty:
            if pd.notna(d) and pd.notna(l):
                note += f" Selected ({who}): dark {d:.2f}, light {l:.2f}."
            elif pd.isna(d):
                note += f" Selected ({who}) has no dark-shade pairs to compare."
    return (strip_figure(brand, product), gap_figure(metric, brand, product),
            band_figure(metric, brand, product), note)


@app.callback(
    Output("cloud", "figure"), Output("undertone", "children"),
    Input("brand", "value"), Input("product", "value"), Input("lrange", "value"),
)
def update_cloud(brand, product, lrange):
    return cloud_figure(brand, product, lrange), undertone_readout(brand, product, lrange)


if __name__ == "__main__":
    app.run(debug=False, port=8050)
