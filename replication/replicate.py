"""Standalone chapter 2 replication. All inputs are read-only local snapshots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import warnings

for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"

import numpy as np
import pandas as pd
from semopy import Model, calc_stats

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "inputs"
CODES = dict(zip(
    ("IT.NET.USER.ZS IT.CEL.SETS.P2 SL.SRV.EMPL.ZS IT.NET.SECR.P6 TM.VAL.ICTG.ZS.UN "
     "BX.GSR.CCIS.ZS IC.BUS.NDNS.ZS GB.XPD.RSDV.GD.ZS SE.TER.CUAT.BA.ZS RQ.PER.RNK "
     "FB.ATM.TOTL.P5 FS.AST.PRVT.GD.ZS IT.NET.BBND.P2 EG.ELC.ACCS.ZS SP.URB.TOTL.IN.ZS "
     "NE.TRD.GNFS.ZS").split(),
    ("internet mobile serv_empl servers ict_import ict_export new_biz "
     "rnd bachelor reg_qual atm_density credit broadband electricity urban trade").split(),
    strict=True))
IND = list(CODES.values())[:7]
X = list(CODES.values())[7:]
FULL = [x + suffix for suffix in ["_within", "_mean"] for x in X]
LOG = ["trade", "mobile", "credit", "atm_density", "servers"]
DEFAULT_SEED = 20260927


def check_inputs():
    for line in (ROOT / "inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Snapshot checksum mismatch: {name}")


def sample():
    raw = pd.read_csv(DATA / "world_bank_data_0223.csv").rename(columns=CODES)
    if raw.duplicated(["country", "year"]).any():
        raise ValueError("Duplicate country-year")
    a = raw.loc[raw.year.between(2000, 2022), ["country", "year"] + IND + X].copy()
    a[LOG] = np.log1p(a[LOG])
    if (a[IND + X].isna().mean() > .8).any():
        raise ValueError("The source notebook's 80% filter would change the specification")
    a = a.sort_values(["country", "year"])
    share = a[IND + X].notna().groupby(a.country).mean().mean(axis=1)
    base = a.loc[a.country.isin(share[share >= .30].index)].dropna().reset_index(drop=True)
    between = base.groupby("country")[X].transform("mean")
    base = pd.concat([base, (base[X] - between).add_suffix("_within"),
                      between.add_suffix("_mean")], axis=1)
    meta = pd.read_csv(DATA / "wb_countries_2026-06.csv")
    base = base.merge(meta[["id", "name", "incomeLevel", "region"]].rename(
        columns={"name": "country", "incomeLevel": "legacy_income", "region": "legacy_region"}),
        how="left", on="country", validate="m:1")
    hh = pd.read_csv(DATA / "wb_hh_consumption_2026-06.csv")
    base = base.merge(hh[["economy", "year", "hh_cons_pct"]].rename(
        columns={"economy": "id", "hh_cons_pct": "legacy_hh"}),
        how="left", on=["id", "year"], validate="1:1")
    wh, h = json.loads((DATA / "NE.CON.PRVT.ZS_2010-22.json").read_text())
    wg, g = json.loads((DATA / "countries_2026-12-12.json").read_text())
    if wh["pages"] != 1 or wg["pages"] != 1 or len(h) != wh["total"] or len(g) != wg["total"]:
        raise ValueError("Incomplete WDI response")
    if any(row["indicator"]["id"] != "NE.CON.PRVT.ZS" for row in h):
        raise ValueError("Unexpected WDI series")
    live = pd.DataFrame([(r["countryiso3code"], int(r["date"]), r["value"]) for r in h
                         if r["countryiso3code"] in set(base.id)], columns=["id","year","hh"])
    groups = pd.DataFrame([(r["id"],r["incomeLevel"]["id"],r["region"]["id"])
                           for r in g], columns=["id","income","region"])
    base = base.merge(live, how="left", on=["id","year"], validate="1:1").merge(
        groups, how="left", on="id", validate="m:1")
    if base[["id","income","region"]].isna().any().any():
        raise ValueError("Incomplete country metadata")
    audit = pd.DataFrame({"completeness": share, "eligible": share >= .30,
                          "n_complete": base.groupby("country").size().reindex(share.index,fill_value=0)})
    return base, audit.reset_index()


def fit(frame, causes=FULL, describe=False):
    spec = "platform =~ 1*internet + " + " + ".join(IND[1:]) + "\nplatform ~ " + " + ".join(causes)
    model = Model(spec)
    res = model.fit(frame[IND + causes], obj="DWLS", solver="SLSQP")
    if not res.success or not np.isfinite(res.fun):
        raise ValueError(f"DWLS failed: {res.message}")
    tab = model.inspect(information=None, std_est=describe)
    coef, std = {}, {}
    for _, r in tab.iterrows():
        if r.op == "~":
            name = r.rval if r.lval == "platform" else "loading_" + r.lval
        elif r.op == "~~" and r.rval == r.lval:
            name = "resvar_" + r.lval
        else:
            continue
        coef[name] = float(r.Estimate)
        if describe:
            std[name] = float(r["Est. Std"])
    if len(coef) != len(causes) + 2*len(IND) + 1 or not np.isfinite(list(coef.values())).all():
        raise ValueError("Missing or non-finite estimate")
    if min(v for k,v in coef.items() if k.startswith("resvar_")) < -1e-8:
        raise ValueError("Negative residual variance")
    if causes == FULL:
        for x in X:
            coef["contrast_" + x] = coef[x + "_mean"] - coef[x + "_within"]
    return model, coef, std


def scores(model, frame):
    # Score the same reference panel after each refit to hold group membership fixed.
    eta = model.predict_factors(frame[IND+FULL])["platform"].to_numpy()
    if not np.isfinite(eta).all() or np.ptp(eta) <= 0:
        raise ValueError("Degenerate factor score")
    return eta, (eta - eta.min()) / np.ptp(eta) * frame.internet.to_numpy()


def resample(base, draws, seed):
    # Each unit is copied with every available year. Means and deviations within each
    # copy are identical to those computed before resampling, including repeated draws.
    units = list(base.groupby("country", sort=True).indices.values())
    rng = np.random.default_rng(seed)
    for b in range(1, draws+1):
        pick = rng.integers(0, len(units), size=len(units))
        idx = np.concatenate([units[j] for j in pick])
        yield b, base.iloc[idx].reset_index(drop=True), len(np.unique(pick))


def monetary(base, eta, index):
    frame = base[["id", "country", "year", "income", "region", "legacy_income", "legacy_region",
                  "hh", "legacy_hh","internet"]].copy()
    frame["eta"] = eta
    frame["index"] = index
    frame["equivalent"] = index * base.hh / 100
    frame["legacy_equivalent"] = index * base.legacy_hh / 100
    frame["half_intensity"] = frame.equivalent * .5
    qlo, qhi = np.quantile(eta,[.05,.95])
    frame["winsor_equivalent"] = np.clip((eta-qlo)/(qhi-qlo),0,1)*base.internet*base.hh/100
    frame["rank_equivalent"] = (pd.Series(eta).rank() - 1)/(len(eta)-1)*base.internet*base.hh/100
    return frame


def groups(frame, bootindex):
    rows = []
    for group, money, col in [
        ("legacy_income", "legacy_hh", "legacy_equivalent"),
        ("legacy_region", "legacy_hh", "legacy_equivalent"),
        ("income", "hh", "equivalent"), ("region", "hh", "equivalent")]:
        for (y,g), sub in frame.groupby(["year",group],sort=True):
            part = sub.dropna(subset=[money])
            if part.empty:
                continue
            vals = np.mean(bootindex[:,part.index] * part[money].to_numpy()/100, axis=1)
            lo, high = np.quantile(vals,[.025,.975])
            rows.append([group,y,g,len(part),part[col].mean(),lo,high,
                         part["index"].median(),part[col].median()])
    return pd.DataFrame(rows,columns=["classification","year","group","n","mean_pct_gdp",
                        "lo_conditional","hi_conditional","median_index","median_pct_gdp"])


def sensitivity(frame):
    rows = []
    for inc in ["legacy_income","income"]:
        for measure in ["legacy_equivalent","equivalent","half_intensity","winsor_equivalent",
                        "rank_equivalent"]:
            for (yr,gr), sub in frame.groupby(["year",inc]):
                vals = sub[measure].dropna()
                if not vals.empty:
                    rows.append([yr,inc,gr,measure,len(vals),vals.mean(),vals.median()])
    return pd.DataFrame(rows,columns=["year","classification","group","measure","n","mean","median"])


def run(out, draws, seed):
    check_inputs()
    out.mkdir(exist_ok=True,parents=True)
    def save(obj,name):
        obj.to_csv(out/(name+".csv"),index=False,float_format="%.12g")
    base, audit = sample()
    save(audit,"sample_audit")
    m, point, std = fit(base,describe=True)
    eta, idx = scores(m,base)
    print("Full model",len(base),base.country.nunique(),point["rnd_mean"],flush=True)
    stats = calc_stats(m).loc["Value",["DoF","chi2","CFI","TLI","RMSEA"]].to_dict()
    gamma = np.array([point[x] for x in FULL])
    explained = float(gamma @ np.cov(base[FULL].values.T,ddof=1) @ gamma)
    stats.update({"r2":explained/(explained+point["resvar_platform"]),
                  "obs":len(base),"countries":base.country.nunique()})
    save(pd.DataFrame([stats]),"fit")
    frame = monetary(base,eta,idx)
    save(frame,"country_year")
    save(sensitivity(frame),"sensitivity")
    print(frame.query("year==2022").groupby("income")[["equivalent","legacy_equivalent"]].agg(["count","mean"]),flush=True)
    _, short, _ = fit(base,X)
    coefs, scores_boot, fail = [], [], []
    for b, train, n in resample(base,draws,seed):
        try:
            with warnings.catch_warnings(record=True) as notes:
                mb, est, _ = fit(train)
                _, bs = scores(mb,base)
            scores_boot.append(bs)
            coefs.append(dict(draw=b,unique_countries=n,obs=len(train),
                              warnings=len(notes),**est))
        except (ValueError, RuntimeError, np.linalg.LinAlgError, FloatingPointError) as ex:
            fail.append([b,str(ex)])
        if b % 100 == 0:
            print(f"Full DWLS {b}/{draws}, failed {len(fail)}",flush=True)
    save(pd.DataFrame(fail,columns=["draw","reason"]),"failed")
    if len(coefs) < .95*draws:
        raise RuntimeError("Less than 95% successful refits")
    boot = pd.DataFrame(coefs)
    save(boot,"bootstrap")
    table = pd.DataFrame({"estimate":point,"standardized":std})
    table = table.reindex(list(point))
    q = boot[list(point)].quantile([.025,.5,.975]).T
    q.columns = ["lo","median","hi"]
    table = table.join(q)
    table["fixed"] = table.index == "loading_internet"
    table["successful"] = len(coefs)
    save(table.rename_axis("term").reset_index(),"coefficients")
    save(groups(frame,np.stack(scores_boot)),"group_estimates")
    print(table.loc["rnd_mean"],flush=True)
    loco = []
    for unit in sorted(base.country.unique()):
        _, est, _ = fit(base.loc[base.country!=unit].reset_index(drop=True))
        loco.append({"omitted":unit, **est})
    save(pd.DataFrame(loco),"leave_country_out")
    # Same country draws as the legacy reduced-specification script (RandomState).
    units = list(base.groupby("country",sort=True).indices.values())
    rb = np.random.RandomState(seed)
    red, red_fail = [], []
    for b in range(1,min(draws,500)+1):
        pick = rb.choice(len(units),size=len(units),replace=True)
        train = base.iloc[np.concatenate([units[i] for i in pick])].reset_index(drop=True)
        try:
            _, pars, _ = fit(train,X)
            red.append(dict(draw=b,**pars))
        except (ValueError, RuntimeError, np.linalg.LinAlgError, FloatingPointError) as ex:
            red_fail.append([b,str(ex)])
    save(pd.DataFrame(red_fail,columns=["draw","reason"]),"reduced_failed")
    if len(red) < .95*min(draws,500):
        raise RuntimeError("Too few reduced-specification refits")
    save(pd.DataFrame(red),"reduced_bootstrap")
    q = pd.DataFrame(red)[list(short)].quantile([.025,.5,.975]).T
    q.columns = ["lo","median","hi"]
    q["estimate"] = pd.Series(short)
    q["successful"] = len(red)
    save(q.rename_axis("term").reset_index(),"reduced_coefficients")
    stats.update(dict(seed=seed,attempted=draws,successful=len(coefs),
                      reduced_attempted=min(draws,500),reduced_successful=len(red),
                      loco_successful=len(loco)))
    (out/"run.json").write_text(json.dumps(stats,indent=2,sort_keys=True)+"\n")
    print("Completed",stats,flush=True)


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=ROOT/"results")
    ap.add_argument("--draws",type=int,default=2000)
    ap.add_argument("--seed",type=int,default=DEFAULT_SEED)
    opts = ap.parse_args()
    if opts.draws<1:
        ap.error("--draws must be positive")
    run(opts.out,opts.draws,opts.seed)
