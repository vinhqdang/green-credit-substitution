import json, re, csv, sys
import pandas as pd

rows = json.load(open(sys.argv[1]))
by_iso = {r["iso3"]: r for r in rows}
WAVE = "BRSS 2019 (fifth wave), public release 2021-04-26; values as of 2016"
RULES_NOTE = ("Indices follow Barth, Caprio and Levine: OSP 0-14, independence 0-3, PCP 0-6; values are floats (half-points kept). "
   "OSP auditor item = 1 if the supervisor can remove, prosecute or black-list the external auditor (2019 5.5a-c), 0 if none; "
   "osp_auditor_prosecute_only uses 5.5b alone. Multi-authority answers in 11.8a-c take the maximum authority score; "
   "osp_min_authority takes the minimum. If a respondent left a whole item block unanswered, every component from that block is missing; "
   "'Not applicable' and 'Do not know' answers are missing; for X-marked checkbox items, a blank cell inside an answered block is 0. "
   "Authority-coded (11.8a-c) and Yes/No items are missing when blank.")
REGIONAL_NOTE = ("BRSS reports the regional supervisor (BCEAO / WAEMU Banking Commission) for this member; "
   "values are the regional answer and are identical across all eight WAEMU members, so they are not independent country observations.")
REGIONAL = {c: REGIONAL_NOTE for c in ["BEN","BFA","CIV","GNB","MLI","NER","SEN","TGO"]}
SPECIAL = {
 "XKX": "Kosovo is a separate BRSS jurisdiction (Central Bank of the Republic of Kosovo); coded as reported.",
 "TWN": "Taiwan is reported as 'Taiwan, China' (Financial Supervisory Commission); coded as reported.",
 "PSE": "West Bank and Gaza reported by the Palestine Monetary Authority; coded as reported.",
 "ATG": "Agency reported is the national Financial Services Regulatory Commission, not the ECCB; coded as reported.",
 "JAM": "Jamaica appears only in the 2021-04-26 revision; absent from the 2019-11-04 release.",
 "HKG": "Hong Kong reported as the Hong Kong Monetary Authority.",
}
NOT_IN_BRSS = {"CMR","CAF","TCD","COG","GNQ","GAB","GRD","LCA","VCT","DMA","KNA"}
CEMAC = {"CMR","CAF","TCD","COG","GNQ","GAB"}
ECCB = {"GRD","LCA","VCT","DMA","KNA"}
INDEX_COLS = ["osp", "osp_auditor_prosecute_only", "osp_min_authority", "indep", "pcp"]
INDEX_TO_BRSS_COL = {
 "osp": "osp_official_supervisory_power",
 "osp_auditor_prosecute_only": "osp_auditor_prosecute_only",
 "osp_min_authority": "osp_min_authority",
 "indep": "independence_supervisory_authority",
 "pcp": "pcp_prompt_corrective_power",
}

def val(v):
    return "" if v is None else float(v)

def miss_note(r):
    out = []
    for k, lab in [("osp","OSP"),("indep","independence"),("pcp","PCP")]:
        if r[k] is None:
            m = r["miss"].get(k) or []
            out.append(f"{lab} blank" + (f" (missing items: {', '.join(m)})" if m else ""))
    return out

def notes_for(iso, r):
    n = [RULES_NOTE]
    if iso in REGIONAL: n.append(REGIONAL[iso])
    if iso in SPECIAL: n.append(SPECIAL[iso])
    if r: n += miss_note(r)
    return " ".join(n)

# 1. per-jurisdiction file
out1 = []
for r in rows:
    iso = r["iso3"]
    out1.append({
        "iso3": iso,
        "country_name_in_source": r["country_name_in_source"],
        "brss_wave": WAVE,
        "osp_official_supervisory_power": val(r["osp"]),
        "independence_supervisory_authority": val(r["indep"]),
        "pcp_prompt_corrective_power": val(r["pcp"]),
        "osp_auditor_prosecute_only": val(r["osp_auditor_prosecute_only"]),
        "osp_min_authority": val(r["osp_min_authority"]),
        "index_source": "constructed",
        "notes": notes_for(iso, r),
    })
pd.DataFrame(out1).to_csv("data/brss_supervision.csv", index=False, quoting=csv.QUOTE_MINIMAL)

# 2. by economy-survey-year
g = pd.read_csv("data/global_sbfn.csv")
a = pd.read_csv("data/processed/appendix_a_sbfn_status.csv")
# name -> ISO3 for the primary sample (manual mapping, checked against BRSS names)
PRIM = {"Albania":"ALB","Armenia":"ARM","Azerbaijan":"AZE","Bangladesh":"BGD","Belarus":"BLR",
 "Bosnia and Herzegovina":"BIH","Bulgaria":"BGR","Croatia":"HRV","Cyprus":"CYP","Czechia":"CZE",
 "Egypt":"EGY","Estonia":"EST","Georgia":"GEO","Greece":"GRC","Hungary":"HUN","India":"IND",
 "Indonesia":"IDN","Italy":"ITA","Jordan":"JOR","Kazakhstan":"KAZ","Kosovo":"XKX",
 "Kyrgyz Republic":"KGZ","Latvia":"LVA","Lebanon":"LBN","Lithuania":"LTU","Malta":"MLT",
 "Moldova":"MDA","Mongolia":"MNG","Montenegro":"MNE","Morocco":"MAR","North Macedonia":"MKD",
 "Peru":"PER","Philippines":"PHL","Poland":"POL","Portugal":"PRT","Romania":"ROU","Russia":"RUS",
 "Serbia":"SRB","Slovak Republic":"SVK","Slovenia":"SVN","Tajikistan":"TJK","Timor-Leste":"TLS",
 "Tunisia":"TUN","Türkiye":"TUR","Ukraine":"UKR","Uzbekistan":"UZB","West Bank And Gaza":"PSE"}
out2 = []
def add(sample, label, iso, year, extra):
    r = by_iso.get(iso)
    row = {"sample": sample, "country_survey_label": label, "iso3": iso, "survey_year": year,
           "osp_official_supervisory_power": "", "independence_supervisory_authority": "",
           "pcp_prompt_corrective_power": "", "osp_auditor_prosecute_only": "", "osp_min_authority": ""}
    if r:
        row["osp_official_supervisory_power"] = val(r["osp"])
        row["independence_supervisory_authority"] = val(r["indep"])
        row["pcp_prompt_corrective_power"] = val(r["pcp"])
        row["osp_auditor_prosecute_only"] = val(r["osp_auditor_prosecute_only"])
        row["osp_min_authority"] = val(r["osp_min_authority"])
        note = notes_for(iso, r)
    else:
        if iso in CEMAC:
            note = "Not covered: CEMAC member; supervised by the regional COBAC, which is absent from the BRSS 2019 roster. No values copied."
        elif iso in ECCB:
            note = "Not covered: ECCB member; ECCB is a regional supervisor and the country is absent from the BRSS 2019 roster. No values copied."
        else:
            note = "Not covered: jurisdiction absent from the BRSS 2019 roster."
    if extra: note = (extra + " " + note).strip()
    row["notes"] = note
    out2.append(row)

for r in g.itertuples():
    add("global", r.country_survey_label, r.iso3, r.survey_year,
        f"Sample year {r.survey_year} from global_sbfn.csv; BRSS 2019 values (as of 2016) applied without year adjustment.")
for r in a.itertuples():
    m = re.match(r"^(.*?)(\d{4})$", r.country_survey_label)
    name, yr = m.group(1), int(m.group(2))
    iso = PRIM[name]
    add("primary", r.country_survey_label, iso, yr,
        f"Name '{name}' mapped to ISO3 {iso}. Sample year {yr} from appendix_a file; BRSS 2019 values (as of 2016) applied without year adjustment.")
df2 = pd.DataFrame(out2)
df2.to_csv("data/brss_supervision_by_survey.csv", index=False)
print(df2["sample"].value_counts().to_dict())
IDX3 = ["osp_official_supervisory_power","independence_supervisory_authority","pcp_prompt_corrective_power"]
for s in ["global","primary"]:
    sub = df2[df2["sample"]==s]
    num = sub[IDX3].apply(pd.to_numeric, errors="coerce")
    cov = num.notna().all(axis=1)
    anyc = num.notna().any(axis=1)
    print(s, "rows", len(sub), "any index", int(anyc.sum()), "all three", int(cov.sum()),
          "not in BRSS", sub[sub.notes.str.startswith("Not covered")].iso3.tolist())
print("OSP covered:", df2[df2.osp_official_supervisory_power != ""].groupby("sample").size().to_dict())
