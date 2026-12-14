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
| `data/shades_clean.csv` | One row per shade with L*, a*, b*, hue angle and chroma |
| `data/gaps.csv` | One row per pair of neighboring shades in a product |
| `data/band_summary.csv` | Median gap per lightness band with 95% bootstrap interval |
| `requirements.txt` | Python libraries needed |

## Views and interaction

The page opens with the main findings and a note on where the colors come from, then four views:

- **Shade strips:** one row per product. Each square is a shade in its photographed color, placed by lightness L\*, on a neutral gray background with a thin white outline. With no brand selected it shows the 20 largest shade ranges. Wider spacing means a bigger jump between shades.
- **Gap scatter:** every pair of neighboring shades in a product (products with 5+ shades). x = lightness of the pair, y = size of the jump to the next shade, black line = median per 5-unit L\* bin.
- **Median gap by band:** the median gap for light, medium and dark shades with a 95% bootstrap interval. This shows the headline comparison (2.7× in ΔL\*, 1.3× in ΔE 2000) directly instead of only in a stat card.
- **3D undertone slice:** answers one task, comparing undertones of shades that share the same lightness. A slider (or the Dark / Medium / Light buttons) picks an L\* range; shades inside it are shown in color between two translucent planes, and everything else fades. A side panel reports how many shades fall in the slice, their hue-angle spread, and sample swatches from the reddest and most golden quarter.
- **Gap measure toggle:** switches the gap views between perceived difference (CIEDE2000 ΔE) and lightness step (ΔL\*).
- **Linking:** choose a brand or product from the dropdowns, or click any square, dot or 3D point. The selection is highlighted in every view. **Reset** clears it.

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
6. Added hue angle (undertone: lower = redder, higher = more golden) and chroma (color strength).
7. For each product with 5+ shades, sorted shades by L* and measured the gap between each shade and the next with CIEDE2000 and with ΔL*.
8. Computed the median gap per lightness band with a 95% interval (cluster bootstrap over products, 1,000 samples).

Bands used throughout: **dark** L* < 50, **medium** 50–70, **light** L* > 70.

## Findings

| | Value |
|---|---|
| Share of shades that are dark / light | 17% / 52% |
| Brands with no dark shade | 13 of 107 |
| Median lightness step (ΔL\*): dark vs. light | 2.19 [95% CI 1.93–2.42] vs. 0.81 [0.73–0.88]: **2.7× larger** for dark |
| Median perceived difference (CIEDE2000): dark vs. light | 4.18 [3.93–4.55] vs. 3.29 [3.17–3.41]: **1.27× larger** for dark |
| Median undertone change between neighbors (a\*b\* distance): dark vs. light | 5.5 vs. 4.7 |

Intervals come from a cluster bootstrap that resamples products (1,000 samples), because pairs from the same product are not independent. Neighboring light shades barely change in lightness, but they still change in undertone and color strength nearly as much as dark neighbors, which is why the gap is smaller in ΔE 2000 (which counts undertone) than in ΔL\*. Dark shades also sit at redder hue angles overall (middle 50%: 48°–58° for dark vs. 60°–71° for light).

**Limitation:** every color is the most common color in a product photo swatch, so lighting and photo processing shift L\*, a\* and b\* for every shade. All numbers describe photographed colors, not measured skin-on colors.

## Design decisions

| Data variable | Type | Mark | Channel | Reason |
|---|---|---|---|---|
| Shade color | Color (3 values) | Square / point | True color (hex) | The real color is the data; it is the most direct encoding |
| Lightness L* | Quantitative | Square, point | x-position (strips, gap chart), z-position (3D) | Position is the most accurate channel; same axis direction (light → dark) in both 2D views |
| Gap to next shade | Quantitative | Point, line | y-position | Position for accurate comparison; median line summarizes thousands of points |
| a*, b* (undertone) | Quantitative | Point | x/y position in 3D | Shows undertone spread as context |
| Product / brand | Categorical | Row, highlight | y-position (row), blue highlight | Rows allow side-by-side comparison; blue is not a skin tone, so it can't be confused with a shade |

- **CIELAB instead of HSL:** CIELAB is perceptually uniform, so equal distances look equally different. Gaps are measured with CIEDE2000, the standard perceived-difference formula.
- **3D has one specific task:** a full 3D cloud of 6,700 points hides points behind each other (occlusion). So the 3D view shows one lightness slice at a time, which supports the task 2D lightness views cannot: comparing undertone (a\*, b\*) among shades with the same lightness. The 2D strips and gap charts carry the main comparison.
- **Neutral gray background (RGB 128, L\* ≈ 54) behind swatches:** a swatch looks lighter or darker depending on what surrounds it (simultaneous contrast), so a hue-free mid-gray keeps colors honest. A thin white outline on each swatch keeps mid-tone shades, which are close to the gray, easy to see.
- **The headline claim is shown, not only stated:** the median-by-band chart with intervals puts the 2.7× comparison on screen with its uncertainty.

## References

- Amaka, O. & Thomas, A. (2021). *The Naked Truth.* The Pudding. https://pudding.cool/2021/03/foundation-names/
- The Pudding (2018). *Beauty Brawl: Makeup Shades.* https://pudding.cool/2018/06/makeup-shades/
- TidyTuesday (2021-03-30). *Makeup Shades.* https://rfordatascience.github.io/tidytuesday/data/2021/2021-03-30/readme.html
- Luo, M. R., Cui, G. & Rigg, B. (2001). The development of the CIE 2000 colour-difference formula: CIEDE2000. *Color Research & Application*, 26(5), 340–350.
- Sharma, G., Wu, W. & Dalal, E. N. (2005). The CIEDE2000 color-difference formula: implementation notes, supplementary test data, and mathematical observations. *Color Research & Application*, 30(1), 21–30.

## Tools

Python, Plotly Dash, pandas, NumPy.
