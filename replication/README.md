# Chapter 2 · Country-level platformisation

The release in this directory reproduces the dissertation's full within/between MIMIC model, country-cluster intervals, two sensitivity analyses and two figures. Its inputs are frozen. The calculation does not query live databases or run the historical notebook.

## Reproduce

From this directory, use Python 3.13 in a clean virtual environment. The reference run used CPython 3.13.9 and the versions in `requirements.txt`.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B verify.py
python -B run.py --target reproduction
```

`verify.py` checks the archived inputs and reference outputs, refits the point model and checks the first country draw. `run.py` estimates everything from scratch, redraws the figures and runs the checks against the new files. Its destination must be empty or new. For a quick installation check use `python -B run.py --target smoke --draws 20`. Use the default 2,000 draws for the chapter. The model fitting code sets numerical libraries to one thread. Minor numerical differences can arise across BLAS libraries and operating systems.

## Sources and dates

The seven files under `inputs/` are checked against `inputs.sha256` before estimation. The source URLs below document provenance. A live download may represent a more recent vintage.

* `world_bank_data_0223.csv` is the original research extract of 16 World Bank series, including regulatory quality from the [Worldwide Governance Indicators](https://www.worldbank.org/en/publication/worldwide-governance-indicators) and economic indicators from [World Development Indicators](https://databank.worldbank.org/source/world-development-indicators). It spans 2000–2024. Estimation ends in 2022. The extract has no embedded API revision date. The mapping to indicator codes is in `replicate.py`.
* [World Bank NE.CON.PRVT.ZS](https://api.worldbank.org/v2/country/all/indicator/NE.CON.PRVT.ZS?date=2010:2022&format=json&per_page=5000) is household and NPISH final consumption expenditure as a percentage of GDP. `NE.CON.PRVT.ZS_2010-22.json` was retrieved on 12 December 2026. Its WDI release date is 11 November 2026. [World Bank country metadata](https://api.worldbank.org/v2/country?format=json&per_page=400) in `countries_2026-12-12.json` fixes income and region memberships as of 12 December 2026 across the entire panel.
* `wb_hh_consumption_2026-06.csv` and `wb_countries_2026-06.csv` preserve the earlier calculation for comparison. The former is a reconstruction. The consumption share was recovered by inversion from 512 June results. The zero-index observation uses October data, and four unavailable observations remain missing. The 86 sample countries retain their June labels. The other 131 labels in the archive come from October. The source column records this distinction.
* Eurostat [isoc_ec_ib20](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_ec_ib20?lang=en&time=2022&unit=PC_IND&ind_type=IND_TOTAL&indic_is=I_BLT12) and [isoc_ec_ce_i](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/isoc_ec_ce_i?lang=en&time=2022&unit=PC_IND&ind_type=IND_TOTAL) are the 2022 ICT surveys of individuals, updated 17 April 2026 and retrieved 12 December 2026. The measures are online purchases within 12 months (`I_BLT12`) and online purchases of goods, household services, transport or accommodation from private individuals within three months (`I_BANY_PP`). The unit is percentage of all individuals aged 16–74. The scripts use the two local JSON snapshots and harmonise Greece's EL and GR codes. Neither measure enters estimation.

## Model and uncertainty

Of 217 economies, 207 have at least 30% complete cells in 2000–2022. Complete cases on the 16 series yield 517 country-years in 86 countries over 2010–2022. Sixteen countries supply a single year each. No missing values are imputed. Trade openness, mobile subscriptions, private credit, ATM density and secure server density are transformed with log(1 + x) before any decomposition.

The full model uses country means and deviations from those means for nine variables. All seven measurement indicators share a single factor. Its scale is set by fixing the Internet-user loading to one. We use semopy DWLS with SLSQP. The pooled alternative uses the nine original predictors. The reported CFI, TLI and RMSEA are descriptive semopy outputs without panel corrections. The reported R² is explained factor variance divided by explained plus residual factor variance.

* The full model uses 2,000 draws with NumPy default_rng and seed 20260927. Each draw samples 86 countries with replacement and retains all their observations. Recomputed within-country means would be identical for each copy. Every draw re-estimates all free parameters. The reduced model uses 500 draws with RandomState and the same seed to reproduce the historical script. We also omit one country in turn from the full model.
* Percentile limits are the 2.5th and 97.5th percentiles of successful fits, calculated separately for every coefficient, variance and paired between-minus-within contrast. The fixed loading has a degenerate distribution by construction. Intervals are pointwise. Clustering allows dependence within countries and assumes independence across them. Residual variances close to zero are retained. They complicate nominal coverage.
* For the normalized index, multiply the min–max factor score on the entire reference panel by the percentage of Internet users. In the main scenario the monetary equivalent in percent of GDP is this index multiplied by the consumption share and divided by 100. This assumes the spending fraction equals the index divided by 100. Neither the fraction nor a bound on actual expenditure is identified from the data. Four country-years lack consumption data. Group means weight each observed country equally.
* For group intervals each bootstrap fit scores the same reference panel and recalculates its extrema. These intervals condition on group membership, consumption data, scaling rule and spending assumption. Alternative calculations use half the assumed intensity, 5th–95th percentile anchors with clipping, and fractional ranks. The survey comparison uses 5,000 paired draws of the 26 common countries, fixed 2022 scores, midranks and the same seed. These draws do not refit the model.

## Results and interpretation

| Check | Estimate | 95% country bootstrap interval | Successful fits |
| --- | ---: | ---: | ---: |
| Full model, between-country R&D | −1.948 | [−5.010, 0.578] | 2,000 / 2,000 |
| Full model, first 500 draws | −1.948 | [−5.226, 0.611] | 500 / 500 |
| Pooled R&D, original reduced model | −2.885 | [−6.408, −0.339] | 500 / 500 |

An independent 500-draw check reported [−4.96, 0.37] for the full model. Its resamples are unavailable. Both full-model calculations include zero. The reduced-model interval applies to a different coefficient. All 86 country omissions retained a negative between-country point estimate. In 1,098 full bootstrap draws the residual factor variance was below 1e−8.

For 2022 the main scenario gives 38.18% of GDP across 25 high-income countries and 34.87% across nine upper-middle-income countries. The earlier data give 37.72% and 34.87%. Membership is identical in 2022. The difference comes from revised consumption data. Changes in classification affect the Philippines and Sri Lanka in other years. Only seven countries appear at both endpoints of the panel.

Rank correlations with the survey measures are 0.861 and 0.709. Paired differences from using the Internet-user share alone are 0.017 [−0.079, 0.122] and 0.005 [−0.107, 0.119]. This comparison provides no clear evidence of superior ranking performance. The survey measures cannot validate monetary levels.

## Files

| Chapter output | Files under `results/` |
| --- | --- |
| Sample and fit | `sample_audit.csv`, `fit.csv`, `run.json` |
| Full coefficients, loadings, residual variances and contrasts | `coefficients.csv`, `bootstrap.csv`, `failed.csv` |
| Reduced model | `reduced_coefficients.csv`, `reduced_bootstrap.csv`, `reduced_failed.csv` |
| Leave-one-country-out ranges and first 500 draws | `leave_country_out.csv`, `additional_checks.csv` |
| Factor scores, scenarios and conditional intervals | `country_year.csv`, `group_estimates.csv`, `sensitivity.csv`, `matched_endpoints.csv` |
| External survey comparison | `external_country.csv`, `external_correlations.csv` |

`figures/ch2_v6_coefficients.png` displays within- and between-country estimates and interval endpoints scaled with the original model's standard deviations. `figures/ch2_v6_survey.png` compares index scores and survey responses.
