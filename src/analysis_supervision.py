"""
Banking-supervision heterogeneity (BRSS indices) in the credit-to-green-practice link.

For each of five Bank Regulation and Supervision Survey (BRSS) indices, standardised
(z-scored) within the estimation sample, two logit specifications, clustered by country:

  Global sample, outcome co2_monitor (analysis_global.parquet, sample "global"):
    B1  no country FE:  credit * sbfn_member * z + controls
    B2  country FE:     credit + credit:sbfn_member + credit:z + credit:sbfn_member:z
                        + controls + C(country)
  Primary sample, outcome green_adoption_binary (analysis_main.parquet, sample "primary"):
    same two specifications; controls as in analysis_baseline.py.

Economies without a BRSS value for an index are reported and dropped for that
index. Standardisation uses the mean and SD of the estimation sample for that index.

Usage (from the repository root):
    python src/analysis_supervision.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Shared helpers live in the SBFN stage script (same src/ folder).
from analysis_sbfn_stage import CLUSTER, fit_logit, guard_synthetic, norm_key, report, tidy_rows, write_focal

BRSS_FILE = 'brss_supervision_by_survey.csv'   # <data-dir>/
INDICES = [
    'osp_official_supervisory_power',
    'independence_supervisory_authority',
    'pcp_prompt_corrective_power',
    'osp_auditor_prosecute_only',
    'osp_min_authority',
]

SAMPLES = {
    'global': dict(file=('processed', 'analysis_global.parquet'), outcome='co2_monitor',
                   controls='log_sales + foreign_owned_dummy + exporter_dummy + C(sector_broad)',
                   control_vars=['log_sales', 'foreign_owned_dummy', 'exporter_dummy', 'sector_broad']),
    'primary': dict(file=('processed', 'analysis_main.parquet'), outcome='green_adoption_binary',
                    controls='log_sales + foreign_owned_dummy + exporter_dummy + C(size_cat) + C(sector_broad)',
                    control_vars=['log_sales', 'foreign_owned_dummy', 'exporter_dummy', 'size_cat',
                                  'sector_broad']),
}


def load_brss(data_dir, sample):
    path = Path(data_dir) / BRSS_FILE
    if not path.exists():
        raise SystemExit(f'Missing {path}')
    b = pd.read_csv(path, dtype={'country_survey_label': str})
    b = b[b['sample'].eq(sample)].copy()
    b['key'] = b['country_survey_label'].map(norm_key)
    dup = b['key'].duplicated(keep=False)
    if dup.any():
        raise SystemExit(f'BRSS sample {sample}: duplicate normalised labels {sorted(set(b.loc[dup, "key"]))}')
    for c in INDICES:
        b[c] = pd.to_numeric(b[c], errors='coerce')
    return b.set_index('key')


def attach_brss(df, brss, sample):
    df = df.copy()
    df['_key'] = df[CLUSTER].map(norm_key)
    for c in INDICES:
        if c in brss.columns:
            df[c] = df['_key'].map(brss[c])
    unmatched = df.loc[~df['_key'].isin(brss.index), CLUSTER].value_counts()
    print(f'[{sample}] BRSS join: {len(unmatched)} economies with no row in {BRSS_FILE} '
          f'({int(unmatched.sum()):,} firms)' + (':' if len(unmatched) else '.'))
    for lab, n in unmatched.items():
        print(f'    NO BRSS ROW: {lab!r} ({n} firms)')
    df = df.drop(columns='_key')
    return df


def run_sample(name, df, brss, data_dir, out_rows):
    spec = SAMPLES[name]
    y = spec['outcome']
    df = attach_brss(df, brss, name)

    base = ['fin_has_credit_line', 'sbfn_member', y, CLUSTER] + spec['control_vars']
    for idx in INDICES:
        tag = f'{name}:{idx}'
        if idx not in df.columns:
            print(f'[SKIP] {tag}: index column not in BRSS file')
            continue
        est = df.dropna(subset=base + [idx]).copy()
        if est.empty:
            print(f'[SKIP] {tag}: no complete cases')
            continue
        # country-weighted: one value per economy, so large samples do not dominate the scale
        econ = est.groupby(CLUSTER, observed=True)[idx].first()
        mu, sd = econ.mean(), econ.std()
        if not np.isfinite(sd) or sd == 0:
            print(f'[SKIP] {tag}: index has no variation in the estimation sample')
            continue
        est['z_idx'] = (est[idx] - mu) / sd
        print(f'\n[{tag}] estimation sample: {len(est):,} firms, {est[CLUSTER].nunique()} economies; '
              f'z = ({idx} - {mu:.3f}) / {sd:.3f} (economy-level mean and SD)')

        ctrl = spec['controls']
        f_b1 = f'{y} ~ fin_has_credit_line * sbfn_member * z_idx + {ctrl}'
        res, d = fit_logit(f'B1 {tag}', f_b1, est, base + ['z_idx'])
        if res is not None:
            out_rows += tidy_rows(f'B1_{name}_{idx}', res, d,
                                  lambda t: 'fin_has_credit_line' in t or t in ('sbfn_member', 'z_idx'))

        f_b2 = (f'{y} ~ fin_has_credit_line + fin_has_credit_line:sbfn_member + fin_has_credit_line:z_idx '
                f'+ fin_has_credit_line:sbfn_member:z_idx + {ctrl} + C({CLUSTER})')
        res, d = fit_logit(f'B2 {tag}', f_b2, est, base + ['z_idx'])
        if res is not None:
            out_rows += tidy_rows(f'B2_{name}_{idx}', res, d, lambda t: 'fin_has_credit_line' in t)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()

    guard_synthetic(args.data_dir, args.out_dir)
    rows = []
    for name, spec in SAMPLES.items():
        path = Path(args.data_dir).joinpath(*spec['file'])
        if not path.exists():
            print(f'[SKIP] {name} sample: {path} not found')
            continue
        df = pd.read_parquet(path)
        df['sbfn_member'] = pd.to_numeric(df['sbfn_member'], errors='coerce')
        brss = load_brss(args.data_dir, name)
        print(f'\n===== {name} sample ({spec["outcome"]}) =====')
        run_sample(name, df, brss, args.data_dir, rows)

    report(rows, 'Focal coefficients (BRSS interactions)')
    write_focal(rows, args.out_dir, 'supervision_focal.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
