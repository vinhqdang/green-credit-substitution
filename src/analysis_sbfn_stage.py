"""
SBFN progression-stage analysis (global WBES sample, outcome co2_monitor).

Tests whether the credit-to-green-practice link is stronger in economies further
along the SBFN Multi-Tiered Progress Framework. All models: logit, standard
errors clustered by country, controls log_sales, foreign_owned_dummy,
exporter_dummy and C(sector_broad).

  S1  credit + credit:stage + controls + country FE
      stage = stage_ordinal for SBFN members, 0 for non-members.
  S2  credit x stage-group dummies (non-member reference) + controls + country FE
      groups: Preparation (1-2), Developing (3), Advancing (4), Consolidating (5).
  S3  as S1 with stage_ordinal_conservative.
  S4  SBFN members only: credit + credit:stage_ordinal + controls + country FE.

Country-level stage is absorbed by country FE in S1-S3; only its interaction
with firm-level credit access is identified.

Also exports helpers used by analysis_supervision.py and
analysis_credit_allocation.py (label normalisation, stage attachment, logit
fitting with skip-on-failure, tidy focal-coefficient output).

Usage (from the repository root):
    python src/analysis_sbfn_stage.py [--data-dir data] [--out-dir data/processed]
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

CLUSTER = 'country_survey_label'
GLOBAL_FILE = 'analysis_global.parquet'   # <data-dir>/processed/
STAGE_FILE = 'sbfn_stage_global.csv'       # <data-dir>/
CONTROLS = 'log_sales + foreign_owned_dummy + exporter_dummy + C(sector_broad)'
CONTROL_VARS = ['log_sales', 'foreign_owned_dummy', 'exporter_dummy', 'sector_broad']


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def norm_key(label):
    """Matching key for country_survey_label.

    Repairs UTF-8 text that was read as latin-1 (e.g. 'CÃ´te d'Ivoire2023'),
    strips accents, case, spaces and punctuation, so that 'Viet Nam2019',
    'Vietnam2019' and 'Vietnam 2019' all give the same key. The survey year is
    kept in the key, so a label from a different survey wave does not match.
    """
    if label is None or (isinstance(label, float) and np.isnan(label)):
        return None
    s = str(label)
    try:
        s = s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]', '', s.lower())


def _check_unique_keys(keys, source):
    dup = pd.Series(keys).dropna()
    dup = dup[dup.duplicated(keep=False)]
    if len(dup):
        raise SystemExit(f'{source}: normalised labels collide: {sorted(set(dup))[:10]}')


def load_stage_table(data_dir):
    path = Path(data_dir) / STAGE_FILE
    if not path.exists():
        raise SystemExit(f'Missing {path}')
    st = pd.read_csv(path, dtype={'country_survey_label': str})
    st['key'] = st['country_survey_label'].map(norm_key)
    _check_unique_keys(st['key'], STAGE_FILE)
    st['stage_ordinal'] = pd.to_numeric(st['stage_ordinal'], errors='coerce')
    st['stage_ordinal_conservative'] = pd.to_numeric(st['stage_ordinal_conservative'], errors='coerce')
    return st.set_index('key')


def attach_stage(df, data_dir, verbose=True):
    """Add stage columns to a firm-level frame with sbfn_member and country_survey_label.

    stage_ordinal / stage_ordinal_conservative: stage for members, NaN otherwise.
    stage / stage_cons: 0 for confirmed non-members (sbfn_member == 0); NaN for members
    with a blank stage and for firms whose sbfn_member is missing.
    stage_row_found: True if the economy has a row in the stage file.
    Members whose label has no stage-file row, and the reverse mismatch, are printed.
    """
    st = load_stage_table(data_dir)
    df = df.copy()
    df['_key'] = df['country_survey_label'].map(norm_key)
    member = df['sbfn_member'].eq(1)
    nonmember = df['sbfn_member'].eq(0)
    in_table = df['_key'].isin(st.index)

    if verbose:
        unmatched = df.loc[member & ~in_table, 'country_survey_label'].value_counts()
        print(f'Stage join: {len(unmatched)} SBFN-member labels not found in {STAGE_FILE}'
              + (':' if len(unmatched) else '.'))
        for lab, n in unmatched.items():
            print(f'    NO STAGE ROW for member: {lab!r} ({n} firms)')
        flagged = sorted(df.loc[nonmember & in_table, 'country_survey_label'].unique())
        if flagged:
            print(f'Stage join: economies listed in {STAGE_FILE} but coded sbfn_member=0 in the firm data '
                  f'(treated as non-members): {flagged}')
        no_flag = df.loc[df['sbfn_member'].isna(), 'country_survey_label'].nunique()
        if no_flag:
            print(f'Stage join: {int(df["sbfn_member"].isna().sum()):,} firms have missing sbfn_member '
                  f'(stage left missing) across {no_flag} economies')
        absent_from_data = sorted(set(st.index) - set(df['_key'].unique()))
        if absent_from_data:
            print(f'Stage join: {len(absent_from_data)} stage-file economies have no firms in the data.')

    df['stage_row_found'] = in_table
    df['stage_ordinal'] = df['_key'].map(st['stage_ordinal']).where(member)
    df['stage_ordinal_conservative'] = df['_key'].map(st['stage_ordinal_conservative']).where(member)
    df['stage'] = df['stage_ordinal'].where(member, 0.0).where(member | nonmember)
    df['stage_cons'] = df['stage_ordinal_conservative'].where(member, 0.0).where(member | nonmember)
    df = df.drop(columns='_key')
    return df


def stage_groups(df, stage_col='stage'):
    """Preparation (1-2), Developing (3), Advancing (4), Consolidating (5); non-members are the reference."""
    s = df[stage_col]
    if (s == 6).any():
        print('NOTE: stage 6 (mainstreaming) present; folded into the Consolidating group.')
    known = s.notna()
    df['grp_prep'] = s.isin([1, 2]).astype(float).where(known)
    df['grp_dev'] = s.eq(3).astype(float).where(known)
    df['grp_adv'] = s.eq(4).astype(float).where(known)
    df['grp_cons'] = s.isin([5, 6]).astype(float).where(known)
    return df


def prepare_categories(df, cols):
    """Convert string/object columns in cols to categorical, dropping unused levels."""
    df = df.copy()
    for c in cols:
        if c in df.columns and not pd.api.types.is_numeric_dtype(df[c]):
            df[c] = df[c].astype('category').cat.remove_unused_categories()
    return df


REPO = Path(__file__).resolve().parents[1]
SYNTHETIC_MARKER = 'SYNTHETIC_DATA_README.txt'


def guard_synthetic(data_dir, *out_paths):
    """Refuse to write inside the repository when the input folder is synthetic test data."""
    if not (Path(data_dir) / SYNTHETIC_MARKER).exists():
        return
    for p in out_paths:
        target = Path(p).resolve()
        if target == REPO or REPO in target.parents:
            raise SystemExit(f'REFUSED: {data_dir} is synthetic test data (marker {SYNTHETIC_MARKER}); '
                             f'will not write {target} inside the repository.')


def fit_logit(name, formula, data, required, cluster=CLUSTER, maxiter=200):
    """Fit a clustered logit. Returns (result, used_data), or (None, None) with a SKIP message.

    Economies whose outcome does not vary are dropped (printed) only when the formula has the
    country fixed effect C(cluster): they carry no information there and make the fixed-effect
    logit fail to converge. Models without the country FE keep all economies.
    """
    missing = [c for c in required if c not in data.columns]
    if missing:
        print(f'[SKIP] {name}: column(s) not in data: {missing}')
        return None, None
    d = data.dropna(subset=required).copy()
    outcome = formula.split('~')[0].strip()
    if f'C({cluster})' in formula:
        spread = d.groupby(cluster, observed=True)[outcome].agg(['min', 'max'])
        const = sorted(spread.index[spread['min'] == spread['max']].astype(str))
        if const:
            print(f'[{name}] dropping {len(const)} economies with no variation in {outcome}: {const}')
            d = d[~d[cluster].astype(str).isin(const)]
    d = prepare_categories(d, required)
    if len(d) == 0:
        print(f'[SKIP] {name}: no complete cases')
        return None, None
    if d[outcome].nunique() < 2:
        print(f'[SKIP] {name}: outcome {outcome} has no variation')
        return None, None
    if d[cluster].nunique() < 2:
        print(f'[SKIP] {name}: fewer than two clusters')
        return None, None
    try:
        res = smf.logit(formula, data=d).fit(
            disp=0, maxiter=maxiter,
            cov_type='cluster', cov_kwds={'groups': pd.factorize(d[cluster])[0]})
    except Exception as e:  # singular design, separation, etc.
        print(f'[SKIP] {name}: {type(e).__name__}: {e}')
        return None, None
    if not res.mle_retvals.get('converged', True):
        print(f'WARNING: {name} did not converge (maxiter={maxiter})')
    return res, d


def tidy_rows(model, res, d, keep, cluster=CLUSTER):
    """Focal coefficients as tidy rows; keep(term) selects terms."""
    n_obs, n_c = int(res.nobs), d[cluster].nunique()
    rows = []
    for term in res.params.index:
        if term == 'Intercept' or term.startswith('C(') or not keep(term):
            continue
        rows.append({'model': model, 'term': term, 'coef': float(res.params[term]),
                     'se': float(res.bse[term]), 'p': float(res.pvalues[term]),
                     'n_obs': n_obs, 'n_countries': n_c})
    return rows


def report(rows, title):
    print(f'\n--- {title} ---')
    if not rows:
        print('(no focal coefficients)')
        return
    t = pd.DataFrame(rows)
    with pd.option_context('display.width', 200, 'display.max_columns', None,
                           'display.float_format', '{:.4f}'.format):
        print(t.to_string(index=False))


def write_focal(rows, out_dir, filename):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    pd.DataFrame(rows, columns=['model', 'term', 'coef', 'se', 'p', 'n_obs', 'n_countries']).to_csv(
        path, index=False)
    print(f'\nWrote {path}')


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------
def load_global(data_dir):
    path = Path(data_dir) / 'processed' / GLOBAL_FILE
    if not path.exists():
        raise SystemExit(f'Missing {path}; build it with src/merge_global.py')
    df = pd.read_parquet(path)
    df['sbfn_member'] = pd.to_numeric(df['sbfn_member'], errors='coerce')
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--out-dir', default='data/processed')
    args = ap.parse_args()
    guard_synthetic(args.data_dir, args.out_dir)

    df = load_global(args.data_dir)
    print(f'Global firm rows loaded: {len(df):,}; countries: {df[CLUSTER].nunique()}')
    df = attach_stage(df, args.data_dir)
    df = stage_groups(df, 'stage')

    base_req = ['co2_monitor', 'fin_has_credit_line', 'sbfn_member', CLUSTER] + CONTROL_VARS
    members = df['sbfn_member'].eq(1)

    def report_drop(mask, label):
        print(f'{label}: {mask.sum():,} firms, {df.loc[mask, CLUSTER].nunique()} economies'
              + (f': {sorted(df.loc[mask, CLUSTER].unique())}' if mask.any() else ''))

    # Members dropped from S1, S2 (and S4 uses the same stage non-missing rule)
    no_row = members & ~df['stage_row_found']
    blank = members & df['stage_row_found'] & df['stage'].isna()
    report_drop(no_row, 'SBFN members with no row in the stage file, dropped (S1, S2)')
    report_drop(blank, 'SBFN members with a blank stage value, dropped (S1, S2)')
    d_main = df[~(members & df['stage'].isna())].copy()

    blank_c = members & df['stage_row_found'] & df['stage_cons'].isna()
    report_drop(blank_c, 'SBFN members with a blank conservative stage, dropped (S3)')
    d_cons = df[~(members & df['stage_cons'].isna())].copy()

    rows = []
    cfe = f'{CONTROLS} + C({CLUSTER})'

    # S1
    f1 = f'co2_monitor ~ fin_has_credit_line + fin_has_credit_line:stage + {cfe}'
    res, d = fit_logit('S1', f1, d_main, base_req + ['stage'])
    if res is not None:
        rows += tidy_rows('S1_stage_continuous_cfe', res, d, lambda t: 'fin_has_credit_line' in t)

    # S2
    f2 = ('co2_monitor ~ fin_has_credit_line + fin_has_credit_line:grp_prep + fin_has_credit_line:grp_dev '
          f'+ fin_has_credit_line:grp_adv + fin_has_credit_line:grp_cons + {cfe}')
    res, d = fit_logit('S2', f2, d_main, base_req + ['grp_prep', 'grp_dev', 'grp_adv', 'grp_cons'])
    if res is not None:
        rows += tidy_rows('S2_stage_groups_cfe', res, d, lambda t: 'fin_has_credit_line' in t)

    # S3
    f3 = f'co2_monitor ~ fin_has_credit_line + fin_has_credit_line:stage_cons + {cfe}'
    res, d = fit_logit('S3', f3, d_cons, base_req + ['stage_cons'])
    if res is not None:
        rows += tidy_rows('S3_stage_conservative_cfe', res, d, lambda t: 'fin_has_credit_line' in t)

    # S4: members only
    d_members = df[members & df['stage_ordinal'].notna()].copy()
    f4 = f'co2_monitor ~ fin_has_credit_line + fin_has_credit_line:stage_ordinal + {cfe}'
    res, d = fit_logit('S4', f4, d_members, base_req + ['stage_ordinal'])
    if res is not None:
        rows += tidy_rows('S4_members_only_stage_ordinal_cfe', res, d, lambda t: 'fin_has_credit_line' in t)

    report(rows, 'Focal coefficients (credit terms)')
    write_focal(rows, args.out_dir, 'sbfn_stage_focal.csv')
    return 0


if __name__ == '__main__':
    sys.exit(main())
