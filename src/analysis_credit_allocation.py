"""
Do dirty (pollution-intensive) manufacturing firms get bank credit differently in SBFN economies?

Membership rule. The C, S and B models (analysis_sbfn_stage.py, analysis_supervision.py and
C1-C5 below) keep the paper's published membership rule (join_year <= survey_year) for
comparability. The D models use the strict ex-ante rule sbfn_active = (join_year < survey_year),
drop adoption-year surveys (event_time == 0) in D1, D2, D4 and D5, and keep them as the 'adopt'
bin in D3.

Input: <data-dir>/processed/credit_allocation_global.parquet   (C1-C5, green-module firms)
       <data-dir>/processed/credit_allocation_all_waves.parquet (D1-D5, every core survey)
       built by src/build_credit_allocation_dataset.py

C models (logit, clustered by country; controls log_sales, foreign_owned_dummy, exporter_dummy):
  C1  dirty_mw:sbfn_member + controls + country FE + ISIC 2-digit FE
  C2  dirty_mw:stage + controls + country FE + ISIC 2-digit FE (stage as in S1)
  C3  dirty_mw * sbfn_member + controls + C(sector_broad), no fixed effects
  C4  C1 with dirty_mw_plus_petroleum
  C5  C1 with fin_applied_loan as outcome (if present)

D models (LPM, pyfixest, SEs clustered by ISO3; fixed effects absorbed):
  D1  dirty_mw:sbfn_active | survey FE + ISIC FE
  D2  D1 + iso3 x dirty_mw FE (identified from switcher economies). Main model.
  D3  event study, dirty_mw x bins, FE as D2. Reference: pre_near (event time -4 to -1).
      Bins: pre_far (never-members and event time <= -5), adopt (0), 1-3, 4-6, 7+.
  D4  D2 with dirty_mw_plus_petroleum and iso3 x dirty_mw_plus_petroleum FE
  D5  D2 with fin_applied_loan as outcome (if present)
  Wild cluster bootstrap (ISO3 clusters) for D2, D4 and D5.

Usage (from the repository root):
    python src/analysis_credit_allocation.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from analysis_sbfn_stage import CLUSTER, attach_stage, fit_logit, guard_synthetic, report, tidy_rows

# ---------------------------------------------------------------------------
# C models (unchanged)
# ---------------------------------------------------------------------------
CTRL = 'log_sales + foreign_owned_dummy + exporter_dummy'
CTRL_VARS = ['log_sales', 'foreign_owned_dummy', 'exporter_dummy']
FE = f'C({CLUSTER}) + C(isic_2digit)'


def keep_dirty(term):
    return 'dirty_mw' in term or term == 'sbfn_member'


# ---------------------------------------------------------------------------
# D models
# ---------------------------------------------------------------------------
ALL_WAVES = 'credit_allocation_all_waves.parquet'
DCTRL = 'log_sales + foreign_owned_dummy + exporter_dummy'
DCTRL_VARS = ['log_sales', 'foreign_owned_dummy', 'exporter_dummy']
FE_BASE = ['country_survey_label', 'isic_2digit']
FE_SWITCH = FE_BASE + ['iso_dirty']            # iso3 x dirty_mw
FE_SWITCH_P = FE_BASE + ['iso_dirty_p']        # iso3 x dirty_mw_plus_petroleum
WILD_REPS = 9999
WILD_SEED = 20260815                           # p-value bootstrap; CI bootstrap uses WILD_SEED + 1
D_OUT = ['wild_p', 'wild_ci_low', 'wild_ci_high', 'n_switchers', 'g_var', 'n_clusters']
# D3 bins: name -> indicator column. pre_near is the reference and is not estimated.
D3_BINS = [('pre_far', 'ev_pre_far'), ('adopt', 'ev_adopt'), ('1_3', 'ev_1_3'),
           ('4_6', 'ev_4_6'), ('7p', 'ev_7p')]
D3_REF = ('pre_near', 'ev_pre_near')


def demean_fe(M, fe_codes, max_iter=2000, tol=1e-10):
    """Partial out several fixed effects by alternating projections (Frisch-Waugh-Lovell).

    Returns (residualised matrix, converged flag, final max change, iterations).
    """
    X = np.asarray(M, dtype=float).copy()
    counts = [np.bincount(c) for c in fe_codes]
    change, it = np.inf, 0
    for it in range(1, max_iter + 1):
        old = X.copy()
        for codes, cnt in zip(fe_codes, counts):
            for j in range(X.shape[1]):
                sums = np.bincount(codes, weights=X[:, j], minlength=cnt.size)
                X[:, j] -= (sums / cnt)[codes]
        change = float(np.max(np.abs(X - old))) if X.size else 0.0
        if change < tol:
            return X, True, change, it
    return X, False, change, it


def load_all_waves(data_dir):
    path = Path(data_dir) / 'processed' / ALL_WAVES
    if not path.exists():
        print(f'[SKIP] D models: {path} not found; build it with src/build_credit_allocation_dataset.py')
        return None
    df = pd.read_parquet(path)
    print(f'\nAll-waves rows: {len(df):,}; surveys: {df["country_survey_label"].nunique()}')
    no_iso = df['iso3'].isna()
    if no_iso.any():
        names = sorted(df.loc[no_iso, 'country_name'].astype(str).unique())
        print(f'Dropped {int(no_iso.sum()):,} rows with no ISO3 (names: {names})')
    df = df[~no_iso].copy()
    df = df[df['dirty_mw'].notna() & df['dirty_mw_plus_petroleum'].notna()].copy()
    df['iso3'] = df['iso3'].astype(str)
    df['isic_revision'] = df['isic_revision'].astype(str)
    df['iso_dirty'] = df['iso3'] + '_' + df['dirty_mw'].astype(int).astype(str)
    df['iso_dirty_p'] = df['iso3'] + '_' + df['dirty_mw_plus_petroleum'].astype(int).astype(str)
    # Survey-level missingness (checked per survey, not per row)
    g = df.groupby('country_survey_label')
    k8_all_nan = g['fin_has_credit_line'].apply(lambda x: x.isna().all())
    k16_all_nan = g['fin_applied_loan'].apply(lambda x: x.isna().all()) if 'fin_applied_loan' in df else None
    either = k8_all_nan if k16_all_nan is None else (k8_all_nan | k16_all_nan)
    print(f'Surveys with k8 (credit line) entirely missing: {int(k8_all_nan.sum())} of {len(k8_all_nan)} '
          f'({k8_all_nan.mean():.1%})')
    if k16_all_nan is not None:
        print(f'Surveys with k16 (applied for loan) entirely missing: {int(k16_all_nan.sum())} of '
              f'{len(k16_all_nan)} ({k16_all_nan.mean():.1%}); k8 or k16 missing: {either.mean():.1%} of surveys')
    return df


def d_sample(df, name, outcome, dcol, drop_adopt):
    req = [outcome, dcol, 'sbfn_active', 'iso3', 'country_survey_label', 'isic_2digit',
           'iso_dirty', 'iso_dirty_p'] + DCTRL_VARS
    d = df.dropna(subset=req).copy()
    if drop_adopt:
        m = d['event_time'].eq(0)
        print(f'[{name}] adoption-year surveys dropped (event_time == 0): {int(m.sum()):,} rows, '
              f'{d.loc[m, "iso3"].nunique()} economies, {d.loc[m, "country_survey_label"].nunique()} surveys')
        d = d[~m].copy()
    return d


def switchers(d, dcol):
    """Economies with dirty and non-dirty firms each observed with sbfn_active = 0 and = 1."""
    cells = pd.DataFrame({'iso3': d['iso3'].to_numpy(), 'dg': d[dcol].astype(int).to_numpy(),
                          'act': d['sbfn_active'].astype(int).to_numpy()})
    g = cells.groupby(['iso3', 'dg', 'act']).size().unstack(['dg', 'act'], fill_value=0)
    g = g.reindex(columns=pd.MultiIndex.from_product([[0, 1], [0, 1]]), fill_value=0)
    return sorted(g.index[(g > 0).all(axis=1)])


def g_var_count(d, dcol):
    """Clusters (ISO3) in which the treatment dcol*sbfn_active is not constant."""
    x = d[dcol] * d['sbfn_active']
    return int((x.groupby(d['iso3']).nunique() > 1).sum())


def print_switchers(name, d, sw):
    names = d.loc[d['iso3'].isin(sw)].groupby('iso3')['country_name'].first()
    print(f'[{name}] switcher economies: {len(sw)}')
    print('    ' + (', '.join(f'{names.get(i, i)} ({i})' for i in sw) or 'none'))


def wild_inference(d, dcol, outcome, fe_cols, b_full, se_full, name, n_sw, gv):
    """Wild cluster bootstrap (ISO3 clusters), FE partialled out first (FWL).

    p-value: null imposed, seed WILD_SEED. 95% CI: percentile-t around the full-model estimate
    with the CRV1 (ISO3) standard error, from bootstrapped t-statistics (null not imposed),
    seed WILD_SEED + 1. Webb weights if fewer than 12 switcher economies, else Rademacher.
    The switcher count (n_sw) drives the choice; gv is reported only.
    """
    import pyfixest as pf
    x = (d[dcol] * d['sbfn_active']).to_numpy(dtype=float)
    ctrl = d[DCTRL_VARS].to_numpy(dtype=float)
    y = d[outcome].to_numpy(dtype=float)
    fe_codes = [pd.factorize(d[c])[0].astype('int64') for c in fe_cols]
    R, conv, change, iters = demean_fe(np.column_stack([y, x, ctrl]), fe_codes)
    if not conv:
        print(f'WARNING [{name}]: alternating projections did not converge (max change {change:.2e} '
              f'after {iters} iterations); wild results are unreliable.')
    r = pd.DataFrame({'y_t': R[:, 0], 'x_t': R[:, 1], 'iso_id': d['iso_id'].to_numpy()})
    for j in range(len(DCTRL_VARS)):
        r[f'c{j}_t'] = R[:, 2 + j]
    rr = pf.feols('y_t ~ x_t + c0_t + c1_t + c2_t - 1', data=r)
    b_fwl = float(rr.coef()['x_t'])
    if abs(b_fwl - b_full) > 1e-6 * max(1.0, abs(b_full)):
        print(f'WARNING [{name}]: FWL coefficient {b_fwl:.6f} differs from full-FE {b_full:.6f}')

    weights = 'webb' if n_sw < 12 else 'rademacher'
    kw = dict(param='x_t', cluster='iso_id', reps=WILD_REPS, weights_type=weights)
    p_val = float(rr.wildboottest(impose_null=True, seed=WILD_SEED, **kw)['Pr(>|t|)'])
    _, draws = rr.wildboottest(impose_null=False, return_bootstrapped_t_stats=True,
                               seed=WILD_SEED + 1, **kw)
    draws = np.asarray(draws, dtype=float)
    q_lo, q_hi = np.quantile(draws, [0.025, 0.975])
    ci_low, ci_high = b_full - se_full * q_hi, b_full - se_full * q_lo
    print(f'    [{name}] wild bootstrap (FE partialled out): {weights} weights, switchers={n_sw}, g_var={gv}, '
          f'reps={WILD_REPS}, p seed={WILD_SEED}, CI seed={WILD_SEED + 1}: p={p_val:.4f}, '
          f'95% CI [{ci_low:.4f}, {ci_high:.4f}]')
    return {'wild_p': p_val, 'wild_ci_low': ci_low, 'wild_ci_high': ci_high}


def run_did(name, outcome, dcol, fe_cols, df, wild):
    """D1, D2, D4, D5: dcol:sbfn_active with absorbed FE, adoption-year surveys dropped."""
    import pyfixest as pf
    d = d_sample(df, name, outcome, dcol, drop_adopt=True)
    if d.empty or d[outcome].nunique() < 2:
        print(f'[SKIP] {name}: no usable observations or no outcome variation')
        return []
    d['iso_id'] = pd.factorize(d['iso3'])[0].astype('int64')
    sw = switchers(d, dcol)
    gv = g_var_count(d, dcol)
    ncl = int(d['iso3'].nunique())
    print_switchers(name, d, sw)
    treat = f'{dcol}:sbfn_active'
    fml = f'{outcome} ~ {treat} + {DCTRL} | {" + ".join(fe_cols)}'
    try:
        fit = pf.feols(fml, data=d, vcov={'CRV1': 'iso3'})
    except Exception as e:
        print(f'[SKIP] {name}: {type(e).__name__}: {e}')
        return []
    tid = fit.tidy()
    print(f'\n[{name}] {fml}\n    N={int(fit._N):,}; economies={ncl}; switchers={len(sw)}; g_var={gv}')
    print(tid.round(4).to_string())
    rows = []
    for term in tid.index:
        if 'dirty' not in term:
            continue
        row = {'model': name, 'term': term, 'coef': float(tid.loc[term, 'Estimate']),
               'se': float(tid.loc[term, 'Std. Error']), 'p': float(tid.loc[term, 'Pr(>|t|)']),
               'n_obs': int(fit._N), 'n_countries': ncl,
               'n_switchers': len(sw), 'g_var': gv, 'n_clusters': ncl}
        if wild and term == treat:
            row.update(wild_inference(d, dcol, outcome, fe_cols, float(fit.coef()[term]),
                                      float(fit.se()[term]), name, len(sw), gv))
        rows.append(row)
    return rows


def run_d3(df):
    """Event study: dirty_mw x bins, reference pre_near (event time -4 to -1), FE as D2."""
    import pyfixest as pf
    name = 'D3_event_study_dirty_x_eventbin'
    d = d_sample(df, name, 'fin_has_credit_line', 'dirty_mw', drop_adopt=False)
    t = d['event_time']
    never = d['join_year'].isna()
    d['ev_pre_far'] = (never | (t <= -5)).astype(float)
    d['ev_pre_near'] = t.between(-4, -1).astype(float)
    d['ev_adopt'] = t.eq(0).astype(float)
    d['ev_1_3'] = t.between(1, 3).astype(float)
    d['ev_4_6'] = t.between(4, 6).astype(float)
    d['ev_7p'] = (t >= 7).astype(float)
    for _, col in D3_BINS + [D3_REF]:
        d[f'dirty_x_{col}'] = d['dirty_mw'] * d[col]
    d['iso_id'] = pd.factorize(d['iso3'])[0].astype('int64')

    sw = switchers(d, 'dirty_mw')
    print_switchers(name, d, sw)
    print('\nEvent-time bins: firm-rows (dirty) and switcher economies with dirty firms in the bin')
    counts = {}
    for label, col in [D3_REF] + D3_BINS:
        m = d[col].eq(1) & d['dirty_mw'].eq(1)
        n_sw = int(d.loc[m & d['iso3'].isin(sw), 'iso3'].nunique())
        counts[label] = n_sw
        tag = ' (REFERENCE)' if (label, col) == D3_REF else ''
        print(f'    {label:9s}: {int(m.sum()):6,} dirty rows; {n_sw} switcher clusters{tag}')
    if counts[D3_REF[0]] < 3:
        print(f'[SKIP] {name}: the reference bin {D3_REF[0]} has {counts[D3_REF[0]]} switcher clusters '
              f'with dirty firms (< 3). The event study is not estimated.')
        return []
    empty = [label for label, _ in D3_BINS if counts[label] == 0]
    if empty:
        print(f'[SKIP] {name}: estimated bin(s) with 0 switcher clusters: {empty}. Not estimated.')
        return []

    terms = [f'dirty_x_{col}' for _, col in D3_BINS]
    # g_var for D3: economies whose dirty firms are observed in more than one event-time bin
    bin_of = np.select([d[col].eq(1) for _, col in [D3_REF] + D3_BINS],
                       [label for label, _ in [D3_REF] + D3_BINS], default='none')
    dirty_bins = pd.DataFrame({'iso3': d['iso3'].to_numpy(), 'bin': bin_of,
                               'dirty': d['dirty_mw'].to_numpy()})
    dirty_bins = dirty_bins[dirty_bins['dirty'].eq(1)]
    gv = int((dirty_bins.groupby('iso3')['bin'].nunique() > 1).sum())
    ncl = int(d['iso3'].nunique())

    fml = (f'fin_has_credit_line ~ {" + ".join(terms)} + {DCTRL} | '
           f'{" + ".join(FE_SWITCH)}')
    try:
        fit = pf.feols(fml, data=d, vcov={'CRV1': 'iso3'})
    except Exception as e:
        print(f'[SKIP] {name}: {type(e).__name__}: {e}')
        return []
    tid = fit.tidy()
    print(f'\n[{name}] {fml}\n    reference: {D3_REF[0]}; N={int(fit._N):,}; economies={ncl}; '
          f'switchers={len(sw)}; g_var={gv}')
    print(tid.round(4).to_string())
    for term in terms:
        if term not in tid.index:
            print(f'WARNING [{name}]: {term} not estimated (collinear); check the bin counts above.')
    rows = []
    for term in tid.index:
        if not term.startswith('dirty_x_'):
            continue
        rows.append({'model': name, 'term': term, 'coef': float(tid.loc[term, 'Estimate']),
                     'se': float(tid.loc[term, 'Std. Error']), 'p': float(tid.loc[term, 'Pr(>|t|)']),
                     'n_obs': int(fit._N), 'n_countries': ncl,
                     'n_switchers': len(sw), 'g_var': gv, 'n_clusters': ncl})
    return rows


def write_focal(rows, out_dir, filename):
    """Focal CSV: the usual columns plus D diagnostics (blank for C models)."""
    cols = ['model', 'term', 'coef', 'se', 'p', 'n_obs', 'n_countries', 'wild_p', 'wild_ci_low',
            'wild_ci_high', 'n_switchers', 'g_var', 'n_clusters']
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    out = pd.DataFrame(rows).reindex(columns=cols)
    for c in ['n_obs', 'n_countries', 'n_switchers', 'g_var', 'n_clusters']:
        out[c] = out[c].astype('Int64')
    out.to_csv(path, index=False)
    print(f'\nWrote {path}')


def run_d_models(data_dir, rows):
    df = load_all_waves(data_dir)
    if df is None:
        return
    rows += run_did('D1_dirty_x_sbfn_active_survey_isicfe', 'fin_has_credit_line', 'dirty_mw',
                    FE_BASE, df, wild=False)
    rows += run_did('D2_main_dirty_x_sbfn_active_iso_x_dirty_fe', 'fin_has_credit_line', 'dirty_mw',
                    FE_SWITCH, df, wild=True)
    rows += run_d3(df)
    rows += run_did('D4_dirty_plus_petroleum_x_sbfn_active_iso_x_dirty_plus_fe', 'fin_has_credit_line',
                    'dirty_mw_plus_petroleum', FE_SWITCH_P, df, wild=True)
    if 'fin_applied_loan' in df.columns and df['fin_applied_loan'].notna().any():
        rows += run_did('D5_applied_loan_dirty_x_sbfn_active_iso_x_dirty_fe', 'fin_applied_loan',
                        'dirty_mw', FE_SWITCH, df, wild=True)
    else:
        print('[SKIP] D5: fin_applied_loan absent or empty in the all-waves dataset')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()
    guard_synthetic(args.data_dir, args.out_dir)

    path = Path(args.data_dir) / 'processed' / 'credit_allocation_global.parquet'
    if not path.exists():
        raise SystemExit(f'Missing {path}; build it with src/build_credit_allocation_dataset.py')
    df = pd.read_parquet(path)
    df['sbfn_member'] = pd.to_numeric(df['sbfn_member'], errors='coerce')
    df['isic_2digit'] = pd.to_numeric(df['isic_2digit'], errors='coerce').astype('float64')
    print(f'Manufacturing firms: {len(df):,}; economies: {df[CLUSTER].nunique()}; '
          f'with sbfn_member: {df["sbfn_member"].notna().sum():,}')

    rows = []

    # C1
    base = ['fin_has_credit_line', 'dirty_mw', 'sbfn_member', CLUSTER, 'isic_2digit'] + CTRL_VARS
    res, d = fit_logit('C1', f'fin_has_credit_line ~ dirty_mw:sbfn_member + {CTRL} + {FE}', df, base)
    if res is not None:
        rows += tidy_rows('C1_dirty_mw_x_sbfn_cfe_isicfe', res, d, keep_dirty)

    # C2: stage from the S1 rule (blank-stage members dropped)
    dstg = attach_stage(df, args.data_dir)
    blank = dstg['sbfn_member'].eq(1) & dstg['stage'].isna()
    print(f'\nC2: SBFN members with no stage value dropped: {blank.sum():,} firms, '
          f'{dstg.loc[blank, CLUSTER].nunique()} economies')
    dstg = dstg[~blank].copy()
    res, d = fit_logit('C2', f'fin_has_credit_line ~ dirty_mw:stage + {CTRL} + {FE}', dstg, base + ['stage'])
    if res is not None:
        rows += tidy_rows('C2_dirty_mw_x_stage_cfe_isicfe', res, d, keep_dirty)

    # C3: no fixed effects
    res, d = fit_logit('C3', f'fin_has_credit_line ~ dirty_mw * sbfn_member + {CTRL} + C(sector_broad)',
                       df, base + ['sector_broad'])
    if res is not None:
        rows += tidy_rows('C3_dirty_mw_x_sbfn_no_fe', res, d, keep_dirty)

    # C4: broader dirty definition
    base4 = [c for c in base if c != 'dirty_mw'] + ['dirty_mw_plus_petroleum']
    res, d = fit_logit('C4', f'fin_has_credit_line ~ dirty_mw_plus_petroleum:sbfn_member + {CTRL} + {FE}',
                       df, base4)
    if res is not None:
        rows += tidy_rows('C4_dirty_plus_petroleum_x_sbfn_cfe_isicfe', res, d, keep_dirty)

    # C5: applied for a loan (outcome)
    if 'fin_applied_loan' in df.columns and df['fin_applied_loan'].notna().any():
        res, d = fit_logit('C5', f'fin_applied_loan ~ dirty_mw:sbfn_member + {CTRL} + {FE}', df,
                           ['fin_applied_loan'] + [c for c in base if c != 'fin_has_credit_line'])
        if res is not None:
            rows += tidy_rows('C5_applied_loan_dirty_mw_x_sbfn_cfe_isicfe', res, d, keep_dirty)
    else:
        print('[SKIP] C5: fin_applied_loan absent or empty in the dataset')

    run_d_models(args.data_dir, rows)

    report(rows, 'Focal coefficients (dirty-industry credit allocation)')
    write_focal(rows, args.out_dir, 'credit_allocation_focal.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
