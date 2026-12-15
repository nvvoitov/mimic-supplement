"""Recreate cross-checks and figures from the replication output."""
import argparse
import json
from pathlib import Path
from replicate import ROOT, X
import sources

import numpy as np
import pandas as pd
from scipy.stats import rankdata

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def eurostat(directory, dataset, indicator):
    obj = json.loads((directory / f"{dataset}_2022.json").read_text())
    dim = obj["dimension"]
    sel = {"time":"2022","freq":"A","ind_type":"IND_TOTAL","unit":"PC_IND","indic_is":indicator}
    values = {}
    for country in dim["geo"]["category"]["index"]:
        sel["geo"] = country
        indices = [dim[key]["category"]["index"][sel[key]] for key in obj["id"]]
        cell = str(np.ravel_multi_index(indices, obj["size"]))
        if cell in obj["value"]:
            values["GR" if country=="EL" else country] = obj["value"][cell]
    return values


def rho(a, b):
    """Row-wise Spearman correlation, including midranks in tied bootstrap samples."""
    ranks_a, ranks_b = (rankdata(x,axis=-1) for x in [a,b])
    center = (a.shape[-1]+1)/2
    x, y = ranks_a-center, ranks_b-center
    return (x*y).sum(-1)/np.sqrt((x*x).sum(-1)*(y*y).sum(-1))


def external(data, out, seed, inputs):
    iso = {r["id"]:r["iso2Code"] for r in
           json.loads(inputs.countries.read_text())[1]}
    z = data.query("year==2022")[["id","country","eta","index","internet"]].copy()
    z["iso2"] = z.id.map(iso)
    z["I_BLT12"] = z.iso2.map(eurostat(inputs.root, "isoc_ec_ib20","I_BLT12"))
    z["I_BANY_PP"] = z.iso2.map(eurostat(inputs.root, "isoc_ec_ce_i","I_BANY_PP"))
    z.to_csv(out/"external_country.csv",index=False,float_format="%.12g")
    z = z.dropna().copy()
    rng = np.random.default_rng(seed)
    subs = rng.integers(0,len(z),size=(5000,len(z)))
    rows = []
    for metric in ("I_BLT12","I_BANY_PP"):
        y = z[metric].to_numpy()
        ref = z.internet.to_numpy()
        baseline = rho(ref[subs],y[subs])
        for feature in ("eta","index","internet"):
            x = z[feature].to_numpy()
            boot = rho(x[subs],y[subs])
            lo,hi = np.quantile(boot,[.025,.975])
            dlo,dhi = np.quantile(boot-baseline,[.025,.975])
            rows.append([metric,feature,len(z),rho(x,y),lo,hi,rho(x,y)-rho(ref,y),dlo,dhi])
    corr = pd.DataFrame(rows,columns=["indicator","feature","n","rho","lo","hi",
                                      "difference_vs_internet","diff_lo","diff_hi"])
    corr.to_csv(out/"external_correlations.csv",index=False,float_format="%.12g")
    print(corr.round(3).to_string(index=False))
    return z


def figures(z, coef, path):
    path.mkdir(exist_ok=True,parents=True)
    plt.rcParams.update({"font.size":10.5,"font.family":"DejaVu Sans","axes.spines.top":False,
                         "axes.spines.right":False,"axes.spines.left":False,"axes.edgecolor":"#849199"})
    fig, ax = plt.subplots(1,2,figsize=(8.1,3.75),layout="constrained")
    for a,col,title,upper in zip(ax,["I_BLT12","I_BANY_PP"],
             ["Online purchases\nin the past 12 months","Purchases from individuals\nin the past 3 months"],[100,45]):
        a.grid(axis="y",color="#dce2e9",linewidth=.65)
        a.set_axisbelow(True)
        a.scatter(z["index"],z[col],s=30,color="#124b64",alpha=.9)
        a.set(xlabel="Index (points)",ylabel="Respondents (%)",xlim=(min(35, z["index"].min()-2),102),ylim=(0,max(upper,z[col].max()+2)))
        a.set_title(title,pad=10,fontsize=11.5,weight="bold")
        a.text(.04,.94,"ρ = {:.2f}".format(rho(z["index"].values,z[col].values)),
               transform=a.transAxes,va="top",color="#153441")
    fig.savefig(path/"survey.png",dpi=320,bbox_inches="tight",facecolor="white")
    plt.close(fig)
    # Show standardized coefficients with intervals at the sample scaling.
    labels = ["R&D","Tertiary education","Regulatory quality","ATMs (log)",
              "Credit (log)","Broadband","Electricity","Urbanization","Trade (log)"]
    fig, axes = plt.subplots(1,2,figsize=(8.2,4.5),layout="constrained",sharey=True,sharex=True)
    for a,suffix,title in zip(axes,["_within","_mean"],["Within economies","Between economies"]):
        d = coef.loc[[x+suffix for x in X]]
        # Divide each point and both interval ends by the same original-sample
        # scale ratio to keep units fixed across refits.
        factor = d.standardized / d.estimate
        y = np.arange(len(labels))
        a.axvline(0,color="#303840",lw=1,ls="--",zorder=1)
        a.grid(axis="x",color="#dce2e9",linewidth=.65)
        a.grid(axis="y",color="#e0e5e7",linewidth=.65)
        a.set_axisbelow(True)
        a.hlines(y,d.lo*factor,d.hi*factor,color="#124b64",linewidth=1.7,zorder=2)
        a.scatter(d.standardized,y,color="#124b64",s=29,zorder=3)
        a.set(ylim=(len(y)-.45,-.55),yticks=y,yticklabels=labels)
        a.tick_params(axis="y",length=0,pad=5)
        a.set_title(title,pad=10,fontsize=11.5,weight="bold")
    fig.supxlabel("Standardized coefficient",fontsize=10.5)
    fig.savefig(path/"coefficients.png",dpi=320,bbox_inches="tight",facecolor="white")
    plt.close(fig)


def diagnostics(out, path, inputs):
    pars = json.loads((out/"run.json").read_text())
    if pars["inputs"] != inputs.hashes():
        raise ValueError("Diagnostics require the same input versions as estimation.")
    data = pd.read_csv(out/"country_year.csv")
    coef = pd.read_csv(out/"coefficients.csv",index_col="term")
    boot = pd.read_csv(out/"bootstrap.csv")
    loco = pd.read_csv(out/"leave_country_out.csv")
    z = external(data,out,pars["seed"], inputs)
    cmp = pd.DataFrame({"term":coef.index}).set_index("term")
    cmp["loco_min"] = loco[cmp.index].min()
    cmp["loco_max"] = loco[cmp.index].max()
    cmp["first_500_lo"] = boot.iloc[:500][cmp.index].quantile(.025)
    cmp["first_500_hi"] = boot.iloc[:500][cmp.index].quantile(.975)
    cmp["boundary_runs"] = int((boot.resvar_platform < 1e-8).sum())
    cmp.to_csv(out/"additional_checks.csv",float_format="%.12g")
    overlap = set(data.loc[data.year==2010,"id"]) & set(data.loc[data.year==2022,"id"])
    same = data.loc[data.year.isin([2010,2022]) & data.id.isin(overlap)]
    same.groupby(["income","year"]).equivalent.agg(["count","mean","median"]).to_csv(
        out/"matched_endpoints.csv",float_format="%.12g")
    figures(z,coef,path)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"reproduction"/"results")
    parser.add_argument("--figures",type=Path,default=ROOT/"reproduction"/"figures")
    sources.args(parser)
    opts = parser.parse_args()
    diagnostics(opts.out, opts.figures, sources.prepare(opts.inputs, opts.offline))
