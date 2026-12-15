# Measuring platformization with a MIMIC model

Python source for two related analyses of digital intermediation.

* [Article analysis](replication/voytov_mimic_source.py) contains the executable cells of the original article notebook as a command-line program. It fits the full within/between MIMIC model. Its 500 country bootstrap draws and leave-one-country-out exercise use the **pooled** specification. The pointwise significance comparison is descriptive.
* [Full-model bootstrap](replication/run.py) estimates a country-cluster bootstrap for the **full** specification, including paired between-minus-within contrasts. It also evaluates the pooled alternative, country omissions, scaling sensitivity and an external comparison with Eurostat surveys.

The source tree contains no notebook, input tables, figures or fitted results. A first run downloads the public inputs. Later runs reuse the local cache. For the historical data, use the offline instructions below. Updated data can change the set of complete observations, estimates, intervals and rankings.

## Installation

Run from the repository root. The tested environment uses CPython 3.13.9 and the versions listed in [replication/requirements.txt](replication/requirements.txt).

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Try the model offline

```sh
python replication/example.py
```

This example generates a panel in memory and fits the model without downloads. It prints two coefficients for the same covariate and their difference. `rnd_within` describes variation around each economy’s mean. `rnd_mean` describes variation between economies. `contrast_rnd` subtracts the first coefficient from the second. The last line shows how a bootstrap draw can include the same economy several times, always with its full history. The example checks the implementation only.

## Run with public data

```sh
python replication/run.py
python replication/voytov_mimic_source.py
```

Both commands automatically obtain missing input files in `replication/inputs/`. If the indicator CSV is absent, the scripts build it from official sources. No API key is required. To populate a new cache for both analyses without estimating anything, run the following.

```sh
python replication/sources.py --inputs ./local/inputs
```

The full-model command writes tables to `replication/reproduction/results/` and two PNG figures to `replication/reproduction/figures/`. It checks the results after estimation. The output directory must be new or empty. Use `--target` to keep multiple runs. The article script prints tables and leaves interactive plotting disabled by default. Add `--show` to open plots or `--figures ./local/article` to save self-contained Plotly HTML files. Both scripts accept `--draws` and `--seed`. The default seed is 20260927. Use a short run to check installation, then the default 2,000 full-model draws for analysis.

```sh
python replication/run.py --inputs ./local/inputs --offline --target ./local/smoke --draws 20
python replication/run.py --inputs ./local/inputs --offline --target ./local/full
python replication/verify.py --inputs ./local/inputs --offline --out ./local/full/results --figures ./local/full/figures
python replication/voytov_mimic_source.py --inputs ./local/inputs --offline
```

To refresh an analysis, specify a new empty `--inputs` directory. The downloader retains existing files. Keep an entire cache together when moving it to another machine.

## Original inputs and offline replication

If you already have the historical input archive, place the following **seven** original files together in a separate directory. Pass that directory with `--inputs` and add `--offline`. The scripts verify their SHA-256 digests before using them. A single historical CSV cannot establish the version of the remaining inputs.

| Files | Purpose |
| --- | --- |
| `world_bank_data_0223.csv` | Original 16-indicator extract, restricted to 2000–2022 for estimation |
| `wb_countries_2026-06.csv`, `wb_hh_consumption_2026-06.csv` | Earlier classifications and reconstructed consumption series for the sensitivity comparison |
| `countries_2026-12-12.json`, `NE.CON.PRVT.ZS_2010-22.json` | Country metadata and the November 2026 WDI consumption release used for the primary estimates |
| `isoc_ec_ib20_2022.json`, `isoc_ec_ce_i_2022.json` | Eurostat survey snapshots used for external comparisons |

```sh
python replication/run.py --inputs /path/to/original/inputs --offline --target ./local/historical
python replication/voytov_mimic_source.py --inputs /path/to/original/inputs --offline
```

The historical run uses the later consumption series and classification for the main scenario. The article program uses the earlier country labels and the consumption and current-dollar GDP columns supplied in the historical CSV. In an ordinary download the older reconstruction is unavailable, so legacy fields remain empty. The article program obtains the GDP series separately when needed. In all cases `--offline` prohibits downloads. It also works with an intact cache created by `sources.py`.

## Data and interpretation

The [input loader](replication/sources.py) records the public source URLs and hashes of the series used to build the CSV. It requests World Development Indicators for 2000–2022. The historical regulatory-quality percentile series `RQ.PER.RNK` is unavailable from the current WDI endpoint. The loader uses the published Rank column in the [2023 Worldwide Governance Indicators workbook](https://www.worldbank.org/content/dam/sites/govindicators/doc/wgidataset.xlsx) through 2022, retaining the original percentile scale. It harmonizes six country codes before joining the data. Missing values remain missing. The article and full-model workflows use complete observations after the original eligibility filters.

The structural model splits nine predictors into country means and within-country deviations. Seven indicators measure one latent factor, with the internet-user loading fixed at one. Estimation uses semopy DWLS with SLSQP. Each full-model bootstrap draw resamples entire country histories. Intervals are pointwise percentile intervals. The membership of the scoring panel stays fixed when computing conditional group intervals. The model does not identify causal effects.

A normalized factor score multiplied by the share of internet users gives the index. Translating it into a consumption equivalent as a percentage of GDP assumes a spending fraction equal to the index divided by 100. This assumption cannot establish actual platform turnover or its upper bound. The external comparison uses the [Eurostat online-purchase survey](https://ec.europa.eu/eurostat/databrowser/view/isoc_ec_ib20/default/table?lang=en) and [purchases from private individuals](https://ec.europa.eu/eurostat/databrowser/view/isoc_ec_ce_i/default/table?lang=en) for 2022. It checks ranks and paired differences from the internet-user share on the same economies.

The full model's `run.json` records the actual input hashes, archive flag, sample size, requested draws and successful fits. Verification checks internal consistency for every run. Reference sample sizes apply only to the verified historical input set.

## Citation and terms

Karminsky A. M. and Voytov N. V. (2026). [Platformization without platform data: A latent variable approach](https://doi.org/10.32609/j.ruje.12.180870). *Russian Journal of Economics*, 12(2), 199–229.

See the [MIT license](LICENSE) for the code and [data-source attribution](DATA_LICENSE.md) for the externally retrieved series.
