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

DARK_MAX, LIGHT_MIN = 50, 70
NEUTRAL_GRAY = "rgb(128,128,128)"     # strip background: CIELAB L* ~ 54, no hue
PAGE_BG = "#e6e6e6"
SELECT_COLOR = "#1f5fbf"              # UI highlight (blue, not a skin tone)
TEXT = "#222222"

product_size = shades.groupby("product_id").size()
brand_list = sorted(shades["brand"].unique())

dark_share = (shades["band"] == "dark").mean()
light_share = (shades["band"] == "light").mean()
brands_no_dark = (shades.groupby("brand")["band"].apply(lambda s: (s == "dark").sum()) == 0).sum()
med_de = gaps.groupby("band")["gap_de2000"].median()
med_dl = gaps.groupby("band")["gap_dL"].median()

METRICS = {
    "de": ("gap_de2000", "Perceived difference to next shade (CIEDE2000 ΔE)"),
    "dl": ("gap_dL", "Lightness step to next shade (ΔL*)"),
}


# ---------------------------------------------------------------- figures
def strip_figure(brand, product):
    """Each row = one product. Each square = one shade in its true color, placed at its L*."""
    if brand:
        pids = shades.loc[shades.brand == brand, "product_id"].unique().tolist()
        title = f"{brand}: every product"
    else:
        pids = product_size.sort_values(ascending=False).head(20).index.tolist()
        title = "The 20 largest shade ranges"
    # order rows by number of shades (biggest range on top)
    pids = sorted(pids, key=lambda p: product_size[p])
    data = shades[shades.product_id.isin(pids)].copy()
    labels = {p: f"{p.split(' | ')[0]} – {p.split(' | ')[1][:34]} ({product_size[p]})" for p in pids}
    data["row"] = data["product_id"].map(labels)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=data["L"], y=data["row"], mode="markers",
        marker=dict(symbol="square", size=13, color=data["hex"], line=dict(width=0)),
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
    col, ylabel = METRICS[metric]
    fig = go.Figure()
    # shaded middle band + labels so dark / medium / light read the same as in the strips
    fig.add_vrect(x0=DARK_MAX, x1=LIGHT_MIN, fillcolor="rgba(0,0,0,0.04)", line_width=0)
    for xc, name in [(85, "light"), ((DARK_MAX + LIGHT_MIN) / 2, "medium"), (31, "dark")]:
        fig.add_annotation(x=xc, y=1.0, yref="paper", yanchor="bottom", text=name, showarrow=False,
                           font=dict(size=12, color="#666"))
    fig.add_trace(go.Scattergl(
        x=gaps["L_mid"], y=gaps[col], mode="markers",
        marker=dict(size=4, color="rgba(110,110,110,0.28)"),
        customdata=np.stack([gaps["brand"], gaps["product_id"], gaps["from_label"], gaps["to_label"]], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} → %{customdata[3]}"
                      "<br>gap: %{y:.2f}<extra></extra>",
        name="all neighbor pairs",
    ))
    # median gap in 5-unit L* bins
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
        title=dict(text="How big is the jump to the next shade?", x=0.01, font=dict(size=15, color=TEXT)),
        plot_bgcolor="white", paper_bgcolor="white", height=430,
        margin=dict(l=60, r=20, t=60, b=50),
        xaxis=dict(title="Lightness L* of the pair  (light → dark)", range=[100, 12],
                   showgrid=False, color=TEXT),
        yaxis=dict(title=ylabel, range=[0, ymax], gridcolor="#eee", color=TEXT),
        legend=dict(orientation="h", y=-0.2, x=0),
    )
    return fig


def cloud_figure(brand, product):
    fig = go.Figure()
    faded = bool(brand)
    fig.add_trace(go.Scatter3d(
        x=shades["a"], y=shades["b"], z=shades["L"], mode="markers",
        marker=dict(size=2.2, color=shades["hex"], opacity=0.15 if faded else 0.9),
        customdata=np.stack([shades["brand"], shades["product_id"], shades["shade_label"]], axis=-1),
        hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]}<br>L* %{z:.1f}<extra></extra>",
        showlegend=False,
    ))
    if brand:
        sel = shades[shades.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        fig.add_trace(go.Scatter3d(
            x=sel["a"], y=sel["b"], z=sel["L"], mode="markers",
            marker=dict(size=5, color=sel["hex"], opacity=1, line=dict(color="white", width=1)),
            customdata=np.stack([sel["brand"], sel["product_id"], sel["shade_label"]], axis=-1),
            hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]}<br>L* %{z:.1f}<extra></extra>",
            showlegend=False,
        ))
    axis = dict(backgroundcolor=NEUTRAL_GRAY, gridcolor="rgba(255,255,255,0.25)", color=TEXT, showspikes=False)
    fig.update_layout(
        title=dict(text="Where all shades sit in CIELAB space", x=0.01, font=dict(size=15, color=TEXT)),
        paper_bgcolor="white", height=430, margin=dict(l=0, r=0, t=45, b=0),
        scene=dict(
            xaxis=dict(title="a* (green → red)", range=[-2, 40], **axis),
            yaxis=dict(title="b* (blue → yellow)", range=[-2, 52], **axis),
            zaxis=dict(title="L* (lightness)", range=[10, 100], **axis),
            aspectmode="manual", aspectratio=dict(x=1, y=1, z=1.4),
            camera=dict(eye=dict(x=2.1, y=1.8, z=0.8)),
        ),
    )
    return fig


# ---------------------------------------------------------------- layout
def stat(value, label):
    return html.Div([html.Div(value, className="stat-value"), html.Div(label, className="stat-label")],
                    className="stat")


app = Dash(__name__, title="The Hidden Truth – Makeup Shade Gaps")

app.layout = html.Div(className="page", children=[
    html.H1("The Hidden Truth: Visualizing Makeup Shade Gaps in 3D Color Space"),
    html.P("A shade count says how many shades a product has. It does not say where they are. "
           "Each square below is one foundation shade in its true color, placed by its lightness "
           "(CIELAB L*). Look at how far apart the squares get at the dark end.", className="lede"),
    html.Div(className="stats", children=[
        stat(f"{len(shades):,}", f"shades from {shades.brand.nunique()} brands and "
                                 f"{shades.product_id.nunique()} products"),
        stat(f"{dark_share:.0%}", f"of shades are dark (L* < {DARK_MAX}); {light_share:.0%} are light (L* > {LIGHT_MIN})"),
        stat(f"{brands_no_dark} of {shades.brand.nunique()}", "brands carry no dark shade at all"),
        stat(f"{med_dl['dark'] / med_dl['light']:.1f}×", "larger lightness step between neighboring dark shades "
                                                           "than between light shades (median ΔL*)"),
    ]),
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
    html.P("Click any square, dot or point to select that product in all three views.", className="hint"),
    html.Div(className="card", children=[dcc.Graph(id="strips", config={"displayModeBar": False})]),
    html.Div(className="row", children=[
        html.Div(className="card grow", children=[
            dcc.Graph(id="gaps", config={"displayModeBar": False}),
            html.P(id="gap-note", className="note"),
        ]),
        html.Div(className="card side", children=[
            dcc.Graph(id="cloud", config={"displayModeBar": False}),
            html.P("Drag to rotate. This view gives context; the strips and gap chart carry the comparison, "
                   "because points in a 3D cloud hide behind each other.", className="note"),
        ]),
    ]),
    html.P(["Data: The Pudding, “The Naked Truth” (2021), via TidyTuesday 2021-03-30. "
            "Colors are the most common color in each product photo swatch, so lighting can shift them slightly."],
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
    Output("strips", "figure"), Output("gaps", "figure"), Output("cloud", "figure"), Output("gap-note", "children"),
    Input("brand", "value"), Input("product", "value"), Input("metric", "value"),
)
def update_figures(brand, product, metric):
    meds = med_de if metric == "de" else med_dl
    note = (f"Median gap: dark {meds['dark']:.2f}, medium {meds['medium']:.2f}, light {meds['light']:.2f}. "
            f"Each gray dot is one pair of neighboring shades in a product (products with 5+ shades). "
            f"The line is the median in each 5-unit L* bin.")
    if brand:
        sel = gaps[gaps.brand == brand]
        if product:
            sel = sel[sel.product_id == product]
        col = METRICS[metric][0]
        d = sel.loc[sel.band == "dark", col].median()
        l = sel.loc[sel.band == "light", col].median()
        who = product.split(" | ")[1] if product else brand
        if not sel.empty:
            note += (f" Selected ({who}): dark {d:.2f}, light {l:.2f}." if pd.notna(d) and pd.notna(l)
                     else f" Selected ({who}) has no dark-shade pairs to compare." if pd.isna(d) else "")
    return strip_figure(brand, product), gap_figure(metric, brand, product), cloud_figure(brand, product), note


if __name__ == "__main__":
    app.run(debug=False, port=8050)
