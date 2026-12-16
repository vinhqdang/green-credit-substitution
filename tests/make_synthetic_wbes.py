"""
SYNTHETIC smoke test for the WBES analysis scripts.

The raw World Bank Enterprise Surveys files are not on this machine, so this script
generates small SYNTHETIC datasets with the same column names as the processed files
and the standardized core .dta. Values are random. Only the country labels come from the
repository (data/global_sbfn.csv, data/sbfn_stage_global.csv,
data/brss_supervision_by_survey.csv), so the label-matching code runs on real keys.
Nothing is written into data/ or data/processed/.

Sector coding in the synthetic core: isic_v4 (ISIC Rev. 4 division) and isic_v3_1 (ISIC Rev. 3.1
division), 2-digit, consistent with each other for manufacturing through a Rev. 4 -> Rev. 3.1
mapping. Some firms have isic_v3_1 missing, some have isic_v4 missing, and two surveys have
isic_v4 entirely missing (they must be excluded from the build outputs).

Modes:
  python tests/make_synthetic_wbes.py --smoke
      Generate into a temporary directory, run check_wbes_variables.py,
      build_credit_allocation_dataset.py, analysis_sbfn_stage.py, analysis_supervision.py
      and analysis_credit_allocation.py end-to-end, and verify the outputs.
      Use --keep to keep the temporary directory.
  python tests/make_synthetic_wbes.py --out /some/temp/dir
      Generate only (refused if the target is inside the repository data/ folder).
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / 'src'
REAL_COUNTRY_FILES = ['sbfn_stage_global.csv', 'brss_supervision_by_survey.csv', 'dirty_industry_isic.csv',
                      'macro_country_treatment_panel.csv', 'global_country_iso_mapping.csv']
CORE_REL = 'raw_data/cross_economy/standardized_core/WBES-Combined-Standardized-Surveys-Database-Global-Methodology_November_11_2026.dta'
BANNER = 'SYNTHETIC DATA - RANDOM VALUES - NOT WBES - DO NOT ANALYSE OR PUBLISH'

# Rev. 4 manufacturing divisions and their Rev. 3.1 counterparts (consistent with the dirty CSV:
# Rev. 4 17, 20, 23, 24 map to Rev. 3.1 21, 24, 26, 27; petroleum 19 maps to 23).
MAP_V4_TO_V31 = {10: 15, 13: 17, 17: 21, 19: 23, 20: 24, 22: 25, 23: 26, 24: 27, 25: 28,
                 28: 29, 29: 34, 31: 36}
# Non-manufacturing divisions (Rev. 4 -> Rev. 3.1), only for the sector_broad side of the data.
MAP_NONMANUF = {46: 51, 47: 52, 56: 55, 49: 60, 41: 45}
V4_MISSING_SURVEYS = 2          # surveys whose isic_v4 is entirely missing
OUT_OF_RANGE_V31 = 513          # real core file has a few such values; the build treats them as missing


def fix_label(s):
    """Repair UTF-8 read as latin-1 (the CSVs contain 'CÃ´te d'Ivoire2023')."""
    if not isinstance(s, str):
        return s
    try:
        return s.encode('latin-1').decode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def name_key(label):
    """Country name without the survey year, accent-free, lower-case alphanumerics."""
    s = re.sub(r'\d{4}$', '', fix_label(label))
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]', '', s.lower())


def make_firms(rng, labels, n_per_country, sbfn_flags, sample_name, id_start):
    rows = []
    fid = id_start
    for lab, member in zip(labels, sbfn_flags):
        for _ in range(n_per_country):
            fid += 1
            rows.append({
                'country_survey_label': lab, 'firm_id': fid, 'survey_year': int(lab[-4:]) if lab[-4:].isdigit() else 2020,
                'fin_has_credit_line': float(rng.random() < 0.4),
                'sbfn_member': float(member),
                'log_sales': float(rng.normal(12, 1.5)),
                'foreign_owned_dummy': float(rng.random() < 0.2),
                'exporter_dummy': float(rng.random() < 0.3),
                'sector_broad': rng.choice(['Manufacturing', 'Services', 'Construction']),
                'wgi_regulatory_quality': float(rng.normal(0, 1)),
                'size_cat': rng.choice(['Small', 'Medium', 'Large']),
                'co2_monitor': float(rng.random() < 0.3),
                'green_adoption_binary': float(rng.random() < 0.35),
                'sample': sample_name,
            })
    df = pd.DataFrame(rows)
    # some missing outcomes and controls, to exercise dropna
    for col, p in [('co2_monitor', 0.03), ('log_sales', 0.02), ('sector_broad', 0.01)]:
        df.loc[rng.random(len(df)) < p, col] = np.nan
    return df


def pick_global_labels(rng, repo):
    gl = pd.read_csv(repo / 'data/global_sbfn.csv')
    stage = pd.read_csv(repo / 'data/sbfn_stage_global.csv')
    stage_map = dict(zip(stage['country_survey_label'], stage['stage_ordinal']))
    members = gl[gl['sbfn_member'] == 1]['country_survey_label'].tolist()
    nonmembers = gl[gl['sbfn_member'] == 0]['country_survey_label'].tolist()

    chosen = []
    for ordinal in [1, 2, 3, 4, 5]:       # every stage group represented
        cands = [m for m in members if stage_map.get(m) == ordinal and m not in chosen]
        chosen += list(rng.choice(cands, size=min(2, len(cands)), replace=False))
    blanks = [m for m in members if pd.isna(stage_map.get(m)) and m not in chosen]
    chosen += blanks[:3]                  # members with a blank stage (dropped by design)
    ci = [x for x in gl['country_survey_label'] if 'Ivoire' in x]
    chosen += ci[:1]                      # mojibake label (CSV encoding)
    chosen_nonmem = list(rng.choice([x for x in nonmembers if x not in chosen], size=15, replace=False))
    member_of = dict(zip(gl['country_survey_label'], gl['sbfn_member']))
    all_chosen = chosen + chosen_nonmem
    labels = [fix_label(x) for x in all_chosen]
    flags = [int(member_of[x]) for x in all_chosen]   # real membership from global_sbfn.csv
    # Deliberately unmatched member label (no row in the stage file, no BRSS row)
    labels.append('Synthetica Testland2024')
    flags.append(1)
    return labels, flags


def panel_survey_plan(rng, repo):
    """(name, survey year) for multi-year economies.

    Switchers (ever-treated, join 2010-2022): surveys at join-8, -6, -3, -1, 0, +1, +4 and +7.
    Never-members: 2012, 2019 and 2023. Turkey (join 2015) also gets an old-spelling survey
    'Turkey2013'. Names are the treatment-panel names, except Turkey.
    """
    panel = pd.read_csv(repo / 'data/macro_country_treatment_panel.csv')
    sw = panel[panel['ever_treated'].eq(True) & panel['join_year'].between(2010, 2022)]
    sw = sw.sample(n=min(8, len(sw)), random_state=int(rng.integers(1_000_000)))
    nv = panel[panel['ever_treated'].eq(False)]
    nv = nv.sample(n=3, random_state=int(rng.integers(1_000_000)))
    plan = []
    for _, r in sw.iterrows():
        j = int(r['join_year'])
        for y in sorted({j - 8, j - 6, j - 3, j - 1, j, j + 1, j + 4, j + 7}):
            if 2006 <= y <= 2025:
                plan.append((r['name'], y))
    for _, r in nv.iterrows():
        for y in (2012, 2019, 2023):
            plan.append((r['name'], y))
    tur = panel[panel['iso3'].eq('TUR')]
    if len(tur):
        plan.append(('Turkey', 2013))      # old WBES spelling, pre-adoption (join 2015)
    plan.append(('Taiwan, China', 2019))   # surveyed by WBES, outside the treatment panel
    return plan


def panel_survey_firms(rng, repo, id_start, per_survey=60):
    """Firm rows for the plan of panel_survey_plan."""
    plan = panel_survey_plan(rng, repo)
    recs, fid = [], id_start
    for name, y in plan:
        label = fix_label(f'{name}{y}')
        for _ in range(per_survey):
            fid += 1
            recs.append({'country_survey_label': label, 'firm_id': fid, 'survey_year': y})
    return pd.DataFrame(recs)


def pick_v4_missing_surveys(rng, labels):
    """Two surveys (not Taiwan or Turkey, which the smoke test follows) with isic_v4 entirely missing."""
    cands = sorted(l for l in set(labels) if not l.startswith(('Taiwan', 'Turkey', 'Synthetica')))
    return sorted(rng.choice(cands, size=V4_MISSING_SURVEYS, replace=False).tolist())


def write_core_dta(rng, path, ag, panel_firms, n_extra):
    """Standardized core stand-in spanning several surveys per economy.

    Contains the green-wave global firms (ag; so the C models still run), multi-year firms for
    the panel plan, and n_extra firms under a name that is in no mapping file (unmatched).
    isic_v4 and isic_v3_1 are consistent for manufacturing (MAP_V4_TO_V31). About 35% of firms
    have isic_v3_1 missing, 4% have isic_v4 missing, 1% carry an out-of-range isic_v3_1 (513).
    V4_MISSING_SURVEYS surveys have isic_v4 entirely missing. a14y is the survey year, with two
    years in some surveys. ge7 is answered only by green-wave firms.
    """
    ag_base = pd.DataFrame({'country_survey_label': ag['country_survey_label'].values,
                            'firm_id': ag['firm_id'].values,
                            'survey_year': ag['country_survey_label'].str.extract(r'(\d{4})$')[0].astype(int).values})
    extra = pd.DataFrame({'country_survey_label': 'Synthetica Testland2021',
                          'firm_id': np.arange(900000, 900000 + n_extra), 'survey_year': 2021})
    core = pd.concat([ag_base, panel_firms, extra], ignore_index=True)
    n = len(core)
    labels = core['country_survey_label'].map(fix_label).astype(str).to_numpy()
    green = core['firm_id'].lt(700000).to_numpy()

    v4_missing = pick_v4_missing_surveys(rng, labels)
    is_manuf = rng.random(n) < 0.6
    v4_pool, v4_nonm = np.array(sorted(MAP_V4_TO_V31)), np.array(sorted(MAP_NONMANUF))
    isic_v4 = np.where(is_manuf, rng.choice(v4_pool, n), rng.choice(v4_nonm, n)).astype(float)
    isic_v31 = np.array([MAP_V4_TO_V31.get(int(v), np.nan) if m else MAP_NONMANUF[int(v)]
                         for v, m in zip(isic_v4, is_manuf)], dtype=float)
    isic_v31[rng.random(n) < 0.35] = np.nan                 # isic_v3_1 missing
    isic_v31[rng.random(n) < 0.01] = OUT_OF_RANGE_V31       # out-of-range value, treated as missing
    isic_v4[rng.random(n) < 0.04] = np.nan                  # isic_v4 missing
    isic_v4[np.isin(labels, v4_missing)] = np.nan           # whole surveys without isic_v4

    def yn(p):
        v = np.where(rng.random(n) < p, 1.0, 2.0)
        v[rng.random(n) < 0.03] = -9.0
        return v

    def pct(p, n_, r):
        """Bank share 0-100 with about 40% of firms not answering (-9), and a few outside 0-100 (150)."""
        v = np.round(r.uniform(0, 100, n_))
        v[r.random(n_) < 0.4] = -9.0
        v[r.random(n_) < 0.005] = 150.0
        return v
    survey_year = core['survey_year'].astype(float).to_numpy()
    a14y = np.array(survey_year, dtype=float)
    spanning = set()
    for l in set(labels):
        if rng.random() < 0.3:                       # a14y spans two years inside this survey
            spanning.add(l)
            idx = np.where(labels == l)[0]
            pick = rng.choice(idx, size=max(1, len(idx) // 5), replace=False)
            a14y[pick] = a14y[pick] + 1
    a14y[rng.random(n) < 0.05] = np.nan          # missing: label-year fallback in the build
    ge7 = yn(0.3)
    ge7[~green] = np.nan
    core_df = pd.DataFrame({
        'country': labels,
        'idstd': core['firm_id'].astype('int64'),
        'a14y': a14y,
        'isic_v4': isic_v4,
        'isic_v3_1': isic_v31,
        'ge3': yn(0.4), 'ge7': ge7,
        'k7': yn(0.3), 'k8': yn(0.4), 'k16': yn(0.5), 'k17': rng.choice([1.0, 2.0, 3.0, -9.0], n),
        'k18': yn(0.6), 'k19': yn(0.6), 'k20a': rng.choice([1.0, 2.0, 3.0], n),
        'k30': rng.choice([0.0, 1.0, 2.0, 3.0, 4.0, -9.0], n),
        'b2b': rng.choice([0.0, 0.0, 10.0, 51.0, 100.0], n),
        'd3b': rng.choice([0.0, 0.0, 5.0, 30.0], n), 'd3c': rng.choice([0.0, 0.0, 10.0], n),
        'd2': rng.lognormal(14, 1.5, n).round(0),
        # raw codes for the intensive-margin outcomes (optional in the build; present here)
        'k3bc': pct(0.6, n, rng), 'k3b': pct(0.5, n, rng), 'k3c': pct(0.5, n, rng),
        'k4': yn(0.5), 'k5bc': pct(0.4, n, rng), 'k5b': pct(0.4, n, rng), 'k5c': pct(0.4, n, rng),
        'k13': yn(0.6), 'k20a1': rng.choice([1.0, 2.0, -9.0], n),
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    core_df.to_stata(path, write_index=False, version=118)
    print(f'Core stand-in: {n:,} firm-rows; {len(set(labels))} surveys; surveys with isic_v4 entirely missing '
          f'{len(v4_missing)}; surveys with a14y spanning two years {len(spanning)}; '
          f'a14y missing {int(np.isnan(a14y).sum()):,} rows')
    return core_df, {'v4_missing': v4_missing, 'spanning': sorted(spanning)}


def write_base_inputs(rng, data, proc, ag, repo):
    """Country-level inputs and the analysis_* stand-ins (the global and primary samples)."""
    for f in REAL_COUNTRY_FILES:
        shutil.copy(repo / 'data' / f, data / f)
    ag.drop(columns=['sample', 'green_adoption_binary', 'size_cat']).to_parquet(
        proc / 'analysis_global.parquet', index=False)

    brss = pd.read_csv(repo / 'data/brss_supervision_by_survey.csv')
    primary = brss[brss['sample'] == 'primary']
    members = pd.read_csv(repo / 'data/global_sbfn.csv')
    member_names = {name_key(x) for x in members.loc[members['sbfn_member'] == 1, 'country_survey_label']}
    p_labels = [fix_label(x) for x in primary['country_survey_label']]
    p_flags = [int(name_key(x) in member_names) for x in p_labels]
    ap = make_firms(rng, p_labels, 60, p_flags, 'primary', id_start=500000)
    ap.drop(columns=['sample', 'co2_monitor']).to_parquet(proc / 'analysis_main.parquet', index=False)
    return p_labels


def guard_out(target):
    """Refuse a target that equals, contains or is inside the repository."""
    t = Path(target).resolve()
    if t == REPO or REPO in t.parents or t in REPO.parents:
        raise SystemExit(f'REFUSED: {t} equals, contains or is inside the repository {REPO}.')
    return t


def generate(out_root, seed=20260815):
    """Write synthetic inputs under out_root/data and out_root/raw_data.

    Returns (out_root, expectations) with the labels the smoke test checks.
    """
    out_root = guard_out(out_root)
    rng = np.random.default_rng(seed)
    data = out_root / 'data'
    proc = data / 'processed'
    proc.mkdir(parents=True, exist_ok=True)

    g_labels, g_flags = pick_global_labels(rng, REPO)
    ag = make_firms(rng, g_labels, 120, g_flags, 'global', id_start=100000)
    p_labels = write_base_inputs(rng, data, proc, ag, REPO)

    panel_firms = panel_survey_firms(rng, REPO, id_start=700000)
    # Green-wave global surveys also get isic codes (through the same generator)
    core_df, expect = write_core_dta(rng, out_root / CORE_REL, ag, panel_firms, n_extra=40)
    expect['unmatched'] = 'Synthetica Testland2021'
    expect['turkey'] = 'Turkey2013'
    (data / 'SYNTHETIC_DATA_README.txt').write_text(BANNER + '\n', encoding='utf-8')   # guard marker
    (out_root / 'SYNTHETIC_DATA_README.txt').write_text(BANNER + '\n', encoding='utf-8')
    print(BANNER)
    print(f'Generated under {out_root}: {len(ag):,} global firms in {ag.country_survey_label.nunique()} economies; '
          f'{len(p_labels)} primary economies')
    return out_root, expect


def run(cmd, label, expect_fail=False):
    print(f'\n$ {" ".join(str(c) for c in cmd)}')
    proc = subprocess.run([sys.executable] + [str(c) for c in cmd], cwd=REPO, capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr.strip():
        print('--- stderr ---')
        print(proc.stderr)
    if expect_fail:
        if proc.returncode == 0:
            raise SystemExit(f'FAILED: {label} was expected to fail but exited 0')
        print(f'(expected failure: {label}, exit {proc.returncode})')
        return proc.stdout + proc.stderr
    if proc.returncode != 0:
        raise SystemExit(f'FAILED: {label} (exit {proc.returncode})')
    return proc.stdout


def snapshot(folder):
    """Recursive map relative path -> SHA-256 of every file under folder."""
    import hashlib
    folder = Path(folder)
    out = {}
    if not folder.exists():
        return out
    for p in sorted(folder.rglob('*')):
        if p.is_file():
            out[str(p.relative_to(folder))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def smoke(keep):
    tmp = Path(tempfile.mkdtemp(prefix='SYNTHETIC_wbes_'))
    before = snapshot(REPO / 'data')
    try:
        root, expect = generate(tmp)
        data = root / 'data'
        out = root / 'out'
        core = root / CORE_REL

        run([SRC / 'check_wbes_variables.py', '--raw-root', root / 'raw_data'], 'check_wbes_variables')

        # Stop on unmatched names unless --allow-unmatched is given
        build_args = ['--data-dir', data, '--out-dir', data / 'processed', '--core-dta', core]
        msg = run([SRC / 'build_credit_allocation_dataset.py'] + build_args, 'build (no flag, must stop)',
                  expect_fail=True)
        if 'STOP' not in msg or 'UNMATCHED country name' not in msg or 'Synthetica Testland' not in msg:
            raise SystemExit('FAILED: build did not list the unmatched name before stopping')
        run([SRC / 'build_credit_allocation_dataset.py'] + build_args + ['--allow-unmatched'],
            'build_credit_allocation_dataset --allow-unmatched')
        if not (data / 'core_unmatched_names.txt').exists():
            raise SystemExit('FAILED: unmatched list file not written')
        if (data / 'processed' / 'isic_revision_by_survey.csv').exists():
            raise SystemExit('FAILED: isic_revision_by_survey.csv should no longer be written')

        # Synthetic guard: writing into the repository must be refused
        run([SRC / 'build_credit_allocation_dataset.py', '--data-dir', data, '--out-dir', REPO / 'data/processed',
             '--core-dta', core, '--allow-unmatched'], 'build refuses repository output', expect_fail=True)
        run([SRC / 'analysis_supervision.py', '--data-dir', data, '--out-dir', REPO / 'data/processed'],
            'analysis refuses repository output', expect_fail=True)

        run([SRC / 'analysis_sbfn_stage.py', '--data-dir', data, '--out-dir', out], 'analysis_sbfn_stage')
        run([SRC / 'analysis_supervision.py', '--data-dir', data, '--out-dir', out], 'analysis_supervision')
        run([SRC / 'analysis_credit_allocation.py', '--data-dir', data, '--out-dir', out],
            'analysis_credit_allocation')

        allw = pd.read_parquet(data / 'processed' / 'credit_allocation_all_waves.parquet')
        if set(allw['isic_revision'].astype(str)) != {'4'}:
            raise SystemExit('FAILED: isic_revision should be the constant 4 in the all-waves data')
        if not allw['isic_2digit'].between(10, 33).all():
            raise SystemExit('FAILED: manufacturing rows outside isic_2digit 10-33')
        for col in ['isic_2digit', 'dirty_mw', 'dirty_mw_plus_petroleum', 'dirty_mw_v31', 'isic_v3_1']:
            if col not in allw.columns:
                raise SystemExit(f'FAILED: column {col} missing in all-waves data')
        v31 = allw['dirty_mw_v31'].dropna()
        if not v31.isin([0.0, 1.0]).all():
            raise SystemExit('FAILED: dirty_mw_v31 is not 0/1 where defined')
        both = allw[['dirty_mw', 'dirty_mw_v31']].dropna()
        if len(both) == 0 or not (both['dirty_mw'] == both['dirty_mw_v31']).all():
            raise SystemExit('FAILED: dirty_mw and dirty_mw_v31 disagree although the synthetic mapping is consistent')
        if allw['dirty_mw_v31'].isna().sum() <= allw['dirty_mw'].isna().sum():
            raise SystemExit('FAILED: dirty_mw_v31 should be missing for firms without isic_v3_1')
        for lab in expect['v4_missing']:
            if (allw['country_survey_label'] == lab).any():
                raise SystemExit(f'FAILED: survey with isic_v4 entirely missing was not excluded: {lab}')
        twn = allw[allw['country_survey_label'].str.startswith('Taiwan')]
        if twn.empty or set(twn['iso3'].astype(str)) != {'TWN'} or twn['sbfn_active'].ne(0).any():
            raise SystemExit('FAILED: Taiwan survey did not map to TWN as a never-member (sbfn_active 0)')
        tr = allw[allw['country_survey_label'] == expect['turkey']]
        if tr.empty or set(tr['iso3'].astype(str)) != {'TUR'}:
            raise SystemExit('FAILED: old spelling Turkey2013 did not map to TUR')
        if allw.loc[allw['country_survey_label'].str.startswith('Synthetica'), 'iso3'].notna().any():
            raise SystemExit('FAILED: unmatched name received an ISO3')
        for lab in expect['spanning']:
            if not (allw['country_survey_label'] == lab).any():
                continue
            if allw.loc[allw['country_survey_label'] == lab, 'survey_year'].nunique() != 1:
                raise SystemExit(f'FAILED: survey year not unique within {lab}')
        print('\nBuild checks passed: isic_revision constant 4, isic_2digit 10-33, dirty_mw_v31 consistent, '
              'isic_v4-missing surveys excluded, Turkey2013 -> TUR, Taiwan -> TWN (never-member), '
              'unmatched kept without ISO3, one survey year per survey.')

        expected = [data / 'processed' / 'credit_allocation_global.parquet',
                    data / 'processed' / 'credit_allocation_all_waves.parquet',
                    data / 'core_country_iso_mapping.csv',
                    out / 'sbfn_stage_focal.csv', out / 'supervision_focal.csv',
                    out / 'credit_allocation_focal.csv']
        for p in expected:
            if not p.exists():
                raise SystemExit(f'FAILED: expected output missing: {p}')
            print(f'OK output: {p}')
        cr = pd.read_csv(out / 'credit_allocation_focal.csv')
        for m in ['D1', 'D2', 'D3', 'D4']:
            if not cr['model'].str.startswith(m).any():
                raise SystemExit(f'FAILED: no focal rows for model {m}')
        for col in ['wild_p', 'wild_ci_low', 'wild_ci_high', 'n_switchers', 'g_var', 'n_clusters']:
            if col not in cr.columns:
                raise SystemExit(f'FAILED: column {col} missing in credit_allocation_focal.csv')
        for m in ['D2', 'D4']:
            sub = cr[cr['model'].str.startswith(m)]
            if sub['wild_p'].isna().all():
                raise SystemExit(f'FAILED: wild bootstrap not reported for {m}')
        for name in ['sbfn_stage_focal.csv', 'supervision_focal.csv', 'credit_allocation_focal.csv']:
            df = pd.read_csv(out / name)
            print(f'{name}: {len(df)} focal rows; models: {sorted(df["model"].unique())}')
            if df.empty:
                raise SystemExit(f'FAILED: {name} has no focal rows')
            if not np.isfinite(df[['coef', 'se']].to_numpy()).all():
                raise SystemExit(f'FAILED: non-finite coefficients in {name}')

        after = snapshot(REPO / 'data')
        if after != before:
            changed = sorted(set(before) ^ set(after)) + sorted(k for k in before if k in after and before[k] != after[k])
            raise SystemExit(f'FAILED: repository data/ changed: {changed[:10]}')
        print('\nSMOKE TEST PASSED. Repository data/ unchanged (recursive hash check). Synthetic outputs were in:', root)
    finally:
        if keep:
            print('Kept synthetic directory:', tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--smoke', action='store_true', help='Generate, run all scripts, verify outputs')
    ap.add_argument('--keep', action='store_true', help='Keep the temporary directory after --smoke')
    ap.add_argument('--out', help='Only generate the synthetic inputs into this folder')
    args = ap.parse_args()

    if args.out:
        generate(args.out)
        return 0
    if args.smoke:
        smoke(args.keep)
        return 0
    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())
