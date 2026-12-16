"""
Robustness of the D2 main specification (fin_has_credit_line ~ dirty_mw:sbfn_active) and the D3
event study to sample, control and classification choices.

Reuses the helpers in src/analysis_credit_allocation.py. Every D2 variant uses the same
adoption-year rule (event_time == 0 dropped) and the same CRV1 clustering by ISO3 as run_did.
Only the variant-specific change differs. No wild bootstrap is run.

Variants (one row per variant in the CSV):
  baseline                  D2 main model; must reproduce coef 0.0219, se 0.0117, N 123,153
  drop_survey_le_2010       drop surveys with survey_year <= 2010
  switchers_plus_never      switcher economies plus never-member economies (join_year missing)
  switchers_only            switcher economies only
  drop_CEMAC                drop CMR, CAF, TCD, COG, GNQ, GAB
  no_controls               baseline without log_sales, foreign_owned_dummy, exporter_dummy
  drop_<ISO3>               leave-one-out for the 5 switcher economies with the most firm rows
  dirty_mw_v31              Rev. 3.1 dirty flag in place of dirty_mw, on firms where it is non-missing,
                            with iso3 x dirty_mw_v31 FE
  D3_drop_IND               D3 event study (reference pre_near, as run_d3) with India dropped;
                            one row per dirty_x_* bin term

Output: <out-dir>/credit_allocation_robustness.csv (default data/processed)

Usage (from the repository root):
    python3 src/analysis_credit_allocation_robustness.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from analysis_credit_allocation import (DCTRL_VARS, FE_BASE, FE_SWITCH, d_sample, load_all_waves,
                                        run_d3, switchers)
from analysis_sbfn_stage import guard_synthetic

BASE_COEF, BASE_SE, BASE_N = 0.0219, 0.0117, 123_153
COEF_TOL = 1e-4
CEMAC = ['CMR', 'CAF', 'TCD', 'COG', 'GNQ', 'GAB']
OUT_COLS = ['variant', 'term', 'coef', 'se', 'p', 'n_obs', 'n_economies', 'n_switchers']


def estimate_d2(name, df, dcol, fe_cols, controls=True):
    """D2-style estimate: dcol:sbfn_active | fe_cols, CRV1 by iso3, adoption-year rows dropped.

    The estimation sample is d_sample(...) for every variant, so the controls are the only
    difference in the no-controls variant. Returns (rows, n_switchers, n_economies, switcher list).
    """
    import pyfixest as pf
    d = d_sample(df, name, 'fin_has_credit_line', dcol, drop_adopt=True)
    if d.empty or d['fin_has_credit_line'].nunique() < 2:
        print(f'[SKIP] {name}: no usable observations or no outcome variation')
        return None
    sw = switchers(d, dcol)
    ctrl = f' + {" + ".join(DCTRL_VARS)}' if controls else ''
    treat = f'{dcol}:sbfn_active'
    fml = f'fin_has_credit_line ~ {treat}{ctrl} | {" + ".join(fe_cols)}'
    try:
        fit = pf.feols(fml, data=d, vcov={'CRV1': 'iso3'})
    except Exception as e:
        print(f'[SKIP] {name}: {type(e).__name__}: {e}')
        return None
    tid = fit.tidy()
    n_eco = int(d['iso3'].nunique())
    print(f'[{name}] {fml}\n    N={int(fit._N):,}; economies={n_eco}; switchers={len(sw)}')
    row = {'variant': name, 'term': treat, 'coef': float(tid.loc[treat, 'Estimate']),
           'se': float(tid.loc[treat, 'Std. Error']), 'p': float(tid.loc[treat, 'Pr(>|t|)']),
           'n_obs': int(fit._N), 'n_economies': n_eco, 'n_switchers': len(sw)}
    return [row], d, sw


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()
    guard_synthetic(args.data_dir, args.out_dir)

    df = load_all_waves(args.data_dir)
    if df is None:
        raise SystemExit('All-waves dataset missing; build it with src/build_credit_allocation_dataset.py')

    rows = []

    # 1. Baseline (also defines the switcher set and the estimation sample for the subsets)
    res = estimate_d2('baseline', df, 'dirty_mw', FE_SWITCH)
    if res is None:
        raise SystemExit('Baseline could not be estimated')
    base_rows, d_base, sw_base = res
    b = base_rows[0]
    print(f'\nBaseline: coef={b["coef"]:.6f} se={b["se"]:.6f} N={b["n_obs"]:,}')
    if abs(b['coef'] - BASE_COEF) > COEF_TOL:
        raise SystemExit(f'Baseline coef {b["coef"]:.6f} differs from {BASE_COEF} by more than {COEF_TOL}; stopping')
    if abs(b['se'] - BASE_SE) > 1e-4:
        print(f'WARNING: baseline se {b["se"]:.6f} differs from {BASE_SE}')
    if b['n_obs'] != BASE_N:
        raise SystemExit(f'Baseline N {b["n_obs"]:,} differs from {BASE_N:,}; stopping')
    rows += base_rows

    # 2. Drop surveys with survey_year <= 2010
    res = estimate_d2('drop_survey_le_2010', df[df['survey_year'] > 2010].copy(), 'dirty_mw', FE_SWITCH)
    rows += res[0] if res else []

    # 3. Switcher economies plus never-members (join_year missing)
    keep = df['iso3'].isin(sw_base) | df['join_year'].isna()
    res = estimate_d2('switchers_plus_never', df[keep].copy(), 'dirty_mw', FE_SWITCH)
    rows += res[0] if res else []

    # 4. Switcher economies only
    res = estimate_d2('switchers_only', df[df['iso3'].isin(sw_base)].copy(), 'dirty_mw', FE_SWITCH)
    rows += res[0] if res else []

    # 5. Drop CEMAC economies
    res = estimate_d2('drop_CEMAC', df[~df['iso3'].isin(CEMAC)].copy(), 'dirty_mw', FE_SWITCH)
    rows += res[0] if res else []

    # 6. No controls
    res = estimate_d2('no_controls', df, 'dirty_mw', FE_SWITCH, controls=False)
    rows += res[0] if res else []

    # 7. Leave-one-out for the 5 switcher economies with the most firm rows in the estimation sample
    counts = d_base[d_base['iso3'].isin(sw_base)].groupby('iso3').size()
    top5 = sorted(counts.index, key=lambda i: (-counts[i], i))[:5]
    print(f'\nLeave-one-out economies (most firm rows among switchers): '
          f'{[(i, int(counts[i])) for i in top5]}')
    for iso in top5:
        res = estimate_d2(f'drop_{iso}', df[df['iso3'] != iso].copy(), 'dirty_mw', FE_SWITCH)
        rows += res[0] if res else []

    # 8. Rev. 3.1 dirty flag, on firms where it is non-missing, iso3 x dirty_mw_v31 FE
    v31 = df[df['dirty_mw_v31'].notna()].copy()
    v31['iso_dirty_v31'] = v31['iso3'] + '_' + v31['dirty_mw_v31'].astype(int).astype(str)
    res = estimate_d2('dirty_mw_v31', v31, 'dirty_mw_v31', FE_BASE + ['iso_dirty_v31'])
    rows += res[0] if res else []

    # D3 event study with India dropped (run_d3 is run unchanged; its rows are relabelled)
    print('\n--- D3 event study, India (IND) dropped ---')
    n_ind = int((df['iso3'] == 'IND').sum())
    print(f'Dropping IND rows: {n_ind:,}')
    d3_rows = run_d3(df[df['iso3'] != 'IND'].copy())
    for r in d3_rows:
        rows.append({'variant': 'D3_drop_IND', 'term': r['term'], 'coef': r['coef'], 'se': r['se'],
                     'p': r['p'], 'n_obs': r['n_obs'], 'n_economies': r['n_countries'],
                     'n_switchers': r['n_switchers']})

    out = pd.DataFrame(rows).reindex(columns=OUT_COLS)
    for c in ['n_obs', 'n_economies', 'n_switchers']:
        out[c] = out[c].astype('Int64')
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / 'credit_allocation_robustness.csv'
    out.to_csv(path, index=False)

    print('\nRobustness table')
    print(out.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
    print(f'\nWrote {path}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
