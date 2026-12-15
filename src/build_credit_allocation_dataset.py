"""
Build the manufacturing credit-allocation datasets from the standardized core file.

Two outputs, both manufacturing firms only (ISIC Rev. 3.1 divisions 15-37 via a4a):

  <out-dir>/credit_allocation_global.parquet
      Green-module sample: manufacturing firms in analysis_global.parquet, with its
      controls and sbfn_member. Used by C1-C5 (unchanged).

  <out-dir>/credit_allocation_all_waves.parquet
      All country-years in the core file (about 471 economy-surveys, 2006-2026). Controls
      are built from the core file as in src/build_global_dataset.py. Adds the ISO3 code,
      the SBFN join year from the treatment panel, sbfn_active (join_year < survey_year,
      strictly before) and event_time = survey_year - join_year. Used by D1-D5.

Country mapping (name parsed from the core label; then matched in this order):
  1. data/global_country_iso_mapping.csv (country_name)
  2. data/macro_country_treatment_panel.csv (name)
  3. MANUAL_OVERRIDES below (known WBES spellings)
  4. otherwise unmatched: printed, and left blank (not guessed).
The mapping is written to <data-dir>/core_country_iso_mapping.csv.

Usage (from the repository root):
    python src/build_credit_allocation_dataset.py
    python src/build_credit_allocation_dataset.py --data-dir data --out-dir data/processed \
        --core-dta raw_data/cross_economy/standardized_core/New_Comprehensive_July_28_2026.dta
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.io.stata import StataReader

DEFAULT_CORE = ('raw_data/cross_economy/standardized_core/'
                'New_Comprehensive_July_28_2026.dta')

REQUIRED_CORE = ['country', 'idstd', 'a4a', 'k8', 'k16']
# Controls copied from the core file (as in src/build_global_dataset.py).
CONTROL_CORE = ['a14y', 'b2b', 'd2', 'd3b', 'd3c']
# Optional loan variables. k17 = main reason for not applying; k18-k21 are
# loan-outcome candidates whose codes are unverified (see check_wbes_variables.py).
OPTIONAL_LOAN = ['k17', 'k18', 'k19', 'k20', 'k20a', 'k20b', 'k21']
ANALYSIS_GLOBAL_CONTROLS = ['sbfn_member', 'log_sales', 'foreign_owned_dummy',
                            'exporter_dummy', 'sector_broad']

# WBES spellings not matched by the two mapping files. Keys are name_key() values.
# Every ISO3 is checked against the treatment panel at run time; nothing else is guessed.
MANUAL_OVERRIDES = {
    'kyrgyzrepublic': 'KGZ', 'kyrgyzrepublic_typo': 'KGZ',
    'turkiye': 'TUR', 'cotedivoire': 'CIV', 'laopdr': 'LAO', 'laos': 'LAO',
    'korearepublic': 'KOR', 'korearep': 'KOR', 'slovakrepublic': 'SVK',
    'syrianarabrepublic': 'SYR', 'russianfederation': 'RUS', 'eswatini': 'SWZ',
    'swaziland': 'SWZ', 'micronesia': 'FSM', 'federalrepublicofsomalia': 'SOM',
    'taiwanchina': 'TWN', 'stlucia': 'LCA', 'stvincentandthegrenadines': 'VCT',
    'stkittsandnevis': 'KNA', 'bahamas': 'BHS', 'venezuela': 'VEN', 'iran': 'IRN',
    'timorleste': 'TLS', 'westbankandgaza': 'PSE', 'saotomeandprincipe': 'STP',
    'czechrepublic': 'CZE', 'myanmar': 'MMR', 'drc': 'COD', 'congodemrep': 'COD',
    'congorep': 'COG', 'hongkong': 'HKG', 'macau': 'MAC', 'vietnam': 'VNM',
}


def fix_label(s):
    """Repair UTF-8 that was read as latin-1 (e.g. 'CÃ´te d'Ivoire2023')."""
    if not isinstance(s, str):
        return s
    try:
        return s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def name_key(name):
    """Matching key for country names: accents, case, punctuation, spaces and 'and'/'&' ignored."""
    s = unicodedata.normalize('NFKD', fix_label(str(name))).encode('ascii', 'ignore').decode('ascii').lower()
    s = s.replace('&', ' and ')
    words = [w for w in re.sub(r'[^a-z0-9 ]', ' ', s).split() if w != 'and']
    return ''.join(words)


LABEL_RE = re.compile(r'^(.*?)\s*(\d{4})$')


def parse_label(label):
    """'Albania2025' -> ('Albania', 2025). Returns (name, None) if no 4-digit year suffix."""
    s = fix_label(str(label)).strip()
    m = LABEL_RE.match(s)
    if not m:
        return s, None
    return m.group(1).strip(), int(m.group(2))


def recode_yn(s):
    """WBES yes/no: 1 = yes, 2 = no, negative codes = missing."""
    return s.map({1: 1.0, 2: 0.0})


def nonneg(s):
    """WBES negative codes are missing values."""
    return s.where(s >= 0)


def isic_division(code):
    """ISIC Rev. 3.1 two-digit division from a 2- or 4-digit code; NaN otherwise."""
    code = pd.to_numeric(code, errors='coerce')
    div = pd.Series(np.nan, index=code.index)
    two = code.between(10, 99)
    four = code.between(1000, 9999)
    div[two] = code[two]
    div[four] = np.floor(code[four] / 100)
    return div


def read_core_header(path):
    with StataReader(str(path)) as reader:
        return list(reader.variable_labels().keys())


def build_iso_mapping(labels, data_dir):
    """Return (mapping DataFrame with country_name, iso3, match_method) for parsed names."""
    gmap = pd.read_csv(data_dir / 'global_country_iso_mapping.csv')
    panel = pd.read_csv(data_dir / 'macro_country_treatment_panel.csv')
    global_key = {name_key(n): i for n, i in zip(gmap['country_name'], gmap['iso3'])}
    panel_key = {name_key(n): i for n, i in zip(panel['name'], panel['iso3'])}
    panel_isos = set(panel['iso3'])
    for k, iso in MANUAL_OVERRIDES.items():
        if iso not in panel_isos:
            print(f'WARNING: manual override {k!r} -> {iso} is not an ISO3 in the treatment panel; ignored.')

    names = sorted({parse_label(l)[0] for l in labels})
    rows = []
    for name in names:
        k = name_key(name)
        if k in global_key:
            rows.append((name, global_key[k], 'global_mapping'))
        elif k in panel_key:
            rows.append((name, panel_key[k], 'treatment_panel'))
        elif k in MANUAL_OVERRIDES and MANUAL_OVERRIDES[k] in panel_isos:
            rows.append((name, MANUAL_OVERRIDES[k], 'manual_override'))
        else:
            rows.append((name, np.nan, 'unmatched'))
    mapping = pd.DataFrame(rows, columns=['country_name', 'iso3', 'match_method'])
    unmatched = mapping[mapping['match_method'] == 'unmatched']['country_name'].tolist()
    print(f'\nCountry names: {len(mapping)}; matched {int(mapping["iso3"].notna().sum())}; '
          f'unmatched {len(unmatched)}')
    for n in unmatched:
        print(f'    UNMATCHED country name: {n!r}')
    return mapping, panel


def build_restricted(mfg, data_dir):
    """Green-module subset: left join to analysis_global, which supplies controls and sbfn_member."""
    ag_path = data_dir / 'processed' / 'analysis_global.parquet'
    if not ag_path.exists():
        sys.exit(f'Missing {ag_path}; run src/merge_global.py first.')
    ag = pd.read_parquet(ag_path)
    ag_cols = [c for c in ANALYSIS_GLOBAL_CONTROLS if c in ag.columns]
    absent = [c for c in ANALYSIS_GLOBAL_CONTROLS if c not in ag.columns]
    print('\n[restricted] analysis_global controls present:', ag_cols)
    if absent:
        print('[restricted] analysis_global controls absent (will be NaN):', absent)
    ag = ag[['firm_id', 'country_survey_label'] + ag_cols].copy()
    ag['firm_id'] = pd.to_numeric(ag['firm_id'], errors='coerce')
    ag_dup = ag.duplicated(subset=['firm_id', 'country_survey_label'], keep='first')
    if ag_dup.any():
        print(f'[restricted] analysis_global has {ag_dup.sum():,} duplicate firm keys; keeping first.')
        ag = ag[~ag_dup]

    base = mfg.copy()
    base['firm_id'] = pd.to_numeric(base['firm_id'], errors='coerce')
    n_before = len(base)
    merged = base.merge(ag, on=['firm_id', 'country_survey_label'], how='left', validate='one_to_one',
                        indicator=True)
    n_matched = (merged['_merge'] == 'both').sum()
    print(f'[restricted] matched to analysis_global: {n_matched:,} of {n_before:,} manufacturing firms '
          f'({n_matched / n_before:.1%})')
    merged = merged.drop(columns='_merge')
    keep = [c for c in merged.columns if c not in ('a14y_raw',)]
    return merged[keep].reset_index(drop=True)


def build_all_waves(mfg, mapping, panel):
    """All country-years: ISO3, treatment timing, survey year. Works on the label column only."""
    parsed = mfg['country_survey_label'].map(parse_label)
    key = dict(zip(mapping['country_name'], mapping['iso3']))
    method = dict(zip(mapping['country_name'], mapping['match_method']))

    out = mfg.copy()
    out['country_name'] = parsed.map(lambda t: t[0])
    label_year = parsed.map(lambda t: t[1]).astype('float')
    out['iso3'] = out['country_name'].map(key)
    out['match_method'] = out['country_name'].map(method)

    a14y = pd.to_numeric(out['a14y_raw'], errors='coerce') if 'a14y_raw' in out else pd.Series(np.nan, index=out.index)
    valid_a14y = a14y.between(1990, 2030)
    n_fallback = int((~valid_a14y & label_year.notna()).sum())
    print(f'\n[all waves] survey year from a14y; {n_fallback:,} firm-rows fall back to the label year')
    out['survey_year'] = np.where(valid_a14y, a14y, label_year).astype('float')
    disagree = valid_a14y & label_year.notna() & (a14y != label_year)
    if disagree.any():
        print(f'[all waves] NOTE: {int(disagree.sum()):,} firm-rows have a14y different from the label year')

    no_iso = out['iso3'].isna()
    print(f'[all waves] firm-rows without an ISO3 (dropped from D models): {int(no_iso.sum()):,} across '
          f'{out.loc[no_iso, "country_name"].nunique()} names')

    jy = panel.set_index('iso3')['join_year']
    out['join_year'] = out['iso3'].map(jy).astype('float')
    out['sbfn_active'] = (out['join_year'] < out['survey_year']).astype(float)
    out.loc[out['join_year'].isna(), 'sbfn_active'] = 0.0
    out.loc[no_iso, 'sbfn_active'] = np.nan
    out['event_time'] = out['survey_year'] - out['join_year']
    surveys = out.drop_duplicates('country_survey_label')
    print(f'[all waves] economy-surveys: {len(surveys)}; with sbfn_active=1: '
          f'{int((surveys["sbfn_active"] == 1).sum())}; firm-rows with sbfn_active=1: '
          f'{int((out["sbfn_active"] == 1).sum()):,}')

    return out.drop(columns=['a14y_raw', 'match_method'], errors='ignore')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data',
                    help='Folder with dirty_industry_isic.csv, the two mapping files, processed/analysis_global.parquet')
    ap.add_argument('--out-dir', default='data/processed', help='Where to write the output parquet files')
    ap.add_argument('--core-dta', default=DEFAULT_CORE, help='Standardized core WBES .dta file')
    args = ap.parse_args()

    data_dir, out_dir, core_path = Path(args.data_dir), Path(args.out_dir), Path(args.core_dta)
    if not core_path.exists():
        sys.exit(f'Core file not found: {core_path}. Run src/check_wbes_variables.py for details.')

    varnames = read_core_header(core_path)
    missing = [v for v in REQUIRED_CORE if v not in varnames]
    if missing:
        sys.exit(f'Core file is missing required variable(s): {missing}')
    optional = [v for v in CONTROL_CORE + OPTIONAL_LOAN if v in varnames]
    absent = [v for v in CONTROL_CORE + OPTIONAL_LOAN if v not in varnames]
    print('Optional core variables present:', optional or 'none')
    print('Optional core variables absent :', absent or 'none')

    core = pd.read_stata(core_path, columns=REQUIRED_CORE + optional, convert_categoricals=False)
    print(f'Core rows read: {len(core):,}; country-surveys: {core["country"].nunique()}')

    # --- ISIC sector and manufacturing filter ---
    a4a_num = pd.to_numeric(core['a4a'], errors='coerce')
    mfg = pd.DataFrame({'country_survey_label': core['country'].map(fix_label),
                        'firm_id': core['idstd'].values, '_ci': np.arange(len(core))})
    mfg['isic_raw'] = nonneg(a4a_num)
    mfg['isic_2digit'] = isic_division(core['a4a'])
    n_bad = int(mfg['isic_2digit'].isna().sum())
    if n_bad:
        print(f'WARNING: {n_bad:,} core rows have a4a missing or not a 2- or 4-digit ISIC code; dropped.')
    print('a4a: 4-digit codes in 1000-9999 =', int(a4a_num.between(1000, 9999).sum()),
          '| 2-digit codes in 10-99 =', int(a4a_num.between(10, 99).sum()),
          '(check these are ISIC Rev. 3.1, not Rev. 4)')
    mfg = mfg[mfg['isic_2digit'].between(15, 37)].copy()
    mfg['isic_2digit'] = mfg['isic_2digit'].astype('int64')
    print(f'Manufacturing firm-rows (ISIC 15-37): {len(mfg):,}')
    print('Division counts:', mfg['isic_2digit'].value_counts().sort_index().to_dict())

    # --- Dirty-industry flags ---
    dirty = pd.read_csv(data_dir / 'dirty_industry_isic.csv')
    mfg = mfg.merge(dirty[['isic_2digit', 'dirty_mw', 'dirty_mw_plus_petroleum']],
                    on='isic_2digit', how='left', validate='many_to_one')

    # --- Finance outcomes ---
    mfg['fin_has_credit_line'] = recode_yn(core['k8']).to_numpy()[mfg['_ci']]
    mfg['fin_applied_loan'] = recode_yn(core['k16']).to_numpy()[mfg['_ci']]
    if 'k17' in optional:
        mfg['fin_reason_no_apply'] = nonneg(core['k17']).to_numpy()[mfg['_ci']]
    for code in [v for v in optional if v in OPTIONAL_LOAN and v != 'k17']:
        vals = set(float(v) for v in nonneg(core[code]).dropna().unique())
        if vals and vals <= {1.0, 2.0}:
            mfg[f'fin_loan_outcome_{code}'] = recode_yn(core[code]).to_numpy()[mfg['_ci']]
            print(f'{code}: binary 1/2 coding, recoded to 1/0 as fin_loan_outcome_{code}')
        else:
            mfg[f'fin_loan_outcome_{code}'] = nonneg(core[code]).to_numpy()[mfg['_ci']]
            print(f'{code}: not 1/2 coded (values {sorted(vals)[:10]}), kept raw as '
                  f'fin_loan_outcome_{code}; check its label before use')

    if 'a14y' in core:
        mfg['a14y_raw'] = core['a14y'].to_numpy()[mfg['_ci']]
    mfg = build_controls_into(mfg, core)

    dup = mfg.duplicated(subset=['firm_id', 'country_survey_label'], keep=False)
    if dup.any():
        print(f'WARNING: {int(dup.sum()):,} rows share a firm_id and country key; keeping first occurrence.')
        mfg = mfg.drop_duplicates(subset=['firm_id', 'country_survey_label'], keep='first')
    mfg = mfg.drop(columns='_ci').reset_index(drop=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- Restricted (green-module) output, unchanged definition ---
    controls_now = [c for c in ['log_sales', 'foreign_owned_dummy', 'exporter_dummy'] if c in mfg.columns]
    restricted = build_restricted(mfg.drop(columns=controls_now + ['pct_foreign_owned', 'a14y_raw'],
                                           errors='ignore'), data_dir)
    restricted_path = out_dir / 'credit_allocation_global.parquet'
    restricted.to_parquet(restricted_path, index=False)
    print(f'Saved {restricted_path} with shape {restricted.shape}')

    # --- All-waves output ---
    mapping, panel = build_iso_mapping(mfg['country_survey_label'].unique(), data_dir)
    mapping.to_csv(data_dir / 'core_country_iso_mapping.csv', index=False)
    print(f'Wrote {data_dir / "core_country_iso_mapping.csv"}')
    allw = build_all_waves(mfg, mapping, panel)
    allw_path = out_dir / 'credit_allocation_all_waves.parquet'
    allw.to_parquet(allw_path, index=False)
    print(f'Saved {allw_path} with shape {allw.shape}')
    print('Credit line rate:', round(allw['fin_has_credit_line'].mean(), 3),
          '| dirty_mw share:', round(allw['dirty_mw'].mean(), 3))
    return 0


def build_controls_into(mfg, core):
    """Attach core-file controls (aligned on the original core index)."""
    raw = core.iloc[mfg['_ci'].to_numpy()].reset_index(drop=True)
    b2b = nonneg(raw['b2b']) if 'b2b' in raw else pd.Series(np.nan, index=raw.index)
    mfg['pct_foreign_owned'] = b2b.to_numpy()
    mfg['foreign_owned_dummy'] = (b2b > 0).astype(float).where(b2b.notna()).to_numpy()
    if 'd3b' in raw and 'd3c' in raw:
        ei = raw['d3b'].where(raw['d3b'] >= 0)
        ed = raw['d3c'].where(raw['d3c'] >= 0)
        share = (ei.fillna(0) + ed.fillna(0)).where(ei.notna() | ed.notna())
        mfg['exporter_dummy'] = (share > 0).astype(float).where(share.notna()).to_numpy()
    else:
        mfg['exporter_dummy'] = np.nan
    if 'd2' in raw:
        mfg['log_sales'] = np.log(raw['d2'].where(raw['d2'] > 0)).to_numpy()
    else:
        mfg['log_sales'] = np.nan
    return mfg


if __name__ == '__main__':
    sys.exit(main())
