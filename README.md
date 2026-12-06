# The Hidden Truth: Visualizing Makeup Shade Gaps in 3D Color Space

An interactive Python dashboard (Plotly Dash) showing that foundation shade *counts* hide how unevenly shades are spread, and that the steps between neighboring shades get bigger at the dark end.

## Run it

1. Install Python 3.9 or newer.
2. Open a terminal in this folder (the one that contains `app.py`).
3. Install the libraries:
   ```
   pip install -r requirements.txt
   ```
4. Build the cleaned data (only needed once; the cleaned files are already included):
   ```
   python prepare_data.py
   ```
5. Start the dashboard:
   ```
   python app.py
   ```
6. Open http://127.0.0.1:8050 in a browser. Press `Ctrl+C` in the terminal to stop it.

## Files

| File | What it does |
|---|---|
| `app.py` | The dashboard: layout, three linked views, callbacks |
| `prepare_data.py` | Cleans the raw data, converts colors to CIELAB, computes gaps |
| `assets/style.css` | Page styling (Dash loads it automatically) |
| `data/allShades.csv` | Raw data from The Pudding via TidyTuesday |
| `data/shades_clean.csv` | One row per shade with L*, a*, b* |
| `data/gaps.csv` | One row per pair of neighboring shades in a product |
| `requirements.txt` | Python libraries needed |

## Views and interaction

- **Shade strips (main view):** one row per product; each square is a shade in its true color, placed by lightness L*. With no brand selected it shows the 20 largest shade ranges. Wider spacing = bigger jump between shades.
- **Gap chart (main view):** every pair of neighboring shades in a product (products with 5+ shades). x = lightness of the pair, y = size of the jump to the next shade. The black line is the median per 5-unit L* bin. A toggle switches between two gap measures: perceived difference (CIEDE2000 ΔE) and lightness step (ΔL*).
- **3D CIELAB cloud (context view):** every shade at (a*, b*, L*) in its true color. Drag to rotate.
- **Linking:** choose a brand or product from the dropdowns, or click any square, dot or 3D point. The selection is highlighted in all three views. **Reset** clears it.

## Data

- Source: The Pudding, "The Naked Truth" (Amaka & Thomas, 2021), shared through TidyTuesday 2021-03-30: https://rfordatascience.github.io/tidytuesday/data/2021/2021-03-30/readme.html
- Type: tabular CSV. Raw size: 6,816 shades, 107 brands, 328 products.
- Each hex color is the most common color in the product's swatch photo on Sephora or Ulta, so photo lighting can shift colors slightly.

### Cleaning (`prepare_data.py`)

1. Removed the scraper's duplicate rows for the swatch marked "Selected" on the product page.
2. Removed L.A. Girl "Pro Matte Mixing Pigment" (blue, orange, white and yellow pigments, not a skin shade range).
3. Removed exact repeats of the same color within the same product.
4. Result: **6,700 shades, 107 brands, 327 products.**
5. Converted every hex color to CIELAB (sRGB, D65 white point).
6. For each product with 5+ shades, sorted shades by L* and measured the gap between each shade and the next with CIEDE2000 and with ΔL*.

Bands used throughout: **dark** L* < 50, **medium** 50–70, **light** L* > 70.

## Findings

| | Value |
|---|---|
| Share of shades that are dark / light | 17% / 52% |
| Brands with no dark shade | 13 of 107 |
| Median lightness step (ΔL*): dark vs. light | 2.18 vs. 0.81 (**2.7× larger** for dark) |
| Median perceived difference (CIEDE2000): dark vs. light | 4.18 vs. 3.29 (**1.27× larger** for dark) |

Light shades are packed closely in lightness but vary more in undertone, so the gap is largest in the lightness measure and smaller, but still present, in overall perceived difference.

## Design decisions

| Data variable | Type | Mark | Channel | Reason |
|---|---|---|---|---|
| Shade color | Color (3 values) | Square / point | True color (hex) | The real color is the data; it is the most direct encoding |
| Lightness L* | Quantitative | Square, point | x-position (strips, gap chart), z-position (3D) | Position is the most accurate channel; same axis direction (light → dark) in both 2D views |
| Gap to next shade | Quantitative | Point, line | y-position | Position for accurate comparison; median line summarizes thousands of points |
| a*, b* (undertone) | Quantitative | Point | x/y position in 3D | Shows undertone spread as context |
| Product / brand | Categorical | Row, highlight | y-position (row), blue highlight | Rows allow side-by-side comparison; blue is not a skin tone, so it can't be confused with a shade |

- **CIELAB instead of HSL:** CIELAB is perceptually uniform, so equal distances look equally different. Gaps are measured with CIEDE2000, the standard perceived-difference formula.
- **2D views carry the comparison, 3D is context:** 6,700 points in a rotating cloud hide each other (occlusion), so the strips and gap chart are larger and the 3D view is smaller.
- **Neutral gray background (RGB 128, L* ≈ 54) behind swatches:** a swatch looks lighter or darker depending on what surrounds it (simultaneous contrast), so a hue-free mid-gray keeps colors honest.

## References

- Amaka, O. & Thomas, A. (2021). *The Naked Truth.* The Pudding. https://pudding.cool/2021/03/foundation-names/
- The Pudding (2018). *Beauty Brawl: Makeup Shades.* https://pudding.cool/2018/06/makeup-shades/
- TidyTuesday (2021-03-30). *Makeup Shades.* https://rfordatascience.github.io/tidytuesday/data/2021/2021-03-30/readme.html
- Sharma, G., Wu, W. & Dalal, E. N. (2005). The CIEDE2000 color-difference formula: implementation notes, supplementary test data, and mathematical observations. *Color Research & Application*, 30(1), 21–30.

## Tools

Python, Plotly Dash, pandas, NumPy.
