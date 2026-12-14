# Soil Advisor

An explainable crop-suitability screen linked to CropRetain's existing market comparison.

## What it does
`POST /soil/advise` takes any of: `soil_ph`, `soil_texture`, `season`, `irrigation` (at least one of pH/texture/season is required), plus an optional pair `quantity_kg` + `location`.

For each crop that has cited rules (all 10 catalogue crops: **Paddy (Rice), Soybean, Chana (Gram), Maize, Wheat, Groundnut, Sugarcane, Tomato, Potato, Onion**) it returns, check by check, whether the input falls inside what the cited sources report, with the source for each check. There is no invented score: results read "2 of 3 checks matched". Crops that match every assessed check are listed first; ties are broken by number of checks assessed, then alphabetically, so a tie is not a recommendation of one crop over another.

If `quantity_kg` and `location` are given, each crop also carries the estimated net return from the **existing** `market._compare_markets_core` → `transport_optimizer.net_profit_breakdown` path. The Soil Advisor adds no financial calculation of its own.

`GET /soil/options` lists the allowed input values and known locations.

## Data labels
| Label | Meaning here |
|---|---|
| `ESTIMATED` | Rule-check result; estimated net return (always an estimate) |
| `LIVE` / `DEMO` | Price data behind a market, per market, exactly as the market comparison reports it |
| `UNAVAILABLE` | Crop with no cited rules, or no market data for the crop |

Inputs are echoed with `provenance: USER_PROVIDED`.

## Sources and their limits
Rules live in `backend/app/services/soil_crop_rules.py`; every claim has a source id (TNAU Agritech, NSDC, Vikaspedia, NHB, ICAR-IARI notes, FAO). Paddy, Soybean and Chana sources were read on 2026-10-17; the sources for Maize, Wheat, Groundnut, Sugarcane, Tomato, Potato and Onion were read on 2026-12-13. Vikaspedia pages render client-side, so their wording was checked via search extracts: open each link in a browser to confirm before quoting.

### Coverage by crop
| Crop | pH | Texture | Season | Water note |
|---|---|---|---|---|
| Paddy (Rice) | 2 sources | 2 | not assessed | yes |
| Soybean | 3 | 2 | yes | yes |
| Chana (Gram) | 1 | 1 | yes | yes |
| Maize | 1 | 1 (interpreted) | yes | yes |
| Wheat | 2 | 2 | yes | yes |
| Groundnut | 1 | 1 | yes | no |
| Sugarcane | 1 | 1 (interpreted) | not assessed | yes |
| Tomato | 3 | 3 | not assessed | yes |
| Potato | 2 | 1 | yes | no |
| Onion | 2 | 1 (interpreted) | yes | no |

Where the table says "not assessed" no season claim could be mapped onto kharif/rabi/zaid without inventing a conversion (sugarcane is planted in autumn, spring or adsali windows; tomato is grown almost all year; no verified season claim for paddy). Groundnut, Potato and Onion have no water note because no sourced water requirement was verified.
- **None is specific to Chhattisgarh or a district.** Treat output as a first screen; confirm with a Soil Health Card, soil test or the local KVK.
- **Sources disagree** (e.g. soybean pH 6.0–7.5 vs "optimal 5.5–6.5"; tomato pH 6.5–7.5 (TNAU) vs 6.0–7.0 (NHB) vs 6.0–8.5 (TNAU organic); wheat 6–8 vs 6–7 (FAO); onion 5.8–6.5 (NHB) vs 6.0–7.5 (Vikaspedia); potato 5.2–6.4 vs 4.8–5.4). They are kept as separate claims; the UI shows which ranges contain the value and warns when sources disagree.
- **Not Chhattisgarh-specific, and some are global.** Wheat, Sugarcane and Tomato use FAO material, which is not India-specific; TNAU's potato pH comes from a hill-region page and is labelled as such.
- Texture claims that name a range (Soybean "sandy loam to clayey", Sugarcane "sandy loam to clay loam", Onion "sandy loam to clay", Tomato "loamy", Maize "sandy loam to silty loam") are expanded to explicit classes by us and flagged `interpreted`. Maize's "silty loam" has no class of its own in the texture list and is read as loam.
- Paddy has no season rule (none was verified), so season is reported as not assessed for paddy.
- Water requirements are shown as notes with their source, never pass/fail, because mapping "rainfed/limited/assured" to millimetres would need an invented conversion.
- A crop added to the catalogue stays `UNAVAILABLE` until a citable source is added to `soil_crop_rules.py` (`test_every_catalogue_crop_has_cited_rules` fails until it is).

## Soil-test rating (`POST /soil/health-check`)
Takes any of `organic_carbon` (%), `nitrogen`, `phosphorus`, `potassium` (kg/ha), `ph`, `ec` (at least one) and rates each against one cited chart (TNAU Soil Rating Chart, read 2026-10-22): low / medium / high for nutrients, class names for pH and EC. `needs_attention` lists low nutrients and non-normal pH/EC; values you did not give appear under `not_provided`, never estimated.
- The chart is inconsistent in places, and the result says so rather than guessing: organic-carbon "medium" is printed as 0.5-7.5 % but "high" starts above 0.75 %, so we read medium as 0.5-0.75 % (flagged `interpreted`); pH 8.5-8.9 has no class (`unclassified`); the chart does not say which class the exact EC values 1, 2 and 4 belong to (we use [1,2), [2,4], >4, flagged).
- EC is printed by the source as "milli mhos/cm2"; confirm the unit on your own report.
- It gives **no fertiliser quantities** (none are cited). It is Tamil Nadu material, not Chhattisgarh-specific; confirm with your Soil Health Card or KVK.
- `POST /soil/advise` also accepts these soil-test values and returns the same ratings as `soil_health`. They do not change the crop checks. There is no UI yet.

## Not included
Photo- or sensor-based soil detection, district-specific rules, crop-specific nutrient requirements, fertiliser doses, yield prediction, and cultivation-cost accounting (net return excludes seed, fertiliser, labour and irrigation costs).

## Auth
Unauthenticated, like `/market/compare` and `/advisor/recommend` which it builds on; the frontend route is farmer-only. Nothing is stored.

## Translations
The 54 UI keys (`navSoil`, `soil.*`) were drafted by an AI assistant for all 14 non-English locales and **need native-speaker review** (especially Odia, Assamese, Bhojpuri, Maithili). The 4 water-note keys added for Maize, Wheat, Sugarcane and Tomato (`soil.note.maize_water`, `wheat_water`, `sugarcane_water`, `tomato_water`) are AI-drafted in Hindi and Marathi only (also needs review); the other 12 locales carry the English text until translated and show up as `english-copy` in `npm run i18n:validate`. Server-supplied source titles stay in English.

## Tests
`backend/tests/test_soil_advisor.py` (42 tests) and `backend/tests/test_soil_health.py` (rating boundaries, chart-gap flags, no-dose, endpoint validation): citation integrity (every source used, every claim cited, every water note has a translation key), full-catalogue coverage, disagreeing sources, UNAVAILABLE handling, input validation, and that net-return figures equal an independent `net_profit_breakdown` call.
