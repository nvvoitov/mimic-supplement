"""Run full replication and diagnostics in a clean directory."""
import argparse
from pathlib import Path
from replicate import ROOT, DEFAULT_SEED, run
import sources
from diagnostics import diagnostics
from verify import verify


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target",type=Path,default=ROOT/"reproduction")
    parser.add_argument("--draws",type=int,default=2000)
    parser.add_argument("--seed",type=int,default=DEFAULT_SEED)
    sources.args(parser)
    opts=parser.parse_args()
    if opts.draws<1:
        parser.error("--draws must be positive")
    if opts.target.exists() and (not opts.target.is_dir() or any(opts.target.iterdir())):
        parser.error("--target must point to a new or empty directory")
    results,figures=opts.target/"results",opts.target/"figures"
    inputs = sources.prepare(opts.inputs, opts.offline)
    run(results, opts.draws, opts.seed, inputs)
    diagnostics(results, figures, inputs)
    verify(results, figures, inputs)


if __name__=="__main__":
    main()
