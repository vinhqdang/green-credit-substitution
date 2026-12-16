"""
Intensive-margin outcomes of SBFN adoption for pollution-intensive manufacturers (pre-specified).

Question: did SBFN adoption change the terms or depth of bank finance for dirty manufacturers,
when the extensive margin (k8, credit line) shows nothing? Outcomes are those in the section
"Pre-specified intensive-margin outcomes" of PROGRESS.md. Nothing is added or dropped there.

Rows:
  O0        fin_has_credit_line (k8), the D2 baseline; must reproduce coef 0.0219, N 123,153
  O1-O8     the pre-specified outcomes (columns out_* built by build_credit_allocation_dataset.py)
  O0_noIND  O0 with India (IND) dropped

Every row is D2: dirty_mw:sbfn_active | country_survey_label + isic_2digit + iso3 x dirty_mw,
controls log_sales, foreign_owned_dummy, exporter_dummy, CRV1 by iso3, adoption-year surveys
(event_time == 0) dropped, wild cluster bootstrap by iso3 with WILD_REPS / WILD_SEED. run_did
from analysis_credit_allocation.py is called unchanged for each row.

Columns: id, outcome, coef, se, p (CRV1), wild_p, wild_ci_low, wild_ci_high, n_obs, n_economies,
n_switchers, dirty_pre_mean (mean outcome of dirty_mw == 1 firms in ever-adopter economies in
surveys with sbfn_active == 0, estimation sample), expected_sign (-1 for O0 and O1-O4, +1 for
O5-O8), bh_q (Benjamini-Hochberg q over the wild p-values of O1-O8 only).

Output: <out-dir>/credit_allocation_intensive.csv (default data/processed)

Usage (from the repository root):
    python3 src/analysis_credit_allocation_intensive.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from analysis_credit_allocation import FE_SWITCH, d_sample, load_all_waves, run_did
from analysis_sbfn_stage import guard_synthetic

TREAT_TERM = 'dirty_mw:sbfn_active'
# (row id, outcome column, expected sign if green banking policy bites)
ROWS = [
    ('O0', 'fin_has_credit_line', -1),
    ('O1', 'out_bank_wc', -1),
    ('O2', 'out_bank_fa', -1),
    ('O3', 'out_overdraft', -1),
    ('O4', 'out_applied', -1),
    ('O5', 'out_discouraged', +1),
    ('O6', 'out_rejected', +1),
    ('O7', 'out_collateral', +1),
    ('O8', 'out_fin_obstacle', +1),
]
NOIND_ROW = ('O0_noIND', 'fin_has_credit_line', -1)
BH_IDS = ['O1', 'O2', 'O3', 'O4', 'O5', 'O6', 'O7', 'O8']
OUT_COLS = ['id', 'outcome', 'coef', 'se', 'p', 'wild_p', 'wild_ci_low', 'wild_ci_high', 'n_obs',
            'n_economies', 'n_switchers', 'dirty_pre_mean', 'expected_sign', 'bh_q']


def bh_qvalues(p):
    """Benjamini-Hochberg q-values (monotone step-up). NaN p-values are excluded from the family size."""
    p = np.asarray(p, dtype=float)
    q = np.full(p.shape, np.nan)
    idx = np.where(~np.isnan(p))[0]
    m = idx.size
    if m == 0:
        return q
    order = idx[np.argsort(p[idx], kind='mergesort')]
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    return q


def dirty_pre_mean(df, name, outcome):
    """Mean outcome of dirty_mw == 1 firms in ever-adopter economies in pre-adoption surveys (sbfn_active == 0)."""
    d = d_sample(df, name, outcome, 'dirty_mw', drop_adopt=True)
    m = d['dirty_mw'].eq(1) & d['sbfn_active'].eq(0) & d['join_year'].notna()
    return float(d.loc[m, outcome].mean()) if m.any() else np.nan


def estimate_row(row_id, outcome, sign, df):
    """One D2 row via run_did. A failed or skipped estimate gives a row of NaNs, not an abort."""
    rec = {'id': row_id, 'outcome': outcome, 'coef': np.nan, 'se': np.nan, 'p': np.nan,
           'wild_p': np.nan, 'wild_ci_low': np.nan, 'wild_ci_high': np.nan, 'n_obs': np.nan,
           'n_economies': np.nan, 'n_switchers': np.nan, 'dirty_pre_mean': np.nan,
           'expected_sign': sign, 'bh_q': np.nan}
    print(f'\n===== {row_id}: {outcome} =====')
    try:
        rec['dirty_pre_mean'] = dirty_pre_mean(df, row_id, outcome)
        rows = run_did(row_id, outcome, 'dirty_mw', FE_SWITCH, df, wild=True)
    except Exception as e:
        print(f'[FAILED] {row_id}: {type(e).__name__}: {e}')
        return rec
    hit = [r for r in rows if r['term'] == TREAT_TERM]
    if not hit:
        print(f'[NO ESTIMATE] {row_id}: {TREAT_TERM} not returned; row left as NaN')
        return rec
    r = hit[0]
    for k_out, k_in in [('coef', 'coef'), ('se', 'se'), ('p', 'p'), ('wild_p', 'wild_p'),
                        ('wild_ci_low', 'wild_ci_low'), ('wild_ci_high', 'wild_ci_high'),
                        ('n_obs', 'n_obs'), ('n_economies', 'n_countries'),
                        ('n_switchers', 'n_switchers')]:
        rec[k_out] = r.get(k_in, np.nan)
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()
    guard_synthetic(args.data_dir, args.out_dir)

    df = load_all_waves(args.data_dir)
    if df is None:
        raise SystemExit('All-waves dataset missing; build it with src/build_credit_allocation_dataset.py')
    missing = [c for _, c, _ in ROWS if c not in df.columns]
    if missing:
        raise SystemExit(f'Outcome columns missing from the all-waves dataset: {missing}; rebuild it.')

    recs = [estimate_row(rid, out, sign, df) for rid, out, sign in ROWS]
    rid, out, sign = NOIND_ROW
    print(f'\n--- {rid}: India (IND) dropped ---')
    n_ind = int((df['iso3'] == 'IND').sum())
    print(f'Dropping IND rows: {n_ind:,}')
    recs.append(estimate_row(rid, out, sign, df[df['iso3'] != 'IND'].copy()))

    table = pd.DataFrame(recs)
    bh = bh_qvalues(table.loc[table['id'].isin(BH_IDS), 'wild_p'].to_numpy())
    table.loc[table['id'].isin(BH_IDS), 'bh_q'] = bh
    table = table.reindex(columns=OUT_COLS)
    for c in ['n_obs', 'n_economies', 'n_switchers']:
        table[c] = table[c].astype('Int64')

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / 'credit_allocation_intensive.csv'
    table.to_csv(path, index=False)

    print('\nIntensive-margin table (D2 per row; BH over O1-O8 wild p)')
    print(table.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
    print(f'\nWrote {path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
