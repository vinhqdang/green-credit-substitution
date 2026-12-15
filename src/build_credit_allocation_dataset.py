"""
Build the manufacturing credit-allocation datasets from the standardized core file.

Outputs (both manufacturing firms only, ISIC division per survey revision):

  <out-dir>/credit_allocation_global.parquet
      Green-module sample: manufacturing firms in analysis_global.parquet (joined on
      firm_id and the normalised label key), with its controls and sbfn_member. Used by C1-C5.

  <out-dir>/isic_revision_by_survey.csv
      ISIC revision, reason and firm counts for every survey in the core file.

  <out-dir>/credit_allocation_all_waves.parquet
      Every country-survey in the core file. Controls from the core file (as in
      src/build_global_dataset.py). Adds ISO3, the SBFN join year from the treatment panel,
      sbfn_active (join_year < survey_year, strict ex-ante rule) and event_time.
      Used by D1-D5.

Rules:
  * ISIC revision is detected per survey by counting firms in revision-specific divisions
    (REV4_ONLY, REV31_ONLY). Majority rule with a 90% share and at most 5 minority firms; otherwise
    unknown. Unknown surveys are excluded from the dirty analyses (listed with their division
    histogram; written to isic_revision_by_survey.csv). Manufacturing = 15-37 (Rev. 3.1) or 10-33 (Rev. 4).
  * Survey year: the mode of the valid a14y values within the survey; the label year if
    a14y is missing. Surveys whose a14y spans more than one year are listed.
  * Country names come from the survey label. They are matched to ISO3 in order:
    global_country_iso_mapping.csv, treatment panel name, MANUAL_OVERRIDES. Any name
    still unmatched STOPS the build (exit 2) unless --allow-unmatched is given, which writes
    the list to <data-dir>/core_unmatched_names.txt and continues.
  * Survey labels are joined across files on label_key (normalised), never on the raw label.
    firm_id is kept as a string.
  * Refuses to write inside the repository when --data-dir is synthetic test data.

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

REPO = Path(__file__).resolve().parents[1]
SYNTHETIC_MARKER = 'SYNTHETIC_DATA_README.txt'
DEFAULT_CORE = ('raw_data/cross_economy/standardized_core/'
                'New_Comprehensive_July_28_2026.dta')

REQUIRED_CORE = ['country', 'idstd', 'a4a', 'k8', 'k16']
CONTROL_CORE = ['a14y', 'b2b', 'd2', 'd3b', 'd3c']
OPTIONAL_LOAN = ['k17', 'k18', 'k19', 'k20', 'k20a', 'k20b', 'k21']
ANALYSIS_GLOBAL_CONTROLS = ['sbfn_member', 'log_sales', 'foreign_owned_dummy',
                            'exporter_dummy', 'sector_broad']
MANUF_RANGE = {'3.1': (15, 37), '4': (10, 33)}

# Country names not matched by the two mapping files. Keys are name_key() values.
# Each ISO3 must exist in the treatment panel (checked at run time).
MANUAL_OVERRIDES = {
    # Turkey / Turkiye
    'turkey': 'TUR', 'turkiye': 'TUR',
    # North Macedonia (older spellings)
    'macedonia': 'MKD', 'fyrmacedonia': 'MKD', 'macedoniafyr': 'MKD', 'northmacedonia': 'MKD',
    'kyrgyzstan': 'KGZ', 'kyrgyzrepublic': 'KGZ',
    # Gambia
    'gambia': 'GMB', 'thegambia': 'GMB', 'gambiathe': 'GMB',
    # Egypt, Iran, Yemen, Russia, DRC/Congo
    'egypt': 'EGY', 'egyptarabrep': 'EGY', 'russia': 'RUS', 'russianfederation': 'RUS',
    'yemen': 'YEM', 'yemenrep': 'YEM', 'iran': 'IRN', 'iranislamicrep': 'IRN',
    'congodemrep': 'COD', 'drc': 'COD', 'congodemocraticrepublic': 'COD',
    'congorep': 'COG',
    # Cote d'Ivoire (all accent / apostrophe variants reduce to the same key)
    'cotedivoire': 'CIV',
    'laopdr': 'LAO', 'laos': 'LAO',
    # Vietnam / Viet Nam
    'vietnam': 'VNM',
    'korearep': 'KOR', 'korearepublic': 'KOR',
    'syrianarabrep': 'SYR', 'syrianarabrepublic': 'SYR',
    'slovakrepublic': 'SVK', 'czechrepublic': 'CZE',
    # Bosnia and Herzegovina variants
    'bosniaherzegovina': 'BIH', 'bosniaandherzegovina': 'BIH', 'bosniaherzegovinabih': 'BIH',
    'micronesia': 'FSM', 'micronesiafedsts': 'FSM', 'micronesiafederatedstates': 'FSM',
    'stkittsandnevis': 'KNA', 'stkittsnevis': 'KNA',
    'stlucia': 'LCA', 'saintlucia': 'LCA',
    'stvincentandthegrenadines': 'VCT', 'stvincentgrenadines': 'VCT',
    'saintvincentandthegrenadines': 'VCT',
    'kosovo': 'XKX',
    'westbankandgaza': 'PSE', 'westbankgaza': 'PSE',
    # other known WBES spellings
    'eswatini': 'SWZ', 'swaziland': 'SWZ', 'federalrepublicofsomalia': 'SOM',
    'bahamas': 'BHS', 'bahamasthe': 'BHS',
    'venezuela': 'VEN', 'venezuelarb': 'VEN', 'timorleste': 'TLS',
    'saotomeandprincipe': 'STP', 'myanmar': 'MMR', 'hongkong': 'HKG',
    'macau': 'MAC', 'macao': 'MAC',
}


# Economies that WBES surveys but that are not in the treatment panel (the panel covers World
# Bank member economies only). They are treated as never-members: they match, get no join_year,
# and so sbfn_active = 0. TWN is not a World Bank member economy and is not on the SBFN roster
# in data/sbfn_roster.csv (checked). Nothing else is added here: other unmatched names stop the build.
NON_PANEL_NEVER_MEMBERS = {
    'taiwanchina': 'TWN', 'taiwan': 'TWN', 'chinesetaipei': 'TWN',
}


def fix_label(s):
    """Repair UTF-8 that was read as latin-1 (e.g. 'CÃ´te d'Ivoire2023')."""
    if not isinstance(s, str):
        return s
    try:
        return s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def norm_key(label):
    """Label join key, identical to analysis_sbfn_stage.norm_key (mojibake, accents, case, punctuation)."""
    if label is None or (isinstance(label, float) and np.isnan(label)):
        return None
    s = unicodedata.normalize('NFKD', fix_label(str(label))).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]', '', s.lower())


def firm_key(values):
    """firm_id as a string; integral floats are written without the decimal part. Never numeric."""
    def one(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return None
        if isinstance(v, (float, np.floating)) and float(v).is_integer():
            return str(int(v))
        return str(v).strip()
    return pd.Series([one(v) for v in values], index=getattr(values, 'index', None), dtype='object')


def name_key(name):
    """Country-name key: accents, case, punctuation, spaces and 'and'/'&' ignored."""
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
    """ISIC two-digit division from a 2- or 4-digit code; NaN otherwise."""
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


def guard_synthetic(data_dir, *paths):
    """Refuse to write inside the repository when the input is synthetic test data."""
    if not (Path(data_dir) / SYNTHETIC_MARKER).exists():
        return
    for p in paths:
        target = Path(p).resolve()
        if target == REPO or REPO in target.parents:
            sys.exit(f'REFUSED: {data_dir} is synthetic test data; will not write {target} inside the repository.')


# Diagnostic 2-digit divisions: within the WBES sampling universe (manufacturing, construction,
# trade, hotels and restaurants, transport, ICT), each occurs in only one ISIC revision.
# Rev. 4 only: food etc. 10-14 (mining under Rev. 3.1, outside the universe), construction 41-43,
# trade 46-47, transport 49 and 53, restaurants 56, publishing and film 58-59, travel 79.
# Rev. 3.1 only: manufacturing 34-37, telecom 64, computing 72.
# Ambiguous and not used: 15-33, 45, 50-52, 55, 60-63.
REV4_ONLY = {10, 11, 12, 13, 14, 41, 42, 43, 46, 47, 49, 53, 56, 58, 59, 79}
REV31_ONLY = {34, 35, 36, 37, 64, 72}


def survey_revisions(labels, div):
    """Detect the ISIC revision of each survey from the counts of diagnostic divisions.

    Returns (rev, table): rev maps survey label -> '4' / '3.1' / 'unknown'; table has one row per
    survey with its reason, firm count and diagnostic counts.
    """
    tmp = pd.DataFrame({'lab': np.asarray(labels), 'div': np.asarray(div, dtype=float)})
    rev, hist, rows = {}, {}, []
    for lab, g in tmp.groupby('lab', sort=False):
        d = g['div'].dropna()
        n = len(d)
        n4 = int(d.astype(int).isin(REV4_ONLY).sum())
        n31 = int(d.astype(int).isin(REV31_ONLY).sum())
        tot = n4 + n31
        if n4 > 0 and n31 == 0:
            r, why = '4', 'only rev4 codes'
        elif n31 > 0 and n4 == 0:
            r, why = '3.1', 'only rev3.1 codes'
        elif n4 > 0 and n31 > 0:
            if n4 >= 0.9 * tot and n31 <= 5:
                r, why = '4', f'majority 4 (n4={n4}, n31={n31})'
                print(f'WARNING: survey {lab!r} classified as Rev. 4 by majority (n4={n4}, n31={n31})')
            elif n31 >= 0.9 * tot and n4 <= 5:
                r, why = '3.1', f'majority 3.1 (n31={n31}, n4={n4})'
                print(f'WARNING: survey {lab!r} classified as Rev. 3.1 by majority (n4={n4}, n31={n31})')
            else:
                r, why = 'unknown', f'conflicting (n4={n4}, n31={n31})'
        else:
            r, why = 'unknown', 'no diagnostic codes'
        rev[lab] = r
        hist[lab] = d.astype(int).value_counts().sort_index().to_dict()
        rows.append({'country_survey_label': lab, 'isic_revision': r, 'reason': why,
                     'n_firms': n, 'n4_codes': n4, 'n31_codes': n31})
    unknown = [lab for lab in rev if rev[lab] == 'unknown']
    n4_s = sum(1 for v in rev.values() if v == '4')
    n31_s = sum(1 for v in rev.values() if v == '3.1')
    print(f'\nISIC revision by survey: Rev. 3.1 = {n31_s}, Rev. 4 = {n4_s}, unknown = {len(unknown)}')
    if unknown:
        print('Surveys of UNKNOWN ISIC revision (excluded from the dirty analyses), with division histograms:')
        for lab in unknown:
            print(f'    {lab!r}: {hist[lab]}')
    return rev, pd.DataFrame(rows)


def warn_unknown_sbfn(rev_table, mapping, panel):
    """Print unknown-revision surveys whose economy has a join_year (SBFN members)."""
    iso = dict(zip(mapping['country_name'], mapping['iso3']))
    jy = panel.set_index('iso3')['join_year']
    hits = []
    for lab in rev_table.loc[rev_table['isic_revision'].eq('unknown'), 'country_survey_label']:
        iso3 = iso.get(parse_label(lab)[0])
        if isinstance(iso3, str) and iso3 in jy.index and pd.notna(jy[iso3]):
            hits.append((lab, iso3, int(jy[iso3])))
    if hits:
        print(f'WARNING: {len(hits)} unknown-revision survey(s) belong to SBFN economies; their exclusion '
              f'affects switcher identification:')
        for lab, iso3, y in hits:
            print(f'    {lab!r} ({iso3}, join_year {y})')
    return hits


def survey_year_table(labels, a14y):
    """One survey year per survey label: the mode of valid a14y values, else the label year."""
    df = pd.DataFrame({'lab': np.asarray(labels), 'a14y': pd.to_numeric(pd.Series(np.asarray(a14y)), errors='coerce')})
    df.loc[~df['a14y'].between(1990, 2030), 'a14y'] = np.nan
    out, spans, disagree, fallback = {}, [], [], []
    for lab, g in df.groupby('lab', sort=False):
        ly = parse_label(lab)[1]
        vals = g['a14y'].dropna()
        if vals.empty:
            out[lab] = float(ly) if ly is not None else np.nan
            fallback.append(lab)
            continue
        if vals.nunique() > 1:
            spans.append((lab, sorted(int(v) for v in vals.unique())))
        mode = float(vals.mode().iloc[0])
        out[lab] = mode
        if ly is not None and mode != ly:
            disagree.append((lab, int(mode)))
    print(f'\nSurvey year: {len(fallback)} surveys without valid a14y use the label year.')
    if spans:
        print(f'Surveys whose a14y spans several years ({len(spans)}); the mode is used:')
        for lab, vals in spans[:25]:
            print(f'    {lab!r}: {vals}')
    if disagree:
        print(f'Surveys where the a14y mode differs from the label year ({len(disagree)}):')
        for lab, y in disagree[:25]:
            print(f'    {lab!r}: a14y mode {y}')
    return out


def build_iso_mapping(labels, data_dir):
    """Map each parsed country name to ISO3. Returns (mapping, panel, unmatched names)."""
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
        elif k in NON_PANEL_NEVER_MEMBERS:
            rows.append((name, NON_PANEL_NEVER_MEMBERS[k], 'never_member_outside_panel'))
        else:
            rows.append((name, np.nan, 'unmatched'))
    mapping = pd.DataFrame(rows, columns=['country_name', 'iso3', 'match_method'])
    unmatched = mapping.loc[mapping['match_method'] == 'unmatched', 'country_name'].tolist()
    print(f'\nCountry names: {len(mapping)}; matched {int(mapping["iso3"].notna().sum())}; '
          f'unmatched {len(unmatched)}')
    for n in unmatched:
        print(f'    UNMATCHED country name: {n!r}')

    matched = set(mapping['iso3'].dropna())
    idle = panel[panel['join_year'].notna() & ~panel['iso3'].isin(matched)]
    if len(idle):
        print(f'Treatment-panel economies with a join_year but no matched survey ({len(idle)}):')
        for _, r in idle.iterrows():
            print(f'    {r["iso3"]} {r["name"]} (join_year {int(r["join_year"])})')
    return mapping, panel, unmatched


def build_restricted(mfg, data_dir):
    """Green-module subset: left join to analysis_global on firm_id and the label key."""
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
    ag['firm_id'] = firm_key(ag['firm_id'].to_numpy())
    ag['label_key'] = ag['country_survey_label'].map(norm_key)
    ag = ag.drop(columns='country_survey_label')
    dup = ag.duplicated(subset=['firm_id', 'label_key'], keep='first')
    if dup.any():
        print(f'[restricted] analysis_global has {int(dup.sum()):,} duplicate firm keys; keeping first.')
        ag = ag[~dup]

    base = mfg.drop(columns=[c for c in ag_cols if c in mfg.columns], errors='ignore').copy()
    base['firm_id'] = firm_key(base['firm_id'].to_numpy())
    n_before = len(base)
    merged = base.merge(ag, on=['firm_id', 'label_key'], how='left', validate='one_to_one', indicator=True)
    n_matched = int((merged['_merge'] == 'both').sum())
    print(f'[restricted] matched to analysis_global: {n_matched:,} of {n_before:,} manufacturing firms '
          f'({n_matched / n_before:.1%})')
    return merged.drop(columns='_merge').reset_index(drop=True)


def build_all_waves(mfg, mapping, panel, survey_year):
    out = mfg.copy()
    parsed = out['country_survey_label'].map(parse_label)
    key = dict(zip(mapping['country_name'], mapping['iso3']))
    out['country_name'] = parsed.map(lambda t: t[0])
    out['iso3'] = out['country_name'].map(key)
    out['survey_year'] = out['country_survey_label'].map(survey_year).astype('float')

    no_iso = out['iso3'].isna()
    print(f'\n[all waves] firm-rows without an ISO3 (kept, dropped by the D models): {int(no_iso.sum()):,} '
          f'across {out.loc[no_iso, "country_name"].nunique()} names')

    jy = panel.set_index('iso3')['join_year']
    out['join_year'] = out['iso3'].map(jy).astype('float')
    out['sbfn_active'] = (out['join_year'] < out['survey_year']).astype(float)
    out.loc[out['join_year'].isna(), 'sbfn_active'] = 0.0
    out.loc[no_iso, 'sbfn_active'] = np.nan
    out.loc[out['survey_year'].isna(), 'sbfn_active'] = np.nan
    out['event_time'] = out['survey_year'] - out['join_year']
    surveys = out.drop_duplicates('country_survey_label')
    print(f'[all waves] surveys: {len(surveys)}; with sbfn_active=1: '
          f'{int((surveys["sbfn_active"] == 1).sum())}; firm-rows with sbfn_active=1: '
          f'{int((out["sbfn_active"] == 1).sum()):,}')
    return out


def build_controls_into(mfg, core):
    """Core-file controls, aligned on the original core row (mfg['_ci'])."""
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-dir', default='data',
                    help='Folder with dirty_industry_isic.csv, the two mapping files, processed/analysis_global.parquet')
    ap.add_argument('--out-dir', default='data/processed', help='Where to write the output parquet files')
    ap.add_argument('--core-dta', default=DEFAULT_CORE, help='Standardized core WBES .dta file')
    ap.add_argument('--allow-unmatched', action='store_true',
                    help='Continue when country names are unmatched; list them in core_unmatched_names.txt')
    args = ap.parse_args()

    data_dir, out_dir, core_path = Path(args.data_dir), Path(args.out_dir), Path(args.core_dta)
    if not core_path.exists():
        sys.exit(f'Core file not found: {core_path}. Run src/check_wbes_variables.py for details.')
    restricted_path = out_dir / 'credit_allocation_global.parquet'
    allw_path = out_dir / 'credit_allocation_all_waves.parquet'
    revision_path = out_dir / 'isic_revision_by_survey.csv'
    mapping_path = data_dir / 'core_country_iso_mapping.csv'
    unmatched_path = data_dir / 'core_unmatched_names.txt'
    guard_synthetic(data_dir, out_dir, mapping_path, unmatched_path, revision_path)

    varnames = read_core_header(core_path)
    missing = [v for v in REQUIRED_CORE if v not in varnames]
    if missing:
        sys.exit(f'Core file is missing required variable(s): {missing}')
    optional = [v for v in CONTROL_CORE + OPTIONAL_LOAN if v in varnames]
    absent = [v for v in CONTROL_CORE + OPTIONAL_LOAN if v not in varnames]
    print('Optional core variables present:', optional or 'none')
    print('Optional core variables absent :', absent or 'none')

    core = pd.read_stata(core_path, columns=REQUIRED_CORE + optional, convert_categoricals=False)
    labels = core['country'].map(fix_label).astype(str)
    print(f'Core rows read: {len(core):,}; surveys: {labels.nunique()}')

    # --- ISIC division and per-survey revision ---
    div_all = isic_division(core['a4a'])
    rev, rev_table = survey_revisions(labels.to_numpy(), div_all.to_numpy())
    survey_year = survey_year_table(labels.to_numpy(), core['a14y'].to_numpy() if 'a14y' in core else
                                    np.full(len(core), np.nan))

    # --- Country mapping: stop before writing anything if names are unmatched ---
    mapping, panel, unmatched = build_iso_mapping(labels.unique(), data_dir)
    if unmatched and not args.allow_unmatched:
        print('\nSTOP: unmatched country names (listed above). Add them to MANUAL_OVERRIDES after checking, '
              'or rerun with --allow-unmatched.')
        return 2
    if unmatched:
        unmatched_path.write_text('\n'.join(unmatched) + '\n', encoding='utf-8')
        print(f'--allow-unmatched: {len(unmatched)} names written to {unmatched_path}; continuing.')

    # --- Manufacturing firms, by survey revision ---
    mfg = pd.DataFrame({'country_survey_label': labels.to_numpy(),
                        'label_key': labels.map(norm_key).to_numpy(),
                        'firm_id': firm_key(core['idstd'].to_numpy()).to_numpy(),
                        'isic_raw': nonneg(pd.to_numeric(core['a4a'], errors='coerce')).to_numpy(),
                        'isic_2digit': div_all.to_numpy(),
                        'isic_revision': labels.map(rev).to_numpy(),
                        '_ci': np.arange(len(core))})
    mfg = mfg[mfg['isic_revision'].isin(['3.1', '4'])].copy()
    lo = mfg['isic_revision'].map(lambda r: MANUF_RANGE[r][0] if r in MANUF_RANGE else np.nan)
    hi = mfg['isic_revision'].map(lambda r: MANUF_RANGE[r][1] if r in MANUF_RANGE else np.nan)
    mfg = mfg[(mfg['isic_2digit'] >= lo) & (mfg['isic_2digit'] <= hi)].copy()
    mfg['isic_2digit'] = mfg['isic_2digit'].astype('int64')
    print(f'Manufacturing firm-rows (Rev. 3.1 15-37; Rev. 4 10-33): {len(mfg):,}')
    for r in ['3.1', '4']:
        sub = mfg[mfg['isic_revision'] == r]
        print(f'    Rev. {r}: {len(sub):,} rows; divisions {sub["isic_2digit"].value_counts().sort_index().to_dict()}')

    # --- Dirty flags, merged on revision and division ---
    dirty = pd.read_csv(data_dir / 'dirty_industry_isic.csv', dtype={'isic_revision': str})
    mfg = mfg.merge(dirty[['isic_revision', 'isic_2digit', 'dirty_mw', 'dirty_mw_plus_petroleum']],
                    on=['isic_revision', 'isic_2digit'], how='left', validate='many_to_one')
    if mfg['dirty_mw'].isna().any():
        sys.exit('Some manufacturing divisions have no dirty flag; check data/dirty_industry_isic.csv')

    # --- Finance outcomes and loan variables ---
    ci = mfg['_ci'].to_numpy()
    mfg['fin_has_credit_line'] = recode_yn(core['k8']).to_numpy()[ci]
    mfg['fin_applied_loan'] = recode_yn(core['k16']).to_numpy()[ci]
    if 'k17' in optional:
        mfg['fin_reason_no_apply'] = nonneg(core['k17']).to_numpy()[ci]
    for code in [v for v in optional if v in OPTIONAL_LOAN and v != 'k17']:
        vals = set(float(v) for v in nonneg(core[code]).dropna().unique())
        if vals and vals <= {1.0, 2.0}:
            mfg[f'fin_loan_outcome_{code}'] = recode_yn(core[code]).to_numpy()[ci]
            print(f'{code}: binary 1/2 coding, recoded to 1/0 as fin_loan_outcome_{code}')
        else:
            mfg[f'fin_loan_outcome_{code}'] = nonneg(core[code]).to_numpy()[ci]
            print(f'{code}: not 1/2 coded (values {sorted(float(v) for v in vals)[:10]}), kept raw as '
                  f'fin_loan_outcome_{code}; check its label before use')
    mfg = build_controls_into(mfg, core)

    dup = mfg.duplicated(subset=['firm_id', 'label_key'], keep=False)
    if dup.any():
        print(f'WARNING: {int(dup.sum()):,} rows share a firm_id and survey key; keeping first occurrence.')
        mfg = mfg.drop_duplicates(subset=['firm_id', 'label_key'], keep='first')
    mfg = mfg.drop(columns=['_ci', 'isic_raw'] + [c for c in ['a14y_raw'] if c in mfg.columns]).reset_index(drop=True)

    # --- Restricted (green-module) output ---
    restricted = build_restricted(mfg.drop(columns=['pct_foreign_owned'], errors='ignore'), data_dir)

    # --- All-waves output ---
    allw = build_all_waves(mfg, mapping, panel, survey_year)
    warn_unknown_sbfn(rev_table, mapping, panel)

    out_dir.mkdir(parents=True, exist_ok=True)
    mapping.to_csv(mapping_path, index=False)
    print(f'Wrote {mapping_path}')
    rev_table.to_csv(revision_path, index=False)
    unk_rows = int(labels.map(rev).eq('unknown').sum())
    print(f'Wrote {revision_path}; unknown-revision surveys: {int(rev_table["isic_revision"].eq("unknown").sum())}, '
          f'firm-rows in them (core file, excluded from both outputs): {unk_rows:,}')
    restricted.to_parquet(restricted_path, index=False)
    print(f'Saved {restricted_path} with shape {restricted.shape}')
    allw.to_parquet(allw_path, index=False)
    print(f'Saved {allw_path} with shape {allw.shape}')
    print('Credit line rate:', round(allw['fin_has_credit_line'].mean(), 3),
          '| dirty_mw share:', round(allw['dirty_mw'].mean(), 3))
    return 0


if __name__ == '__main__':
    sys.exit(main())
