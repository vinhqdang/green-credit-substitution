import sys, math, re, json, unicodedata
import pandas as pd

WB = sys.argv[1]          # workbook path
MODE = sys.argv[2] if len(sys.argv) > 2 else "out"

SHEETS = ["05", "10", "11", "12"]
D = {s: pd.read_excel(WB, sheet_name=s, header=None) for s in SHEETS}
GEN = pd.read_excel(WB, sheet_name="General")
name_to_iso = dict(zip(GEN.iloc[:, 0].astype(str), GEN.iloc[:, 1].astype(str)))
agency_by_name = dict(zip(GEN.iloc[:, 0].astype(str), GEN.iloc[:, 2].astype(str)))

# The General sheet has no code for Curaçao (blank cell) and lists the Euro Area
# as '_EA', which is not a jurisdiction and is dropped.
ISO_FIX = {unicodedata.normalize("NFC", "Curaçao"): "CUW"}
EXCLUDE_ISO = {"_EA"}

def row_index(sheet):
    d = D[sheet]
    m = {}
    for i in range(len(d)):
        k = str(d.iloc[i, 0]).strip()
        if k and k != "nan":
            m.setdefault(k, i)
    return m

RI = {s: row_index(s) for s in SHEETS}
COLS = {s: {str(D[s].iloc[0, j]).strip(): j for j in range(2, D[s].shape[1])} for s in SHEETS}

# Item blocks: all answer rows (marks, N/A, DK, 'none of the above') of one question.
BLOCKS = {
    "5.5":  ("05", r"^Q5_5[A-Za-z]+_2016$"),
    "5.12": ("05", r"^Q5_12[A-Za-z]+_2016$"),
    "10.7": ("10", r"^Q10_7[A-Za-z]+_2016$"),
    "11.1": ("11", r"^Q11_1[A-Za-z]+_2016$"),
    "11.8": ("11", r"^Q11_8[a-f]_2016$"),
    "12.6": ("12", r"^Q12_6[A-Za-z]+_2016$"),
}
BLOCK_ROWS = {
    k: [i for i in range(len(D[s])) if re.match(p, str(D[s].iloc[i, 0]).strip())]
    for k, (s, p) in BLOCKS.items()
}
# Not-applicable / do-not-know answer codes inside each block
NA_DK = {
    "5.5": ["Q5_5na_2016", "Q5_5dk_2016"],
    "5.12": ["Q5_12na_2016", "Q5_12dk_2016"],
    "10.7": ["Q10_7na_2016", "Q10_7dk_2016"],
    "11.1": ["Q11_1na_2016", "Q11_1dk_2016"],
    "12.6": ["Q12_6na_2016", "Q12_6dk_2016"],
}

def cell(sheet, code, country):
    if code not in RI[sheet]:
        raise KeyError(code)
    v = D[sheet].iloc[RI[sheet][code], COLS[sheet][country]]
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return str(v).strip()

def block_answered(block, country):
    """True if the respondent left at least one cell in the block marked (any answer, including N/A or DK)."""
    sheet = BLOCKS[block][0]
    j = COLS[sheet][country]
    return any(pd.notna(D[sheet].iloc[i, j]) for i in BLOCK_ROWS[block])

def x_item(block, codes, country):
    """X-mark item. 1 if any code in `codes` is marked. Missing if the block's N/A or DK is marked
    or the whole block is unanswered. Otherwise 0 (a blank cell inside an answered block is 0)."""
    sheet = BLOCKS[block][0]
    if any(cell(sheet, c, country) == "X" for c in codes):
        return 1
    if any(cell(sheet, c, country) == "X" for c in NA_DK[block]):
        return None
    if block_answered(block, country):
        return 0
    return None

def yn(sheet, code, country):
    v = cell(sheet, code, country)
    if v == "Yes":
        return 1
    if v == "No":
        return 0
    return None   # 'Not applicable', 'Do not know' and blank are all missing

def auth_score(v, rule):
    """BCL coding: BS=1, DIA=0.5, BR/AMC=0.5, C=0, OTH=0. Multi-entries: max (rule='max') or min (rule='min')."""
    vals = []
    for p in [p.strip() for p in v.split(";")]:
        if p == "BS": vals.append(1.0)
        elif p in ("DIA", "BR/AMC"): vals.append(0.5)
        elif p in ("C", "OTH"): vals.append(0.0)
        else: return None
    return max(vals) if rule == "max" else min(vals)

def auth_item(code, country, rule):
    """11.8 authority code. A blank cell means no answer and is missing (the blank-is-0 rule applies only to X items)."""
    v = cell("11", code, country)
    if v is None:
        return None
    return auth_score(v, rule)

def osp_parts(c, aud="any", auth="max"):
    """Return [(label, weight, value)] for the official supervisory power index (0-14)."""
    aud_codes = ["Q5_5a_2016", "Q5_5b_2016", "Q5_5c_2016"] if aud == "any" else ["Q5_5b_2016"]
    return [
        # 1. auditor meeting without bank approval (BCL 5.10 -> 2019 5.12): a=No, b or c = Yes
        ("5.12", 1, x_item("5.12", ["Q5_12b_2016", "Q5_12c_2016"], c)),
        # 2. auditors communicate illicit activity (BCL 5.9 -> 2019 5.11)
        ("5.11", 1, yn("05", "Q5_11_2016", c)),
        # 3. power to act against the external auditor (BCL 5.12(b) -> 2019 5.5a/b/c or 5.5b only)
        ("5.5", 1, x_item("5.5", aud_codes, c)),
        # 4. force change of internal organisation (BCL 12.3.2 -> 2019 12.5)
        ("12.5", 1, yn("12", "Q12_5_2016", c)),
        # 5. off-balance sheet items disclosed to supervisors (BCL 10.5(b) -> 2019 10.7b)
        ("10.7b", 1, x_item("10.7", ["Q10_7b_2016"], c)),
        # 6. provisions (BCL 11.1(f) -> 2019 11.1f)
        ("11.1f", 1, x_item("11.1", ["Q11_1f_2016"], c)),
        # 7. dividends (BCL 11.1(j) -> 2019 11.1j)
        ("11.1j", 1, x_item("11.1", ["Q11_1j_2016"], c)),
        # 8. bonuses / remuneration (BCL 11.1(k)*2 -> 2019 11.1k)
        ("11.1k", 2, x_item("11.1", ["Q11_1k_2016"], c)),
        # 9-11. resolution powers by authority (BCL 11.5 -> 2019 11.8a/b/c)
        ("11.8a", 1, auth_item("Q11_8a_2016", c, auth)),
        ("11.8b", 2, auth_item("Q11_8b_2016", c, auth)),
        ("11.8c", 2, auth_item("Q11_8c_2016", c, auth)),
    ]

def combine(parts):
    miss = [l for l, w, v in parts if v is None]
    if miss:
        return None, miss
    return sum(w * v for l, w, v in parts), miss

def osp(c, aud="any", auth="max"):
    return combine(osp_parts(c, aud, auth))

def indep(c):
    parts = []
    # political: accountable to legislature (BCL 12.4c -> 2019 12.6c)
    parts.append(("12.6c", x_item("12.6", ["Q12_6c_2016"], c)))
    # bank-protection: personal liability of staff (BCL 12.9, Yes=0, No=1 -> 2019 12.12)
    v = yn("12", "Q12_12_2016", c)
    parts.append(("12.12", None if v is None else 1 - v))
    # fixed term of >=4 years (BCL 12.6/12.6.1 -> 2019 12.9/12.9.1)
    t = yn("12", "Q12_9_2016", c)
    if t == 0:
        val = 0
    elif t == 1:
        try:
            val = 1 if float(cell("12", "Q12_9_1_2016", c)) >= 4 else 0
        except (TypeError, ValueError):
            val = None
    else:
        val = None
    parts.append(("12.9/12.9.1", val))
    miss = [l for l, v in parts if v is None]
    if miss:
        return None, miss
    return sum(v for l, v in parts), miss

def pcp(c):
    gate = yn("11", "Q11_4_2016", c)
    if gate is None:
        return None, []
    if gate == 0:
        return 0, []
    parts = [("11.1a", x_item("11.1", ["Q11_1a_2016"], c)),
             ("11.1f", x_item("11.1", ["Q11_1f_2016"], c)),
             ("11.1j", x_item("11.1", ["Q11_1j_2016"], c)),
             ("11.1k", x_item("11.1", ["Q11_1k_2016"], c)),
             ("12.5", yn("12", "Q12_5_2016", c))]
    miss = [l for l, v in parts if v is None]
    if miss:
        return None, miss
    # BCL: 11.3 * [11.1(a) + 11.1(f) + 11.1(j) + 2*11.1(k) + 12.3.2]
    v = dict(parts)
    return v["11.1a"] + v["11.1f"] + v["11.1j"] + 2 * v["11.1k"] + v["12.5"], miss

def row_for(country):
    o, om = osp(country)
    o_pros, _ = osp(country, aud="prosecute")
    o_min, _ = osp(country, auth="min")
    i, im = indep(country)
    p, pm = pcp(country)
    return {"osp": o, "osp_auditor_prosecute_only": o_pros, "osp_min_authority": o_min,
            "indep": i, "pcp": p,
            "miss": {"osp": om, "indep": im, "pcp": pm}}

rows = []
for name in COLS["11"].keys():
    if name not in name_to_iso:
        continue
    raw = name_to_iso[name]
    iso = ISO_FIX.get(unicodedata.normalize("NFC", name), raw)
    if iso in EXCLUDE_ISO:
        continue
    r = row_for(name)
    rows.append(dict(iso3=iso, country_name_in_source=name, agency=agency_by_name.get(name, ""), **r))
df = pd.DataFrame(rows)
df.to_pickle(MODE + ".pkl")
json.dump(rows, open(MODE + ".json", "w"), default=str, indent=1)
print(df.shape)
print(df[["osp", "osp_auditor_prosecute_only", "osp_min_authority", "indep", "pcp"]].notna().sum().to_dict())
print(df[["osp", "osp_auditor_prosecute_only", "osp_min_authority", "indep", "pcp"]].describe().loc[["min", "max"]].to_string())
print("names in sheet not in General:", [n for n in COLS["11"] if n not in name_to_iso])
