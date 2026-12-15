"""Independently check the input snapshots, resampling and reported quantities."""
import argparse
import json
from pathlib import Path
from replicate import ROOT, FULL, IND, X, sample, resample, fit, scores
import sources

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


def verify(out, figures, inputs):
    if not __debug__:
        raise RuntimeError("Run without -O to enable all checks.")
    def read(name):
        return pd.read_csv(out / (name + ".csv"))

    base, audit = sample(inputs)
    assert len(base) > 0 and base.year.between(2000, 2022).all()
    assert base.hh.notna().any() and base.country.nunique() > 1
    if inputs.archive:
        assert (len(audit),audit.eligible.sum(),base.country.nunique(),len(base)) == (217,207,86,517)
        assert (base.year.min(),base.year.max(),base.hh.notna().sum()) == (2010,2022,513)
    assert not base.duplicated(["country","year"]).any()
    within = [x+"_within" for x in X]
    np.testing.assert_allclose(base.groupby("country")[within].sum(),0,atol=1e-10)
    for x in X:
        np.testing.assert_allclose(base[x],base[x+"_within"]+base[x+"_mean"],atol=1e-10)
    pars = json.loads((out/"run.json").read_text())
    assert pars["inputs"] == inputs.hashes() and pars["archive"] == inputs.archive
    assert len(base) == pars["obs"] and pars["countries"] == base.country.nunique()
    boot = read("bootstrap")
    raw = read("coefficients").set_index("term")
    reduced = read("reduced_coefficients").set_index("term")
    assert pars["loco_successful"] == read("leave_country_out").omitted.nunique() == pars["countries"]
    assert pars["successful"] == len(boot)
    assert pars["attempted"] == len(boot)+len(read("failed"))
    assert pars["reduced_attempted"] == len(read("reduced_bootstrap"))+len(read("reduced_failed"))
    assert set(FULL + ["loading_"+y for y in IND]).issubset(raw.index)
    assert raw.index.is_unique and raw.fixed.sum()==1
    assert (boot.loading_internet==1).all()
    np.testing.assert_allclose(raw[["lo","median","hi"]],boot[raw.index].quantile([.025,.5,.975]).T,
                               atol=1e-7,rtol=1e-7)
    for x in X:
        np.testing.assert_allclose(boot["contrast_"+x],boot[x+"_mean"]-boot[x+"_within"],atol=1e-7)
    m, co, _ = fit(base)
    np.testing.assert_allclose([co[x] for x in FULL],raw.loc[FULL,"estimate"],atol=1e-5)
    eta, idx = scores(m,base)
    panel = read("country_year")
    assert panel.id.equals(base.id) and panel.year.equals(base.year)
    np.testing.assert_allclose(eta,panel.eta,atol=1e-5)
    np.testing.assert_allclose(idx,panel["index"],atol=1e-5)
    np.testing.assert_allclose(idx*base.hh/100,panel.equivalent,atol=1e-5,equal_nan=True)
    assert (idx>=0).all() and (idx<=base.internet).all()
    # First resampled country blocks and coefficients should be reproducible.
    number, train, n = next(resample(base,1,pars["seed"]))
    assert n==train.country.nunique()
    for country, rows in train.groupby("country"):
        years = base.loc[base.country==country,"year"].tolist()
        assert rows.year.tolist() == years*(len(rows)//len(years))
    if number in boot.draw.values:
        _, draw, _ = fit(train)
        np.testing.assert_allclose(draw["rnd_mean"],boot.loc[boot.draw==number,"rnd_mean"].item(),atol=1e-5)
    estimates = read("group_estimates")
    for row in estimates.itertuples():
        y = panel[(panel.year==row.year)&(panel[row.classification]==row.group)]
        kind = "legacy_equivalent" if row.classification.startswith("legacy") else "equivalent"
        assert row.n == y[kind].count()
        np.testing.assert_allclose(row.mean_pct_gdp,y[kind].mean(),atol=1e-8)
    if inputs.archive:
        article = inputs.series("NE.CON.PRVT.ZS", article=True)
        earlier = panel.merge(article, on=["id", "year"], how="left", validate="1:1")
        np.testing.assert_allclose(earlier["NE.CON.PRVT.ZS"], earlier.legacy_hh, equal_nan=True)
        h = panel[(panel.year==2022)&(panel.income=="HIC")]
        assert (h.income==h.legacy_income).all() and len(h)==25
        np.testing.assert_allclose(h.equivalent.mean()-h.legacy_equivalent.mean(),
                                   (h["index"]*(h.hh-h.legacy_hh)/100).mean(),atol=1e-8)
    assert (figures/"survey.png").is_file() and (figures/"coefficients.png").is_file()
    ext = read("external_country").dropna()
    assert len(ext)>2 and ext.id.is_unique
    if inputs.archive:
        assert len(ext)==26
    for row in read("external_correlations").itertuples():
        np.testing.assert_allclose(row.rho,spearmanr(ext[row.indicator],ext[row.feature]).statistic,atol=1e-9)
    pooled = read("reduced_bootstrap")
    assert pars["reduced_successful"] == len(pooled)
    np.testing.assert_allclose(reduced[["lo", "median", "hi"]],
                               pooled[reduced.index].quantile([.025, .5, .975]).T,
                               atol=1e-7, rtol=1e-7)
    print("Verified snapshot hashes, sample, country draws, coefficients, scores, groups and survey comparisons.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"reproduction"/"results")
    parser.add_argument("--figures",type=Path,default=ROOT/"reproduction"/"figures")
    sources.args(parser)
    opts=parser.parse_args()
    verify(opts.out, opts.figures, sources.prepare(opts.inputs, opts.offline))
