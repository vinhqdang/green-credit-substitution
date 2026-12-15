"""
SYNTHETIC smoke test for the WBES analysis scripts.

The raw World Bank Enterprise Surveys files are not on this machine, so this script
generates small SYNTHETIC datasets with the same column names as the processed files
and the standardized core .dta. Values are random. Only the country labels come from the
repository (data/global_sbfn.csv, data/sbfn_stage_global.csv,
data/brss_supervision_by_survey.csv), so the label-matching code runs on real keys.
Nothing is written into data/ or data/processed/.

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
CORE_REL = 'raw_data/cross_economy/standardized_core/New_Comprehensive_July_28_2026.dta'
BANNER = 'SYNTHETIC DATA - RANDOM VALUES - NOT WBES - DO NOT ANALYSE OR PUBLISH'

MANUF_CODES = [1511, 1711, 1810, 1910, 2010, 2101, 2110, 2412, 2423, 2511, 2610, 2710,
               2811, 2919, 3000, 3311, 3410, 3530, 3610]
NONMANUF_CODES = [4520, 5010, 5520, 6010, 7010, 7420]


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


def panel_survey_firms(rng, repo, id_start, per_survey=60):
    """Multi-year firms for economies with REAL SBFN join years from the treatment panel.

    Switchers (ever-treated, join 2010-2022): surveys at join-6, -3, -1, 0, +1, +4
    and join+7, so the economy is observed before and after adoption, including event times
    below -4 and 6 or more (needed to identify the pre and 6+ event-study bins). Never-members: surveys in 2012,
    2019 and 2023. Labels use the treatment-panel name plus the survey year.
    """
    panel = pd.read_csv(repo / 'data/macro_country_treatment_panel.csv')
    sw = panel[panel['ever_treated'].eq(True) & panel['join_year'].between(2010, 2022)]
    sw = sw.sample(n=min(8, len(sw)), random_state=int(rng.integers(1_000_000)))
    nv = panel[panel['ever_treated'].eq(False)]
    nv = nv.sample(n=3, random_state=int(rng.integers(1_000_000)))
    plan = []
    for _, r in sw.iterrows():
        j = int(r['join_year'])
        plan += [(r['name'], y) for y in sorted({j - 6, j - 3, j - 1, j, j + 1, j + 4, j + 7}) if 2006 <= y <= 2025]
    for _, r in nv.iterrows():
        plan += [(r['name'], y) for y in (2012, 2019, 2023)]
    recs, fid = [], id_start
    for name, y in plan:
        for _ in range(per_survey):
            fid += 1
            recs.append({'country_survey_label': fix_label(f'{name}{y}'), 'firm_id': fid, 'survey_year': y})
    return pd.DataFrame(recs)


def write_core_dta(rng, path, ag, panel_firms, n_extra):
    """Standardized core stand-in spanning several survey years per economy.

    Contains: the green-wave global firms (ag, so the C models still run), multi-year firms
    for economies with real join years (switchers and never-members), and n_extra firms
    under a synthetic name that is not in any mapping file (tests the unmatched path).
    ge7 is answered only by the green-wave firms, as in the real green-module waves.
    """
    ag_base = pd.DataFrame({'country_survey_label': ag['country_survey_label'].values,
                            'firm_id': ag['firm_id'].values,
                            'survey_year': ag['country_survey_label'].str.extract(r'(\d{4})$')[0].astype(int).values})
    extra = pd.DataFrame({'country_survey_label': 'Synthetica Testland2021', 'firm_id': np.arange(900000, 900000 + n_extra),
                          'survey_year': 2021})
    core = pd.concat([ag_base, panel_firms, extra], ignore_index=True)
    n = len(core)
    green = core['firm_id'].lt(700000).to_numpy()
    is_manuf = rng.random(n) < 0.6
    a4a = np.where(is_manuf, rng.choice(MANUF_CODES, n), rng.choice(NONMANUF_CODES, n)).astype(float)
    a4a[rng.random(n) < 0.02] = -9
    def yn(p):
        v = np.where(rng.random(n) < p, 1.0, 2.0)
        v[rng.random(n) < 0.03] = -9.0
        return v
    a14y = np.array(core['survey_year'], dtype=float)
    a14y[rng.random(n) < 0.05] = np.nan          # missing: label-year fallback in the build
    ge7 = yn(0.3)
    ge7[~green] = np.nan                         # only green-module waves ask ge7
    core_df = pd.DataFrame({
        'country': core['country_survey_label'].map(fix_label).astype(str),
        'idstd': core['firm_id'].astype('int64'),
        'a14y': a14y,
        'a4a': a4a,
        'ge3': yn(0.4), 'ge7': ge7,
        'k7': yn(0.3), 'k8': yn(0.4), 'k16': yn(0.5), 'k17': rng.choice([1.0, 2.0, 3.0, -9.0], n),
        'k18': yn(0.6), 'k19': yn(0.6), 'k20a': rng.choice([1.0, 2.0, 3.0], n),
        'k30': rng.choice([0.0, 1.0, 2.0, 3.0, 4.0, -9.0], n),
        'b2b': rng.choice([0.0, 0.0, 10.0, 51.0, 100.0], n),
        'd3b': rng.choice([0.0, 0.0, 5.0, 30.0], n), 'd3c': rng.choice([0.0, 0.0, 10.0], n),
        'd2': rng.lognormal(14, 1.5, n).round(0),
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    core_df.to_stata(path, write_index=False, version=118)
    print(f'Core stand-in: {n:,} firm-rows; {core_df["country"].nunique()} country-surveys; '
          f'a14y missing for {int(np.isnan(a14y).sum()):,} rows')
    return core_df


def generate(out_root, seed=20260815):
    """Write synthetic inputs under out_root/data and out_root/raw_data. Returns out_root."""
    out_root = Path(out_root)
    rng = np.random.default_rng(seed)
    data = out_root / 'data'
    proc = data / 'processed'
    proc.mkdir(parents=True, exist_ok=True)

    # Real country-level files (not synthetic): copied so the scripts read them from --data-dir
    for f in REAL_COUNTRY_FILES:
        shutil.copy(REPO / 'data' / f, data / f)

    g_labels, g_flags = pick_global_labels(rng, REPO)
    ag = make_firms(rng, g_labels, 120, g_flags, 'global', id_start=100000)
    ag.drop(columns=['sample', 'green_adoption_binary', 'size_cat']).to_parquet(
        proc / 'analysis_global.parquet', index=False)

    brss = pd.read_csv(REPO / 'data/brss_supervision_by_survey.csv')
    primary = brss[brss['sample'] == 'primary']
    members = pd.read_csv(REPO / 'data/global_sbfn.csv')
    member_names = {name_key(x) for x in members.loc[members['sbfn_member'] == 1, 'country_survey_label']}
    p_labels = [fix_label(x) for x in primary['country_survey_label']]
    p_flags = [int(name_key(x) in member_names) for x in p_labels]
    ap = make_firms(rng, p_labels, 60, p_flags, 'primary', id_start=500000)
    ap.drop(columns=['sample', 'co2_monitor']).to_parquet(proc / 'analysis_main.parquet', index=False)

    panel_firms = panel_survey_firms(rng, REPO, id_start=700000)
    write_core_dta(rng, out_root / CORE_REL, ag, panel_firms, n_extra=40)
    (out_root / 'SYNTHETIC_DATA_README.txt').write_text(BANNER + '\n', encoding='utf-8')
    print(BANNER)
    print(f'Generated under {out_root}: {len(ag):,} global firms in {ag.country_survey_label.nunique()} economies; '
          f'{len(ap):,} primary firms in {ap.country_survey_label.nunique()} economies')
    return out_root


def run(cmd, label):
    print(f'\n$ {" ".join(str(c) for c in cmd)}')
    proc = subprocess.run([sys.executable] + [str(c) for c in cmd], cwd=REPO, capture_output=True, text=True)
    print(proc.stdout)
    if proc.stderr.strip():
        print('--- stderr ---')
        print(proc.stderr)
    if proc.returncode != 0:
        raise SystemExit(f'FAILED: {label} (exit {proc.returncode})')
    return proc.stdout


def snapshot(folder):
    folder = Path(folder)
    if not folder.exists():
        return set()
    return {(p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in folder.iterdir()}


def smoke(keep):
    tmp = Path(tempfile.mkdtemp(prefix='SYNTHETIC_wbes_'))
    before = {'data': snapshot(REPO / 'data'), 'processed': snapshot(REPO / 'data/processed')}
    try:
        root = generate(tmp)
        data = root / 'data'
        out = root / 'out'
        core = root / CORE_REL

        run([SRC / 'check_wbes_variables.py', '--raw-root', root / 'raw_data'], 'check_wbes_variables')
        run([SRC / 'build_credit_allocation_dataset.py', '--data-dir', data,
             '--out-dir', data / 'processed', '--core-dta', core], 'build_credit_allocation_dataset')
        run([SRC / 'analysis_sbfn_stage.py', '--data-dir', data, '--out-dir', out], 'analysis_sbfn_stage')
        run([SRC / 'analysis_supervision.py', '--data-dir', data, '--out-dir', out], 'analysis_supervision')
        run([SRC / 'analysis_credit_allocation.py', '--data-dir', data, '--out-dir', out],
            'analysis_credit_allocation')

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
        print('D-model rows present for D1-D4; D5 present:', cr['model'].str.startswith('D5').any())
        for name in ['sbfn_stage_focal.csv', 'supervision_focal.csv', 'credit_allocation_focal.csv']:
            df = pd.read_csv(out / name)
            print(f'{name}: {len(df)} focal rows; models: {sorted(df["model"].unique())}')
            if df.empty:
                raise SystemExit(f'FAILED: {name} has no focal rows')
            if not np.isfinite(df[['coef', 'se']].to_numpy()).all():
                raise SystemExit(f'FAILED: non-finite coefficients in {name}')

        after = {'data': snapshot(REPO / 'data'), 'processed': snapshot(REPO / 'data/processed')}
        if after != before:
            raise SystemExit('FAILED: the smoke test changed files inside the repository data/ folder')
        print('\nSMOKE TEST PASSED. Repository data/ unchanged. Synthetic outputs were in:', root)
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
        target = Path(args.out).resolve()
        if str(target).startswith(str((REPO / 'data').resolve())):
            raise SystemExit('Refusing to write synthetic data inside the repository data/ folder')
        generate(target)
        return 0
    if args.smoke:
        smoke(args.keep)
        return 0
    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())
