import csv, re, pandas as pd

G = 'data/global_sbfn.csv'
OUT = 'data/sbfn_stage_global.csv'

# Framework (identical sub-stage names in 2021, 2024 and 2025 vintages)
ORD = {
 'COMMITMENT': (1, 'Preparation'), 'FORMULATING': (2, 'Preparation'),
 'DEVELOPING': (3, 'Implementation'), 'ADVANCING': (4, 'Implementation'),
 'CONSOLIDATING': (5, 'Maturing'), 'MAINSTREAMING BEHAVIORAL CHANGES': (6, 'Maturing'),
}
LABEL = {'COMMITMENT':'Commitment (Preparation)','FORMULATING':'Formulating (Preparation)',
 'DEVELOPING':'Developing (Implementation)','ADVANCING':'Advancing (Implementation)',
 'CONSOLIDATING':'Consolidating (Maturing)'}

URL21 = 'https://documents1.worldbank.org/curated/en/099930106132237351/pdf/IDU0bedea3c803e5104fae0a5100c47b633f7668.pdf'
URL24 = 'https://www.sbfnetwork.org/sites/default/files/2025/Mar/2024-sbfn-global-progress-brief-en_0.pdf'
URL25 = 'https://documents1.worldbank.org/curated/en/099634202132617625/pdf/IDU-3c06eadd-dd50-446d-a6d0-3fe3907bf5d5.pdf'
VINT21 = '2021 SBFN Global Progress Report (Overall Progression Matrix, as reproduced in Ghana country supplement, Apr 2022)'
VINT24 = '2024 SBFN Global Progress Brief (Apr 2024; data to Feb 2024)'

# 2021 overall matrix, Ghana country supplement (Apr 2022) Figure 1, PDF p.5
M21 = {
 'COMMITMENT': ['Kazakhstan','Lao PDR','Maldives','Samoa','Serbia','Tunisia'],
 'FORMULATING': ['Chile','Fiji','Jordan','Kyrgyz Republlic'],
 'DEVELOPING': ['Argentina','Cambodia','Costa Rica','Dominican Republic','Ecuador','Egypt','Ghana','Honduras','India','Iraq','Nepal','Pakistan','Panama','Paraguay','Peru','Philippines','Sri Lanka','Thailand','Ukraine'],
 'ADVANCING': ['Bangladesh','Brazil','Georgia','Kenya','Mexico','Mongolia','Morocco','Nigeria','South Africa','Turkey','Vietnam'],
 'CONSOLIDATING': ['China','Colombia','Indonesia'],
}
# 2024 Global Progress Brief Figure 3 (2023 data, to Feb 2024), PDF p.11
M24 = {
 'FORMULATING': ['Fiji','Jamaica','Kosovo','Kyrgyz Republic','Lao PDR','Maldives','Moldova','Samoa','Serbia','Tajikistan'],
 'DEVELOPING': ['Argentina','Armenia','Azerbaijan','Cambodia','Chile','Costa Rica','Dominican Republic','Ecuador','Guatemala','Honduras','India','Iraq','Jordan','Kazakhstan','Nepal','Pakistan','Panama','Peru','Tanzania','Thailand','Tunisia','Ukraine','Zambia'],
 'ADVANCING': ['Bangladesh','Egypt','Ghana','Kenya','Mongolia','Morocco','Nigeria','Paraguay','Philippines','South Africa','Sri Lanka','Turkiye','Vietnam'],
 'CONSOLIDATING': ['Brazil','China','Colombia','Georgia','Indonesia','Mexico'],
}
# Regional entries (rule 3), 2024 brief footnotes ** and *
REG24 = {
 'Antigua and Barbuda': ('FORMULATING','Eastern Caribbean States**'),
 'Grenada': ('FORMULATING','Eastern Caribbean States**'),
 'St. Lucia': ('FORMULATING','Eastern Caribbean States**'),
 'St. Vincent and the Grenadines': ('FORMULATING','Eastern Caribbean States**'),
 'Cameroon': ('DEVELOPING','Central African States*'),
 'Central African Republic': ('DEVELOPING','Central African States*'),
 'Chad': ('DEVELOPING','Central African States*'),
 'Congo': ('DEVELOPING','Central African States*'),
 'Equatorial Guinea': ('DEVELOPING','Central African States*'),
 'Gabon': ('DEVELOPING','Central African States*'),
}
M24_NAME = {'Turkiye':'Türkiye'}  # printed as Türkiye in 2024 brief

def find21(c):
    c = 'Kyrgyz Republlic' if c=='Kyrgyz Republic' else c
    for st, names in M21.items():
        if c in names: return st
    return None
def find24(c):
    for st, names in M24.items():
        if M24_NAME.get(c,c) in names or c in names: return st
    return None

def conservative(y, s21, s24):
    """Only reports published before 1 January of the survey year: the 2021 matrix (Oct 2021)
    for surveys 2022-2024; the 2024 brief (Apr 2024) for surveys 2025 onward. No fallback."""
    if y >= 2025:
        return ('2024', s24) if s24 else None
    if y >= 2022:
        return ('2021', s21) if s21 else None
    return None

g = pd.read_csv(G)
g = g[g.sbfn_member==1][['country_survey_label','iso3','survey_year']]

rows = []
for _, r in g.iterrows():
    lab = r.country_survey_label
    name = re.sub(r'\d{4}$', '', lab)
    if name == 'SriLanka': name = 'Sri Lanka'
    if name == 'Viet Nam': name = 'Vietnam'
    if name == 'Kyrgyz Republic': name = 'Kyrgyz Republic'
    y = int(r.survey_year)
    sub = {'stage_label_as_reported':'','stage_top_level':'','stage_ordinal':'',
           'report_vintage_used':'','after_survey':'','source_url':'','pdf_page':'','printed_page':'',
           'verbatim_quote':'','notes':''}
    # candidate reports, most recent at/before survey year first, then later
    st = None; vint = None; url=None; quote=None; note=''; after=None
    # Chain: 2025 GPR (no country names), 2024 brief, 2021 supplement
    if name in REG24:
        stage_key, colp = REG24[name]; reg = True
    else:
        reg = False
    s24 = None
    if reg: s24 = REG24[name][0]
    else: s24 = find24(name)
    s21 = find21(name)
    if y >= 2024:
        # 2025 GPR at/before 2025 has no country names -> skip; 2024 brief is most recent covering
        if s24: chosen=('2024', s24); after=0
        elif s21: chosen=('2021', s21); after=0
        else: chosen=None
    else:
        # 2022/2023: 2021 report is the latest at/before survey year
        if s21: chosen=('2021', s21); after=0
        elif s24: chosen=('2024', s24); after=1
        else: chosen=None
    cons = conservative(y, s21, s24)
    cons_cols = {'stage_label_conservative':'','stage_ordinal_conservative':'','report_vintage_conservative':''}
    if cons:
        cvid, cstg = cons
        cons_cols = {'stage_label_conservative': LABEL[cstg], 'stage_ordinal_conservative': ORD[cstg][0],
                     'report_vintage_conservative': VINT24 if cvid=='2024' else VINT21}
    if chosen is None:
        sub.update({'source_url': URL25, 'notes': 'Not listed in the 2021 or 2024 overall matrices; the 2025 GPR overall matrix (Figure 3, p.10) shows counts only, with no country names. Left blank.'})
        if lab.startswith('Albania'): sub['notes'] += ' Joined SBFN in 2024 per the 2025 GPR membership list; no stage reported.'
        if lab.startswith('Angola'): sub['notes'] += ' 2025 GPR Appendix A says Angola issued frameworks across all three pillars, which is not a stage statement.'
        if lab.startswith('Papua'): sub['notes'] += ' Not among the 66 countries in the 2024 brief.'
        rows.append({'country_survey_label':lab,'iso3':r.iso3,'survey_year':y,**sub,
                     'stage_label_as_reported':'','stage_top_level':'','stage_ordinal':'','report_vintage_used':'none (blank)','after_survey':'',
                     **cons_cols})
        continue
    vid, stg = chosen
    ordn, top = ORD[stg]
    if vid=='2024':
        vint = VINT24
        url = URL24; pdf_page = '11'; printed_page = '11'
        col = stg
        printed = 'Türkiye' if name=='Turkiye' else name
        quote = f'Figure 3: 2023 SBFN Overall Progression Matrix; column "{col}": "{printed if not reg else REG24[name][1]}"'
        if reg:
            quote = f'Figure 3: 2023 SBFN Overall Progression Matrix; column "{col}": "{REG24[name][1]}"'
    else:
        vint = VINT21
        url = URL21; pdf_page = '5'; printed_page = '3'
        quote = f'Figure 1 (Overall Results, without movements); column "{stg.title()}": "{name}"'
        if name=='Kyrgyz Republic' and vid=='2021': quote = 'Figure 1 (Overall Results, without movements); column "Formulating": "Kyrgyz Republlic" (figure prints "Republlic")'
    if reg: note = f'Coded from regional entry "{REG24[name][1]}" per rule 3; footnote lists members. '
    if after==1:
        note += 'No report published by the survey year lists this economy; earliest later report (2024 brief) used, after_survey=1. '
    if vid=='2021' and y>=2023:
        note += '2021 overall matrix is the latest report published at or before the survey year. '
    if vid=='2024' and y>=2025:
        note += 'The 2025 GPR (Oct 2025) shows only counts per sub-stage, so the 2024 brief (data to Feb 2024) is used; stage may have changed since. '
    if vid=='2024' and y==2024:
        note += 'Brief published Apr 2024, within survey year. '
    if vid=='2021':
        note += 'Main 2021 GPR PDF not retrieved (404); matrix taken from the Ghana supplement reproduction (PDF p.5). '
    rows.append({'country_survey_label':lab,'iso3':r.iso3,'survey_year':y,
        'stage_label_as_reported':LABEL[stg],'stage_top_level':top,'stage_ordinal':ordn,
        'report_vintage_used':vint,'after_survey':after,'source_url':url,'pdf_page':pdf_page,'printed_page':printed_page,
        'verbatim_quote':quote,'notes':note.strip(), **cons_cols})

cols=['country_survey_label','iso3','survey_year','stage_label_as_reported','stage_top_level','stage_ordinal','report_vintage_used','after_survey','source_url','pdf_page','printed_page','verbatim_quote','notes',
      'stage_label_conservative','stage_ordinal_conservative','report_vintage_conservative']
with open(OUT,'w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
    for r in rows: w.writerow({k:r.get(k,'') for k in cols})
print(len(rows))
