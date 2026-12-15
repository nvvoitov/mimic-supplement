"""Fit a small within/between MIMIC model entirely in memory."""

from replicate import FULL, IND, X, fit, resample, scores
import numpy as np
import pandas as pd


def synthetic_panel(seed=42):
    """Generate 80 synthetic economies with six observations each."""
    rng = np.random.default_rng(seed)
    unit = np.repeat(np.arange(80), 6)
    x = rng.normal(size=(80, len(X)))[unit] + rng.normal(size=(len(unit), len(X)))
    data = pd.DataFrame(x, columns=X)
    data["country"] = unit
    data["year"] = 2000 + np.arange(len(unit)) % 6
    means = data.groupby("country")[X].transform("mean")
    deviations = data[X] - means
    data = pd.concat(
        [data, deviations.add_suffix("_within"), means.add_suffix("_mean")],
        axis=1,
    )
    # A common factor drives seven indicators. The first is on a 0–100 scale.
    factor = 2 * means.rnd - deviations.rnd + rng.normal(size=len(unit))
    for j, name in enumerate(IND):
        data[name] = 50 + (1 + j / 10) * factor + rng.normal(size=len(unit))
    return data


def main():
    data = synthetic_panel()
    model, estimates, _ = fit(data)
    _, index = scores(model, data)
    np.testing.assert_allclose(
        data.groupby("country")[FULL[: len(X)]].sum(), 0, atol=1e-12
    )
    assert np.all((index >= 0) & (index <= data.internet))
    print(
        f"Synthetic sample: {data.country.nunique()} economies, {len(data)} observations"
    )
    for term in ("rnd_within", "rnd_mean", "contrast_rnd"):
        print(f"{term:16s} {estimates[term]: .3f}")
    _, sample, distinct = next(resample(data, draws=1, seed=42))
    assert len(sample) == len(data) and sample.country.nunique() == distinct
    print(f"One bootstrap draw: {distinct} distinct economies in 80 sampled blocks")


if __name__ == "__main__":
    main()
