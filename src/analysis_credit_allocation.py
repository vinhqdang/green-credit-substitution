"""
Do dirty (pollution-intensive) manufacturing firms get bank credit differently in SBFN economies?

Input: <data-dir>/processed/credit_allocation_global.parquet
       (built by src/build_credit_allocation_dataset.py)
Outcome: fin_has_credit_line (C1-C4), fin_applied_loan (C5). Logit, clustered by country.
Controls: log_sales, foreign_owned_dummy, exporter_dummy (ISIC FE replace sector_broad in
C1, C2, C4, C5; C3 uses C(sector_broad) since it has no ISIC fixed effects).

  C1  dirty_mw:sbfn_member + controls + country FE + ISIC 2-digit FE
  C2  dirty_mw:stage + controls + country FE + ISIC 2-digit FE
      (stage as in S1 of analysis_sbfn_stage.py; blank-stage members dropped)
  C3  dirty_mw * sbfn_member + controls + C(sector_broad), no fixed effects
  C4  C1 with dirty_mw_plus_petroleum
  C5  C1 with fin_applied_loan as outcome (if present)

Main effects of dirty_mw (absorbed by ISIC FE) and of sbfn_member (absorbed by country
FE) are not in C1, C2, C4, C5; only the interaction is identified.

Usage (from the repository root):
    python src/analysis_credit_allocation.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from analysis_sbfn_stage import CLUSTER, attach_stage, fit_logit, report, tidy_rows

CTRL = 'log_sales + foreign_owned_dummy + exporter_dummy'
CTRL_VARS = ['log_sales', 'foreign_owned_dummy', 'exporter_dummy']
FE = f'C({CLUSTER}) + C(isic_2digit)'


def keep_dirty(term):
    return 'dirty_mw' in term or term == 'sbfn_member'

# ---------------------------------------------------------------------------
# D models: all WBES country-years (credit line asked in every wave), LPM with
# absorbed fixed effects (pyfixest), standard errors clustered by ISO3.
# ---------------------------------------------------------------------------
ALL_WAVES = 'credit_allocation_all_waves.parquet'
DCTRL = 'log_sales + foreign_owned_dummy + exporter_dummy'
# Event-time bins (event_time = survey_year - join_year); -1 is the omitted reference.
EVENT_BINS = [('pre', 'ev_pre'), ('m4_m2', 'ev_m4_m2'), ('adopt', 'ev_adopt'),
              ('1_2', 'ev_1_2'), ('3_5', 'ev_3_5'), ('6p', 'ev_6p')]
WILD_REPS = 9999
WILD_SEED = 20260815
WILD_OUT = ['wild_p', 'wild_ci_low', 'wild_ci_high']
FE_SWITCH_COLS = ['country_survey_label', 'isic_2digit', 'iso_dirty']


def load_all_waves(data_dir):
    path = Path(data_dir) / 'processed' / ALL_WAVES
    if not path.exists():
        print(f'[SKIP] D models: {path} not found; build it with src/build_credit_allocation_dataset.py')
        return None
    df = pd.read_parquet(path)
    n0 = len(df)
    no_iso = df['iso3'].isna()
    print(f'\nAll-waves rows: {n0:,}; economy-surveys: {df["country_survey_label"].nunique()}; '
          f'ISO3 economies: {df["iso3"].nunique()}')
    if no_iso.any():
        names = sorted(df.loc[no_iso, 'country_name'].unique())
        print(f'Dropped {int(no_iso.sum()):,} rows with no ISO3 (names: {names})')
    df = df[~no_iso].copy()
    df['iso3'] = df['iso3'].astype(str)
    df['iso_dirty'] = df['iso3'] + '_' + df['dirty_mw'].astype('Int64').astype(str)
    return df


def switcher_economies(df):
    """Economies with at least one firm-row before and one after adoption (sbfn_active varies)."""
    g = df.groupby('iso3')['sbfn_active'].agg(['min', 'max'])
    sw = sorted(g.index[(g['min'] == 0) & (g['max'] == 1)])
    names = df.loc[df['iso3'].isin(sw)].groupby('iso3')['country_name'].first()
    print(f'\nSwitcher economies (surveyed before and after SBFN adoption): {len(sw)}')
    print('    ' + ', '.join(f'{names[i]} ({i})' for i in sw))
    return sw


def add_event_bins(df):
    t = df['event_time']
    never = df['join_year'].isna()
    df['ev_pre'] = (never | (t < -4)).astype(float)
    df['ev_m4_m2'] = t.between(-4, -2).astype(float)
    df['ev_adopt'] = t.eq(0).astype(float)   # survey in the adoption year: sbfn_active = 0 there
    df['ev_1_2'] = t.between(1, 2).astype(float)
    df['ev_3_5'] = t.between(3, 5).astype(float)
    df['ev_6p'] = (t >= 6).astype(float)
    # event_time == -1 is the reference bin (all bin dummies zero for ever-members)
    for _, col in EVENT_BINS:
        df[f'dirty_x_{col}'] = df['dirty_mw'] * df[col]
    return df


def demean_fe(M, fe_codes, max_iter=1000, tol=1e-10):
    """Partial out several fixed effects by alternating projections (Frisch-Waugh-Lovell)."""
    X = np.asarray(M, dtype=float).copy()
    counts = [np.bincount(c) for c in fe_codes]
    for _ in range(max_iter):
        old = X.copy()
        for codes, cnt in zip(fe_codes, counts):
            sums = np.zeros((cnt.size, X.shape[1]))
            np.add.at(sums, codes, X)
            X = X - (sums / cnt[:, None])[codes]
        if np.max(np.abs(X - old)) < tol:
            break
    return X


def wild_inference(d, term, dcol, outcome, fe_cols, name, fit_full):
    """Wild cluster bootstrap (ISO3 clusters) for one focal coefficient.

    pyfixest's wildboottest is unreliable with several absorbed fixed effects (checked on the
    synthetic data), so the FE are partialled out first (FWL) and the bootstrap runs on the
    residualised regression without FE. The coefficient equals the full-FE estimate (checked).
    p-value: null imposed. 95% CI: percentile-t from the bootstrapped draws (null not imposed),
    around the estimate. Webb weights if fewer than 12 ISO3 clusters have variation in the
    regressor, else Rademacher.
    """
    import pyfixest as pf
    x = (d[dcol] * d['sbfn_active']).to_numpy(dtype=float)
    ctrl = d[['log_sales', 'foreign_owned_dummy', 'exporter_dummy']].to_numpy(dtype=float)
    y = d[outcome].to_numpy(dtype=float)
    fe_codes = [pd.factorize(d[c])[0].astype('int64') for c in fe_cols]
    R = demean_fe(np.column_stack([y, x, ctrl]), fe_codes)
    r = pd.DataFrame({'y_t': R[:, 0], 'x_t': R[:, 1], 'iso_id': d['iso_id'].to_numpy()})
    for j, c in enumerate(['log_sales', 'foreign_owned_dummy', 'exporter_dummy']):
        r[f'c{j}_t'] = R[:, 2 + j]
    rhs = 'x_t + c0_t + c1_t + c2_t'
    rr = pf.feols(f'y_t ~ {rhs} - 1', data=r)
    b = float(rr.coef()['x_t'])
    b_full = float(fit_full.coef()[term])
    if abs(b - b_full) > 1e-6 * max(1.0, abs(b_full)):
        print(f'WARNING [{name}]: FWL coefficient {b:.6f} differs from full-FE {b_full:.6f}')

    g_var = int(d.loc[(d[dcol] * d['sbfn_active']).ne(0), 'iso_id'].nunique())
    weights = 'webb' if g_var < 12 else 'rademacher'
    kw = dict(param='x_t', cluster='iso_id', reps=WILD_REPS, weights_type=weights, seed=WILD_SEED)
    p_val = float(rr.wildboottest(impose_null=True, **kw)['Pr(>|t|)'])
    _, draws = rr.wildboottest(impose_null=False, return_bootstrapped_t_stats=True, **kw)
    draws = np.asarray(draws, dtype=float)
    # draws are bootstrapped t-statistics of the residualised regression (checked: sd ~ 1)
    se_r = float(rr.se()['x_t'])
    q_lo, q_hi = np.quantile(draws, [0.025, 0.975])
    ci_low, ci_high = b - se_r * q_hi, b - se_r * q_lo
    print(f'    [{name}] wild bootstrap (FE partialled out): {weights} weights, G with variation={g_var}, '
          f'reps={WILD_REPS}, seed={WILD_SEED}: p={p_val:.4f}, 95% CI [{ci_low:.4f}, {ci_high:.4f}]')
    return {'wild_p': p_val, 'wild_ci_low': ci_low, 'wild_ci_high': ci_high}


def fit_lpm(name, formula, data, outcome, fe_note, keep, expect=None, wild=None):
    """LPM with pyfixest and CRV1 clustering by ISO3. Returns tidy rows or [] with a SKIP message."""
    import pyfixest as pf
    req = [outcome, 'iso3'] + [c for c in ['log_sales', 'foreign_owned_dummy', 'exporter_dummy',
                                             'dirty_mw', 'dirty_mw_plus_petroleum', 'sbfn_active',
                                             'isic_2digit', 'country_survey_label', 'iso_dirty']
                               if c in formula]
    d = data.dropna(subset=[c for c in req if c in data.columns]).copy()
    if d[outcome].nunique() < 2:
        print(f'[SKIP] {name}: outcome {outcome} has no variation')
        return []
    d['iso_id'] = pd.factorize(d['iso3'])[0].astype('int64')
    try:
        fit = pf.feols(formula, data=d, vcov={'CRV1': 'iso3'})
    except Exception as e:
        print(f'[SKIP] {name}: {type(e).__name__}: {e}')
        return []
    tid = fit.tidy()
    for term in expect or []:
        if term not in tid.index:
            print(f'WARNING [{name}]: {term} is not estimated (collinear or no observations). If the event-time '
                  f'bins are exhaustive, the reference is then not event time -1; check the -1 counts above.')
    rows = []
    n_obs = int(fit._N)
    for term in tid.index:
        if not keep(term):
            continue
        row = {'model': name, 'term': term, 'coef': float(tid.loc[term, 'Estimate']),
               'se': float(tid.loc[term, 'Std. Error']), 'p': float(tid.loc[term, 'Pr(>|t|)']),
               'n_obs': n_obs, 'n_countries': d['iso3'].nunique()}
        if wild is not None and term == wild[0]:
            row.update(wild_inference(d, term, wild[1], outcome, wild[2], name, fit))
        rows.append(row)
    print(f'\n[{name}] {formula}\n    FE: {fe_note}; N={n_obs:,}; economies={d["iso3"].nunique()}')
    print(tid.round(4).to_string())
    return rows


def run_d_models(data_dir, rows):
    df = load_all_waves(data_dir)
    if df is None:
        return
    switcher_economies(df)
    df = add_event_bins(df)

    keep_d = lambda t: 'dirty' in t
    fe_base = 'country_survey_label + isic_2digit'
    fe_switch = fe_base + ' + iso_dirty'

    # D1: credit-line gap change, country-survey FE + ISIC FE
    rows += fit_lpm('D1_dirty_x_sbfn_active_cysurvey_isicfe',
                    f'fin_has_credit_line ~ dirty_mw:sbfn_active + {DCTRL} | {fe_base}',
                    df, 'fin_has_credit_line', fe_base, keep_d)

    # D2 (main): add economy x dirty FE, identified only from switchers
    rows += fit_lpm('D2_main_dirty_x_sbfn_active_with_iso_x_dirty_fe',
                    f'fin_has_credit_line ~ dirty_mw:sbfn_active + {DCTRL} | {fe_switch}',
                    df, 'fin_has_credit_line', fe_switch + ' (iso3 x dirty_mw)', keep_d,
                    wild=('dirty_mw:sbfn_active', 'dirty_mw', FE_SWITCH_COLS))

    # D3: event study, bins relative to adoption (reference: event time -1)
    bin_terms = ' + '.join(f'dirty_x_{col}' for _, col in EVENT_BINS)
    obs = df.assign(bin=np.select([df[col] == 1 for _, col in EVENT_BINS], [b for b, _ in EVENT_BINS],
                                  default='ref(-1)'))
    print('\nEvent-study bins (firm-rows, dirty / other):')
    print(obs.groupby(['bin', 'dirty_mw']).size().unstack(fill_value=0).to_string())
    ref = df['event_time'].eq(-1)
    print(f'Reference bin (event time -1): {int((ref & df["dirty_mw"].eq(1)).sum()):,} dirty and '
          f'{int((ref & df["dirty_mw"].eq(0)).sum()):,} other firm-rows')
    if not ref.any():
        print('WARNING: no firms at event time -1; the event-study bins are then collinear with dirty_mw '
              'and the omitted bin is not the reference. Coefficients are NOT relative to -1.')
    rows += fit_lpm('D3_event_study_dirty_x_eventbin',
                    f'fin_has_credit_line ~ {bin_terms} + {DCTRL} | {fe_switch}',
                    df, 'fin_has_credit_line', fe_switch + ' (iso3 x dirty_mw); reference: event time -1',
                    lambda t: t.startswith('dirty_x_'),
                    expect=[f'dirty_x_{col}' for _, col in EVENT_BINS])

    # D4: broader dirty definition
    rows += fit_lpm('D4_dirty_plus_petroleum_x_sbfn_active',
                    f'fin_has_credit_line ~ dirty_mw_plus_petroleum:sbfn_active + {DCTRL} | {fe_switch}',
                    df, 'fin_has_credit_line', fe_switch + ' (iso3 x dirty_mw)', keep_d,
                    wild=('dirty_mw_plus_petroleum:sbfn_active', 'dirty_mw_plus_petroleum', FE_SWITCH_COLS))

    # D5: applied for a loan (outcome), where present
    if 'fin_applied_loan' in df.columns and df['fin_applied_loan'].notna().any():
        rows += fit_lpm('D5_applied_loan_dirty_x_sbfn_active',
                        f'fin_applied_loan ~ dirty_mw:sbfn_active + {DCTRL} | {fe_switch}',
                        df, 'fin_applied_loan', fe_switch + ' (iso3 x dirty_mw)', keep_d,
                        wild=('dirty_mw:sbfn_active', 'dirty_mw', FE_SWITCH_COLS))
    else:
        print('[SKIP] D5: fin_applied_loan absent or empty in the all-waves dataset')


def write_focal_with_wild(rows, out_dir, filename):
    """Focal CSV: the usual columns plus wild bootstrap columns (blank where not computed)."""
    cols = ['model', 'term', 'coef', 'se', 'p', 'n_obs', 'n_countries'] + WILD_OUT
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    pd.DataFrame(rows).reindex(columns=cols).to_csv(path, index=False)
    print(f'\nWrote {path}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()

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
    write_focal_with_wild(rows, args.out_dir, 'credit_allocation_focal.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
