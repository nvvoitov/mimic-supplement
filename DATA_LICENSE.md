# Data sources and attribution

The repository distributes source code under the [MIT license](LICENSE). The scripts can retrieve observations from the World Bank and Eurostat. Cite the relevant data providers and the download date when using the resulting local files. Check the applicable source terms, including any indicator-specific third-party terms, before redistribution.

## World Bank

* [World Development Indicators](https://databank.worldbank.org/source/world-development-indicators), including household and NPISH final consumption expenditure as a share of GDP (`NE.CON.PRVT.ZS`), GDP in current US dollars (`NY.GDP.MKTP.CD`) for the article workflow and fifteen model variables. The complete code list is in [sources.py](replication/sources.py).
* [Worldwide Governance Indicators](https://www.worldbank.org/en/publication/worldwide-governance-indicators), Regulatory Quality percentile ranks in the 2023 update. This is the sixteenth model variable.
* [Country metadata](https://api.worldbank.org/v2/country?format=json&per_page=400) for income group and region labels.
* [World Bank terms of use for datasets](https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets).

## Eurostat

* [Internet purchases by individuals](https://ec.europa.eu/eurostat/databrowser/view/isoc_ec_ib20/default/table?lang=en), dataset `isoc_ec_ib20`, indicator `I_BLT12`.
* [Online purchases from private individuals](https://ec.europa.eu/eurostat/databrowser/view/isoc_ec_ce_i/default/table?lang=en), dataset `isoc_ec_ce_i`, indicator `I_BANY_PP`.
* [Eurostat copyright and reuse policy](https://ec.europa.eu/eurostat/about-us/policies/copyright).

The external comparisons use 2022 data, all individuals aged 16–74, unit `PC_IND`. Scores, transformations, estimates and interpretations are the authors' work. The data providers do not endorse the conclusions.
