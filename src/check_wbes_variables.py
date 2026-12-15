"""
Pre-flight check for the raw WBES files used by the build scripts.

For every raw file referenced by src/build_*.py, report whether it exists and
which needed variables it contains. Only the Stata header (variable names and
labels) is read, never the data rows, so this is fast and safe to run on the
full files.

Usage (from the repository root):
    python src/check_wbes_variables.py
    python src/check_wbes_variables.py --raw-root some/other/raw_data
"""
import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.io.stata import StataReader

CORE_NAME = 'New_Comprehensive_July_28_2026.dta'

# Loan-outcome candidates beyond k16 (applied) and k17 (reason for not applying).
# Codes are unverified; the variable labels printed below are the check.
LOAN_OUTCOME_CANDIDATES = ['k18', 'k19', 'k20', 'k20a', 'k20b', 'k21']

FILES = [
    {
        'key': 'core',
        'path': f'cross_economy/standardized_core/{CORE_NAME}',
        'used_by': 'build_global_dataset.py; build_credit_allocation_dataset.py',
        'required': ['country', 'idstd', 'a14y', 'ge3', 'ge7', 'k7', 'k8', 'k30',
                     'b2b', 'd3b', 'd3c', 'd2', 'a4a', 'k16'],
        'optional': ['k17', 'k20a', 'a4b', 'a4ax'] + LOAN_OUTCOME_CANDIDATES,
    },
    {
        'key': 'prod_zip',
        'path': 'cross_economy/Productivity Database/Firm Level Factor Ratios_Data_and_Documentation.zip',
        'used_by': 'build_global_dataset.py (sector_MS, inner .dta in the zip)',
        'required': ['idstd', 'sector_MS'],
        'optional': [],
        'zip': True,
    },
    {
        'key': 'eca_mena',
        'path': 'cross_economy/green_economy_eca_mena/combined WBES_ECA MENA_2020.dta',
        'used_by': 'build_firm_dataset.py',
        'required': ['country', 'idstd', 'a14y', 'a4ax', 'a6a', 'b1', 'b2b', 'd2', 'd3b', 'd3c',
                     'k3bc', 'k3e', 'k5bc', 'k7', 'k8', 'k16', 'k30',
                     'BMGc23b', 'BMGc23d', 'BMGc23e', 'BMGc23f', 'BMGc23j', 'BMGc25', 'BMGe5',
                     'BMGa1', 'BMGa4', 'BMGc1'],
        'optional': [],
    },
    {
        'key': 'ext_Bangladesh2022',
        'path': 'green_economy_other/WBES_Bangladesh2022_Data/Bangladesh-2022-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'BMGc8'],
        'optional': [],
    },
    {
        'key': 'ext_India2022',
        'path': 'green_economy_other/WBES_India2022_Data/India-2022-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'BMGc23e'],
        'optional': [],
    },
    {
        'key': 'ext_Indonesia2023',
        'path': 'green_economy_other/WBES_Indonesia2023_Data/Indonesia-2023-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'ge7_BR', 'ge8e_BR'],
        'optional': [],
    },
    {
        'key': 'ext_Peru2023',
        'path': 'green_economy_other/WBES_Peru2023_Data/Peru-2023-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'ge7', 'ge8e'],
        'optional': [],
    },
    {
        'key': 'ext_Philippines2023',
        'path': 'green_economy_other/WBES_Philippines2023_Data/Philippines-2023-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'ge7'],
        'optional': [],
    },
    {
        'key': 'ext_Timor-Leste2021',
        'path': 'green_economy_other/WBES_Timor-Leste2021_Data/Timor-Leste-2021-full-data.dta',
        'used_by': 'build_extension_dataset.py',
        'required': ['idstd', 'a6a', 'b1', 'k7', 'k8', 'k30', 'b2b', 'd3b', 'd3c', 'd2', 'TLge7', 'TLge8e'],
        'optional': [],
    },
]


def read_varlist_and_labels(source):
    """Return (varnames, labels dict) from a Stata header without reading data rows."""
    with StataReader(source) as reader:
        labels = reader.variable_labels()
    return list(labels.keys()), labels


def extract_zip_member(full, tmp_dir):
    """Stream the first .dta inside a zip to tmp_dir; return (path, member name) or raises."""
    with zipfile.ZipFile(full) as z:
        members = [n for n in z.namelist() if n.lower().endswith('.dta')]
        if not members:
            raise ValueError('no .dta inside zip')
        out = Path(tmp_dir) / 'member.dta'
        with z.open(members[0]) as src, open(out, 'wb') as dst:
            shutil.copyfileobj(src, dst, length=16 * 1024 * 1024)
        return str(out), members[0]


def resolve_source(spec, raw_root, tmp_dir):
    """Return (readable path or None, description, error or None)."""
    full = Path(raw_root) / spec['path']
    if not full.exists():
        return None, str(full), 'file not found'
    if spec.get('zip'):
        try:
            path, member = extract_zip_member(full, tmp_dir)
        except (zipfile.BadZipFile, ValueError) as e:
            return None, str(full), f'zip problem: {e}'
        return path, f'{full}::{member}', None
    return str(full), str(full), None


def print_division_distribution(core_path):
    """Count of firm-rows per two-digit ISIC division (a4a) by survey year (a14y).

    Reads only country, a14y and a4a. Used to check the ISIC revision by eye: Rev. 4 surveys
    have divisions 10-14 and no 34-37; Rev. 3.1 surveys have 34-37.
    """
    cols = ['country', 'a14y', 'a4a']
    df = pd.read_stata(core_path, columns=cols, convert_categoricals=False)
    code = pd.to_numeric(df['a4a'], errors='coerce')
    div = pd.Series(np.nan, index=df.index)
    two, four = code.between(10, 99), code.between(1000, 9999)
    div[two] = code[two]
    div[four] = np.floor(code[four] / 100)
    year = pd.to_numeric(df['a14y'], errors='coerce').round()
    ok = div.notna() & year.notna()
    table = pd.crosstab(div[ok].astype(int), year[ok].astype(int))
    print('\n=== 4. Two-digit ISIC division (a4a) by survey year (a14y): firm-rows ===')
    print(f'(rows with a4a or a14y missing: {int((~ok).sum()):,})')
    with pd.option_context('display.width', 250, 'display.max_columns', None):
        print(table.to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--skip-distribution', action='store_true',
                    help='Do not print the a4a division distribution by survey year')
    ap.add_argument('--raw-root', default='raw_data',
                    help='Root of the raw data folder (default: raw_data, relative to the repository root)')
    args = ap.parse_args()

    # Summary table, one row per file.
    summary_rows = []
    missing_required_any = False
    core_labels = {}
    core_varnames = set()

    with tempfile.TemporaryDirectory() as tmp_dir:
        for spec in FILES:
            readable, desc, err = resolve_source(spec, args.raw_root, tmp_dir)
            row = {'file': spec['key'], 'exists': False, 'n_vars': None,
                   'required_present': 0, 'required_total': len(spec['required']),
                   'missing_required': '', 'missing_optional': '', 'note': ''}
            if err is not None:
                row['note'] = err
                row['missing_required'] = ', '.join(spec['required'])
                missing_required_any = True
                summary_rows.append(row)
                continue
            row['exists'] = True
            row['note'] = desc if spec.get('zip') else ''
            try:
                varnames, labels = read_varlist_and_labels(readable)
            except Exception as e:  # unreadable or not a Stata file
                row['note'] = f'unreadable: {type(e).__name__}: {e}'
                row['missing_required'] = ', '.join(spec['required'])
                missing_required_any = True
                summary_rows.append(row)
                continue
            vset = set(varnames)
            row['n_vars'] = len(varnames)
            req_missing = [v for v in spec['required'] if v not in vset]
            opt_missing = [v for v in spec['optional'] if v not in vset]
            row['required_present'] = len(spec['required']) - len(req_missing)
            row['missing_required'] = ', '.join(req_missing)
            row['missing_optional'] = ', '.join(opt_missing)
            if req_missing:
                missing_required_any = True
            if spec['key'] == 'core':
                core_labels = labels
                core_varnames = vset
            summary_rows.append(row)

    summary = pd.DataFrame(summary_rows)
    summary['n_vars'] = summary['n_vars'].astype('Int64')
    pd.set_option('display.width', 250)
    pd.set_option('display.max_colwidth', 80)
    pd.set_option('display.max_columns', None)

    print('=== 1. Raw file status ===')
    print(summary[['file', 'exists', 'n_vars', 'required_present', 'required_total']].to_string(index=False))

    print('\n=== 2. Needed variables that are missing ===')
    for r in summary_rows:
        if r['missing_required'] or r['missing_optional']:
            print(f"- {r['file']}")
            if r['missing_required']:
                print(f"    MISSING required: {r['missing_required']}")
            if r['missing_optional']:
                print(f"    missing optional: {r['missing_optional']}")
        if r['note'] and r['note'] not in ('',):
            print(f"    note: {r['note']}")

    if core_varnames:
        print('\n=== 3. Loan-related variables in the core file (labels, for verification) ===')
        loan_like = sorted(v for v in core_varnames
                           if (v in ('a4a', 'k16', 'k17') or (v.startswith('k') and v[1:3].isdigit()
                                                              and 16 <= int(v[1:3]) <= 29)))
        for v in loan_like:
            print(f'  {v:8s} {core_labels.get(v, "")}')
        if not loan_like:
            print('  (no k16-k29 variables found)')
        print('\nLoan-outcome candidates absent from the core file:',
              [v for v in LOAN_OUTCOME_CANDIDATES if v not in core_varnames] or 'none')

    if core_varnames and not args.skip_distribution:
        core_path = Path(args.raw_root) / FILES[0]['path']
        print_division_distribution(core_path)

    print('\nRequired variables missing anywhere:', 'YES (see section 2)' if missing_required_any else 'none')
    return 0


if __name__ == '__main__':
    sys.exit(main())
