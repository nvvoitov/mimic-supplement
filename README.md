# Measuring Platformization: A MIMIC Model of Digital Platform Penetration

**Dissertation, chapter 2 (December 2026).** See the [replication package](replication/README.md) for the complete within/between model, country bootstrap, external checks and revised conditional consumption estimates. The original article notebook and data remain below.

Reproduction supplement accompanying the article. This repository bundles the
analysis notebook and the cached World Bank data extract used in the paper, so
that all results, tables, and figures can be regenerated end-to-end.

The notebook estimates a single-factor MIMIC (Multiple Indicators, Multiple
Causes) structural equation model of platformization across 86 economies,
2000–2022, using World Bank Open Data. The latent score is then translated
into a share of GDP via household consumption.

## Contents

- [`voytov_mimic_source.ipynb`](voytov_mimic_source.ipynb) — fully annotated
  reproduction notebook.
- [`world_bank_data_0223.csv`](world_bank_data_0223.csv) — cached World Bank
  indicator extract (vintage: 2026-02-23) used to produce the article's
  results.
- [`requirements.txt`](requirements.txt) — pinned Python dependencies.
- [`LICENSE`](LICENSE) — MIT license covering the code.
- [`DATA_LICENSE.md`](DATA_LICENSE.md) — CC BY 4.0 terms and attribution for the
  bundled World Bank data extract.

## Pipeline

1. **Data** — 7 platform-penetration indicators (η → Y) and 9 Schumpeterian
   causes (X → η) drawn from the World Bank.
2. **Preparation** — log-transform skewed variables, drop indicators with >80%
   missing values, drop countries below a 30% completeness threshold, listwise
   delete remaining gaps.
3. **MIMIC SEM with Mundlak decomposition** — single latent factor `platform`
   identified by λ=1 on internet penetration; causes are split into
   within-country (short-run) and between-country (long-run) components.
   Estimator: DWLS.
4. **Robustness** — 500-iteration cluster bootstrap (resampling countries) and
   leave-one-country-out (LOCO) diagnostics.
5. **Monetary assessment** — latent score η rescaled to [0, internet
   penetration], then multiplied by household-consumption share of GDP to
   express platformization as a share of GDP.

## Reproducing the results

The notebook was developed with **Python 3.13.9**.

```bash
git clone https://github.com/nvvoitov/mimic-supplement.git
cd mimic-supplement

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
jupyter lab voytov_mimic_source.ipynb
```

By default the notebook loads the bundled `world_bank_data_0223.csv` cache and
runs end-to-end without any network access. To re-download the indicators live
from the World Bank, set `REFRESH_DATA = True` in Section 3 of the notebook;
this overwrites the cache with the current vintage and may produce slightly
different numbers as the World Bank revises its series.

Figures are written to a `figures/` directory by the `save_fig` helper. Calls
to `save_fig` are commented out by default — uncomment the lines below each
plot to export publication-quality (~300+ DPI) PNGs.

## Data source

All indicators are sourced from
[World Bank Open Data](https://data.worldbank.org/) via the
[`wbgapi`](https://pypi.org/project/wbgapi/) client. The bundled CSV is a
snapshot taken on 2026-02-23 and is the exact extract used in the article.

## Citation

If you use this code or data, please cite the accompanying article. A
`CITATION.cff` will be added on publication.

When reusing the bundled dataset, please additionally cite the World Bank as
required by CC BY 4.0 — see [`DATA_LICENSE.md`](DATA_LICENSE.md) for the
recommended citation.

## License

This repository is dual-licensed:

- **Code** (the notebook and any scripts) — [MIT License](LICENSE).
- **Data** (`world_bank_data_0223.csv`) — Creative Commons Attribution 4.0
  International (**CC BY 4.0**), inherited from
  [World Bank Open Data](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets).
  See [`DATA_LICENSE.md`](DATA_LICENSE.md) for the full terms and required
  attribution.
