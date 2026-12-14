"""
prepare_data.py
Cleans The Pudding's makeup shade data and converts every shade to CIELAB.

Input : data/allShades.csv  (The Pudding via TidyTuesday, 2021-03-30)
Output: data/shades_clean.csv  one row per shade, with L*, a*, b*
        data/gaps.csv          one row per pair of neighboring shades in a product

Run:  python prepare_data.py
"""
import numpy as np
import pandas as pd

RAW = "data/allShades.csv"
DARK_MAX = 50    # L* below 50  = dark shade
LIGHT_MIN = 70   # L* above 70  = light shade
MIN_SHADES = 5   # products with fewer shades are left out of the gap chart
N_BOOT = 1000    # bootstrap resamples for the 95% interval on each median


# ---------- color conversion: hex -> sRGB -> XYZ (D65) -> CIELAB ----------
def hex_to_lab(hex_code):
    h = hex_code.lstrip("#")
    rgb = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = m @ lin
    white = np.array([0.95047, 1.00000, 1.08883])          # D65 reference white
    t = xyz / white
    f = np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)
    L = 116 * f[1] - 16
    a = 500 * (f[0] - f[1])
    b = 200 * (f[1] - f[2])
    return L, a, b


# ---------- CIEDE2000 color difference (how different two colors LOOK) ----------
def delta_e_2000(lab1, lab2):
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cbar = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0
    else:
        dhp = h2p - h1p
        if dhp > 180:
            dhp -= 360
        elif dhp < -180:
            dhp += 360
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp / 2))
    Lbarp = (L1 + L2) / 2
    Cbarp = (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbarp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbarp = (h1p + h2p + 360) / 2
    else:
        hbarp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * np.cos(np.radians(hbarp - 30)) + 0.24 * np.cos(np.radians(2 * hbarp))
         + 0.32 * np.cos(np.radians(3 * hbarp + 6)) - 0.20 * np.cos(np.radians(4 * hbarp - 63)))
    dtheta = 30 * np.exp(-(((hbarp - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbarp - 50) ** 2 / np.sqrt(20 + (Lbarp - 50) ** 2)
    Sc = 1 + 0.045 * Cbarp
    Sh = 1 + 0.015 * Cbarp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return float(np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2
                         + Rt * (dCp / Sc) * (dHp / Sh)))


def band(L):
    if L < DARK_MAX:
        return "dark"
    if L > LIGHT_MIN:
        return "light"
    return "medium"


def main():
    df = pd.read_csv(RAW)
    n_raw = len(df)

    # 1. Remove the scraper's "selected" duplicate of the swatch that was highlighted on the page
    df["description"] = (df["description"]
                         .str.replace(r"\s*-?\s*selected\s*$", "", regex=True, case=False).str.strip())
    df = df.drop_duplicates(["brand", "product", "description"])
    # 2. Remove a product that is not a skin shade range (color pigments: blue, orange, white, yellow)
    df = df[~((df["brand"] == "L.A. Girl") & (df["product"] == "Pro Matte Mixing Pigment"))]
    # 3. Remove exact repeats of the same color in the same product
    df = df.drop_duplicates(["brand", "product", "hex"])
    n_clean = len(df)

    # 4. Convert to CIELAB
    lab = df["hex"].apply(hex_to_lab)
    df["L"] = [round(v[0], 2) for v in lab]
    df["a"] = [round(v[1], 2) for v in lab]
    df["b"] = [round(v[2], 2) for v in lab]
    df["band"] = df["L"].apply(band)
    # undertone: hue angle (0 deg = red/pink, 90 deg = yellow) and chroma (color strength)
    df["hue"] = np.round(np.degrees(np.arctan2(df["b"], df["a"])), 1)
    df["chroma"] = np.round(np.hypot(df["a"], df["b"]), 2)
    df["shade_label"] = df["description"].fillna(df["specific"]).fillna("")
    df["product_id"] = df["brand"] + " | " + df["product"]

    shades = df[["product_id", "brand", "product", "shade_label", "hex", "L", "a", "b", "hue", "chroma", "band"]]
    shades.to_csv("data/shades_clean.csv", index=False)

    # 5. Gaps: sort each product's shades light->dark, measure CIEDE2000 between neighbors
    rows = []
    for pid, g in shades.groupby("product_id"):
        if len(g) < MIN_SHADES:
            continue
        g = g.sort_values("L")
        recs = g.to_dict("records")
        for s1, s2 in zip(recs[:-1], recs[1:]):
            mid = (s1["L"] + s2["L"]) / 2
            rows.append({
                "product_id": pid, "brand": s1["brand"], "product": s1["product"],
                "L_mid": round(mid, 2), "band": band(mid),
                "gap_de2000": round(delta_e_2000((s1["L"], s1["a"], s1["b"]),
                                                 (s2["L"], s2["a"], s2["b"])), 3),
                "gap_dL": round(s2["L"] - s1["L"], 3),
                "from_hex": s1["hex"], "to_hex": s2["hex"],
                "from_label": s1["shade_label"], "to_label": s2["shade_label"],
            })
    gaps = pd.DataFrame(rows)
    gaps.to_csv("data/gaps.csv", index=False)

    # 6. Median gap per band with a 95% interval.
    #    Products are resampled (cluster bootstrap) because pairs from the same product are not independent.
    rng = np.random.default_rng(42)
    pids = gaps["product_id"].unique()
    by_pid = {pid: g for pid, g in gaps.groupby("product_id")}
    boot = {(m, b): [] for m in ("gap_de2000", "gap_dL") for b in ("dark", "medium", "light")}
    for _ in range(N_BOOT):
        sample = pd.concat([by_pid[p] for p in rng.choice(pids, size=len(pids), replace=True)])
        med_s = sample.groupby("band")[["gap_de2000", "gap_dL"]].median()
        for (m, b) in boot:
            if b in med_s.index:
                boot[(m, b)].append(med_s.loc[b, m])
    rows = []
    for (m, b), vals in boot.items():
        sub = gaps.loc[gaps["band"] == b, m]
        rows.append({"metric": m, "band": b, "median": round(sub.median(), 3),
                     "ci_low": round(np.percentile(vals, 2.5), 3), "ci_high": round(np.percentile(vals, 97.5), 3),
                     "pairs": len(sub)})
    summary = pd.DataFrame(rows)
    summary.to_csv("data/band_summary.csv", index=False)

    # 7. Summary printed for the report
    per_brand_dark = shades.groupby("brand")["band"].apply(lambda s: (s == "dark").sum())
    med = gaps.groupby("band")["gap_de2000"].median()
    print(f"raw rows: {n_raw}   after cleaning: {n_clean}")
    print(f"brands: {shades.brand.nunique()}   products: {shades.product_id.nunique()}")
    print("share of shades by band:")
    print(shades["band"].value_counts(normalize=True).round(3).to_string())
    print(f"brands with no dark shade: {(per_brand_dark == 0).sum()} of {len(per_brand_dark)}")
    print(f"products in gap chart: {gaps.product_id.nunique()}   neighbor pairs: {len(gaps)}")
    print("median CIEDE2000 gap between neighbors, by band:")
    print(med.round(2).to_string())
    print(f"dark / light gap ratio (CIEDE2000): {med['dark'] / med['light']:.2f}")
    mdl = gaps.groupby("band")["gap_dL"].median()
    print("median lightness step (delta L*) by band:")
    print(mdl.round(2).to_string())
    print(f"dark / light gap ratio (delta L*): {mdl['dark'] / mdl['light']:.2f}")
    print("median gap with 95% bootstrap interval:")
    print(summary.to_string(index=False))
    print("undertone (hue angle) spread by lightness band, 5th-95th percentile:")
    for b in ("dark", "medium", "light"):
        h = shades.loc[shades["band"] == b, "hue"]
        print(f"  {b}: {h.quantile(.05):.0f} to {h.quantile(.95):.0f} deg (width {h.quantile(.95) - h.quantile(.05):.0f})")


if __name__ == "__main__":
    main()
