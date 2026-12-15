"""Primary-sample SBFN overall progression stage, coded on the same basis as
src/build_sbfn_stage.py (overall country stage only, never a pillar score).

Input : data/processed/appendix_a_sbfn_status.csv (sbfn_member == 1 rows are coded)
Output: data/sbfn_stage_primary.csv

Reports used (all transcribed from the PDFs; PDF and printed page numbers given):
  2018  SBN Global Progress Report, Feb 2018 (data to June 2017), 74 pp.
        URL https://www.sbfnetwork.org/sites/default/files/2025/Apr/SBFN_Global_Progress_Report_2018.pdf
        Figure 2 "SBN Progression Matrix with Assessment Results", PDF p.16 (printed p.xii).
  2019  SBN Global Progress Report, Oct 2019 (press release 10 Oct 2019; data to June 2019), 94 pp.
        URL https://sbfnetwork.org/sites/default/files/2025/Apr/SBN_Global_Progress_Report_1010.pdf
        Figure 9 "SBN Progression Matrix with assessment results", PDF p.21 (printed p.5);
        same matrix as Figure ES2, PDF p.12 (printed p.viii).
  2021  SBFN Global Progress Report, Oct 2021 (data to July 2021). Overall matrix as in
        build_sbfn_stage.py (Ghana country supplement reproduction, Figure 1, PDF p.5 / printed p.3).

Framework mapping onto the 1-6 scale:
  2019 and 2021: identical sub-stage structure. 2019 text (Section 1.3, PDF p.19, printed p.3):
    "three typical stages of development: Preparation, Implementation, and Maturing, with each
    stage consisting of two sub-stages." Commitment=1, Formulating=2 (Preparation);
    Developing=3, Advancing=4 (Implementation); First Movers=5, Mainstreaming Behaviour Changes=6
    (Maturing). The 2019 report labels sub-stage 5 "First Movers" (Figure 9, PDF p.21; Section 2.4,
    PDF p.22: "China and Indonesia entered First Movers under the Maturing Stage"), which the 2021
    report calls "Consolidating". Mapped to 5 because it is the first of the two sub-stages the 2019
    report places under the Maturing heading. No 2019 row of the primary sample is in that column.
  2018: five-level framework, Initiating / Formative / Emerging / Established / Mature (Figure 2,
    PDF p.16, printed p.xii). The only explicit correspondence to the 2019/2021 scale is the label
    "Initiating" printed with "Commitment" in the same circle. Initiating is therefore mapped to 1.
    Formative, Emerging, Established and Mature have no explicit counterpart and are left blank.

Conservative rule: only reports published before 1 January of the survey year.
Main rule: most recent report published at or before the survey year that names the economy;
otherwise the earliest later report that names it, with after_survey = 1.
"""
import csv
import sys

APPENDIX = 'data/processed/appendix_a_sbfn_status.csv'
OUT = 'data/sbfn_stage_primary.csv'

URL18 = 'https://www.sbfnetwork.org/sites/default/files/2025/Apr/SBFN_Global_Progress_Report_2018.pdf'
URL19 = 'https://sbfnetwork.org/sites/default/files/2025/Apr/SBN_Global_Progress_Report_1010.pdf'
URL21 = 'https://documents1.worldbank.org/curated/en/099930106132237351/pdf/IDU0bedea3c803e5104fae0a5100c47b633f7668.pdf'

VINT18 = '2018 SBN Global Progress Report (Feb 2018; data to June 2017)'
VINT19 = '2019 SBN Global Progress Report (Oct 2019; data to June 2019)'
VINT21 = '2021 SBFN Global Progress Report (Overall Progression Matrix, as reproduced in Ghana country supplement, Apr 2022)'

LABEL = {1: 'Commitment (Preparation)', 2: 'Formulating (Preparation)',
         3: 'Developing (Implementation)', 4: 'Advancing (Implementation)',
         5: 'Consolidating (Maturing)', 6: 'Mainstreaming Behavioral Changes (Maturing)'}
TOP = {1: 'Preparation', 2: 'Preparation', 3: 'Implementation', 4: 'Implementation',
       5: 'Maturing', 6: 'Maturing'}

# Primary sample: (appendix label, iso3, survey year, name as printed in the reports)
ROWS = [
    ('Bangladesh2022', 'BGD', 2022, 'Bangladesh'),
    ('Egypt2020', 'EGY', 2020, 'Egypt'),
    ('Georgia2019', 'GEO', 2019, 'Georgia'),
    ('India2022', 'IND', 2022, 'India'),
    ('Indonesia2023', 'IDN', 2023, 'Indonesia'),
    ('Jordan2019', 'JOR', 2019, 'Jordan'),
    ('Kyrgyz Republic2019', 'KGZ', 2019, 'Kyrgyz Republic'),
    ('Mongolia2019', 'MNG', 2019, 'Mongolia'),
    ('Morocco2019', 'MAR', 2019, 'Morocco'),
    ('Peru2023', 'PER', 2023, 'Peru'),
    ('Philippines2023', 'PHL', 2023, 'Philippines'),
    ('Tunisia2020', 'TUN', 2020, 'Tunisia'),
    ('Türkiye2019', 'TUR', 2019, 'Turkey'),  # printed as "Turkey" in the 2019 and 2021 reports
]

# ---- 2018 report, Figure 2 (PDF p.16, printed p.xii), progress as of June 2017 ----
M18 = {
    'INITIATING': ['Argentina', 'Cambodia', 'Chile', 'Dominican Republic', 'Egypt', 'Fiji', 'Georgia',
                   'Ghana', 'Honduras', 'India', 'Jordan', 'Lao PDR', 'Nepal', 'Pakistan', 'Panama',
                   'Paraguay', 'Philippines', 'Sri Lanka', 'Thailand'],
    'FORMATIVE': ['Ecuador'],
    'EMERGING': ['Kenya', 'Mexico', 'Morocco', 'Peru', 'South Africa', 'Turkey'],
    'ESTABLISHED': ['Bangladesh', 'Brazil', 'China', 'Colombia', 'Indonesia', 'Mongolia', 'Nigeria', 'Vietnam'],
    'MATURE': [],
}
# Only the explicit correspondence: "Initiating" printed with "Commitment" in Figure 2.
MAP18 = {'INITIATING': 1}

# ---- 2019 report, Figure 9 (PDF p.21, printed p.5), progress to end of June 2019 ----
M19 = {
    'Commitment': ['Argentina', 'Chile', 'Costa Rica', 'Dominican Republic', 'Honduras', 'Iraq',
                   'Jordan', 'Kyrgyz Republic', 'Lao PDR', 'Samoa'],
    'Formulating': ['Egypt', 'Fiji', 'Ghana', 'India', 'Philippines', 'Thailand'],
    'Developing': ['Cambodia', 'Ecuador', 'Georgia', 'Nepal', 'Pakistan', 'Panama', 'Paraguay', 'Peru',
                   'Sri Lanka', 'Turkey'],
    'Advancing': ['Bangladesh', 'Brazil', 'Colombia', 'Kenya', 'Mexico', 'Mongolia', 'Morocco', 'Nigeria',
                  'South Africa', 'Vietnam'],
    'First Movers': ['China', 'Indonesia'],
    'Mainstreaming Behaviour Changes': [],
}
MAP19 = {'Commitment': 1, 'Formulating': 2, 'Developing': 3, 'Advancing': 4,
         'First Movers': 5, 'Mainstreaming Behaviour Changes': 6}

# ---- 2021 overall matrix, same transcription as src/build_sbfn_stage.py (Figure 1, PDF p.5) ----
M21 = {
    'Commitment': ['Kazakhstan', 'Lao PDR', 'Maldives', 'Samoa', 'Serbia', 'Tunisia'],
    'Formulating': ['Chile', 'Fiji', 'Jordan', 'Kyrgyz Republlic'],
    'Developing': ['Argentina', 'Cambodia', 'Costa Rica', 'Dominican Republic', 'Ecuador', 'Egypt', 'Ghana',
                   'Honduras', 'India', 'Iraq', 'Nepal', 'Pakistan', 'Panama', 'Paraguay', 'Peru',
                   'Philippines', 'Sri Lanka', 'Thailand', 'Ukraine'],
    'Advancing': ['Bangladesh', 'Brazil', 'Georgia', 'Kenya', 'Mexico', 'Mongolia', 'Morocco', 'Nigeria',
                  'South Africa', 'Turkey', 'Vietnam'],
    'Consolidating': ['China', 'Colombia', 'Indonesia'],
}
MAP21 = {'Commitment': 1, 'Formulating': 2, 'Developing': 3, 'Advancing': 4, 'Consolidating': 5}


def lookup(matrix, name):
    for col, names in matrix.items():
        if name in names or (name == 'Kyrgyz Republic' and 'Kyrgyz Republlic' in names):
            return col
    return None


def stage_from_report(vid, name):
    """Return (column, ordinal) or (column, None) if the column is unmapped, or (None, None)."""
    if vid == '2018':
        col = lookup(M18, name)
        return (col, MAP18.get(col)) if col else (None, None)
    if vid == '2019':
        col = lookup(M19, name)
        return (col, MAP19.get(col)) if col else (None, None)
    if vid == '2021':
        col = lookup(M21, name)
        return (col, MAP21.get(col)) if col else (None, None)
    raise ValueError(vid)


# Reports: (vintage id, publication date as (year, month, day), short label, URL, pdf page, printed page)
REPORTS = [
    ('2018', (2018, 2, 1), VINT18, URL18, '16', 'xii'),
    ('2019', (2019, 10, 10), VINT19, URL19, '21', '5'),
    ('2021', (2021, 10, 1), VINT21, URL21, '5', '3'),
]


def quote_for(vid, col, name_printed):
    if vid == '2018':
        return (f'Figure 2 (SBN Progression Matrix, progress as of June 2017); circle "Initiating" '
                f'labelled "Commitment"; list under "INITIATING": "{name_printed}"')
    if vid == '2019':
        return (f'Figure 9 (SBN Progression Matrix, progress to end of June 2019); column "{col}": '
                f'"{name_printed}"')
    return (f'Figure 1 (Overall Results, without movements); column "{col}": "{name_printed}"')


def pick(survey_year, name, rule):
    """rule 'main' or 'conservative'. Returns dict with vid, col, ordinal, after, or None."""
    eligible = []
    for vid, pub, vlabel, url, pdfp, prp in REPORTS:
        if rule == 'main' and pub[0] <= survey_year:
            eligible.append((vid, pub, vlabel, url, pdfp, prp, 0))
        if rule == 'conservative' and pub < (survey_year, 1, 1):
            eligible.append((vid, pub, vlabel, url, pdfp, prp, 0))
    # most recent first
    for vid, pub, vlabel, url, pdfp, prp, after in sorted(eligible, key=lambda e: e[1], reverse=True):
        col, ordn = stage_from_report(vid, name)
        if col is not None:
            return dict(vid=vid, vlabel=vlabel, url=url, pdfp=pdfp, prp=prp, col=col,
                        ordinal=ordn, after=after, mapped=ordn is not None)
    if rule == 'main':
        # earliest later report naming the economy, after_survey = 1
        later = [r for r in REPORTS if r[1][0] > survey_year]
        for vid, pub, vlabel, url, pdfp, prp in sorted(later, key=lambda r: r[1]):
            col, ordn = stage_from_report(vid, name)
            if col is not None:
                return dict(vid=vid, vlabel=vlabel, url=url, pdfp=pdfp, prp=prp, col=col,
                            ordinal=ordn, after=1, mapped=ordn is not None)
    return None


def main():
    # Check the coded set against the appendix (sbfn_member == 1)
    with open(APPENDIX, encoding='utf-8', newline='') as f:
        appendix = {r['country_survey_label']: r for r in csv.DictReader(f) if r['sbfn_member'] == '1'}
    coded = {r[0] for r in ROWS}
    if coded != set(appendix):
        sys.exit(f'Row set mismatch with appendix: {coded ^ set(appendix)}')

    out_rows = []
    for lab, iso, yr, name_printed in ROWS:
        row = {'country_survey_label': lab, 'iso3': iso, 'survey_year': yr}
        notes = []
        m = pick(yr, name_printed, 'main')
        if m and m['mapped']:
            ordn = m['ordinal']
            row.update({'stage_label_as_reported': LABEL[ordn], 'stage_top_level': TOP[ordn],
                        'stage_ordinal': ordn, 'report_vintage_used': m['vlabel'],
                        'after_survey': m['after'], 'source_url': m['url'], 'pdf_page': m['pdfp'],
                        'printed_page': m['prp'],
                        'verbatim_quote': quote_for(m['vid'], m['col'], name_printed)})
            if m['vid'] == '2018':
                notes.append('Framework of the 2018 report mapped only for Initiating (see script header).')
            if m['after'] == 1:
                notes.append('No report published by the survey year names this economy; earliest later '
                             'report (2021 overall matrix) used, after_survey=1.')
            if m['vid'] == '2019' and yr == 2020:
                notes.append('2019 report (Oct 2019) is the latest report published by the survey year.')
            if m['vid'] == '2021' and yr >= 2022:
                notes.append('2021 overall matrix is the latest report published at or before the survey year.')
        elif m and not m['mapped']:
            row.update({'report_vintage_used': m['vlabel'], 'source_url': m['url'],
                        'pdf_page': m['pdfp'], 'printed_page': m['prp'],
                        'verbatim_quote': quote_for(m['vid'], m['col'], name_printed)})
            notes.append(f'Named in {m["vlabel"]} (column "{m["col"]}") but that framework has no mapping '
                         'to the 1-6 scale; left blank.')
        else:
            row.update({'report_vintage_used': 'none (blank)', 'source_url': URL19})
            notes.append('Not named in any report published by or after the survey year; left blank.')
        if lab == 'Egypt2020':
            notes.append('Text corroboration (2019 report, Section 2.2, PDF p.22, printed p.6): "Egypt, Fiji, '
                         'Ghana, India, Philippines, and Thailand started to develop guidance for their financial '
                         'sectors, and so moved from Commitment to Formulating within the Preparation Stage."')
        if lab == 'Tunisia2020':
            notes.append('Not in the 2019 report matrix (38 countries listed in Figure 9) nor the 2018 matrix. '
                         'Conservative rule blank. Appendix label "UNVERIFIED" is replaced by the 2021 value.')
        if lab == 'India2022':
            notes.append('Appendix label "Developing (Commitment pillar)" mixed a pillar score; overall stage used.')
        if lab in ('Peru2023', 'Philippines2023'):
            notes.append('Appendix label was an Advancing pillar-level mix; overall 2021 matrix stage used.')

        # conservative rule
        c = pick(yr, name_printed, 'conservative')
        if c and c['mapped']:
            ordn = c['ordinal']
            row.update({'stage_label_conservative': LABEL[ordn], 'stage_ordinal_conservative': ordn,
                        'report_vintage_conservative': c['vlabel']})
            if c['vid'] == '2018':
                notes.append('Conservative: 2018 report, Initiating mapped to Commitment (explicit label, see header).')
        else:
            row.update({'stage_label_conservative': '', 'stage_ordinal_conservative': '',
                        'report_vintage_conservative': 'none (blank)'})
            if c and not c['mapped']:
                notes.append(f'Conservative: {c["vlabel"]} names the economy in column "{c["col"]}", '
                             'which has no mapping; blank.')
            elif yr == 2019:
                notes.append('Conservative: only the 2018 report predates 2019; not mappable for this economy; blank.')
            else:
                notes.append('Conservative: no report published before 1 January of the survey year names it; blank.')
        row['notes'] = ' '.join(notes)
        out_rows.append(row)

    cols = ['country_survey_label', 'iso3', 'survey_year', 'stage_label_as_reported', 'stage_top_level',
            'stage_ordinal', 'report_vintage_used', 'after_survey', 'source_url', 'pdf_page', 'printed_page',
            'verbatim_quote', 'notes', 'stage_label_conservative', 'stage_ordinal_conservative',
            'report_vintage_conservative']
    with open(OUT, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in out_rows:
            w.writerow({k: r.get(k, '') for k in cols})
    print(len(out_rows))


if __name__ == '__main__':
    main()
