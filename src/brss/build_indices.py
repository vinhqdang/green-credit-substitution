import sys, math, re
import pandas as pd

WB = sys.argv[1]          # workbook path
MODE = sys.argv[2] if len(sys.argv) > 2 else "out"

SHEETS = ["05", "10", "11", "12"]
D = {s: pd.read_excel(WB, sheet_name=s, header=None) for s in SHEETS}
GEN = pd.read_excel(WB, sheet_name="General")
name_to_iso = dict(zip(GEN.iloc[:, 0].astype(str), GEN.iloc[:, 1].astype(str)))
iso_to_name = {v: k for k, v in name_to_iso.items()}
agency = dict(zip(GEN.iloc[:, 1].astype(str), GEN.iloc[:, 2].astype(str)))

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

def cell(sheet, code, country):
    if code not in RI[sheet]:
        raise KeyError(code)
    v = D[sheet].iloc[RI[sheet][code], COLS[sheet][country]]
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return str(v).strip()

def answered(sheet, country):
    """True if the country has any non-blank response anywhere in the sheet block."""
    j = COLS[sheet][country]
    col = D[sheet].iloc[1:, j]
    return col.notna().any()

def x(sheet, code, country):
    """X-mark item: 'X' -> 1, blank -> 0 if the block was answered, else missing."""
    v = cell(sheet, code, country)
    if v == "X":
        return 1
    if answered(sheet, country):
        return 0
    return None

def yn(sheet, code, country):
    v = cell(sheet, code, country)
    if v == "Yes":
        return 1
    if v == "No":
        return 0
    return None

def auth_score(v):
    """BCL coding: BS=1, DIA=0.5, BR/AMC=0.5, C=0, OTH=0; multi-entries take the maximum."""
    if v is None:
        return None
    parts = [p.strip() for p in v.split(";")]
    vals = []
    for p in parts:
        if p == "BS": vals.append(1.0)
        elif p in ("DIA", "BR/AMC"): vals.append(0.5)
        elif p in ("C", "OTH"): vals.append(0.0)
        else: return None
    return max(vals)

MISS = {}
def osp(c):
    parts = []
    # 1. auditor meeting without bank approval (BCL 5.10 -> 2019 5.12): a=No, b or c = Yes
    b5 = cell("05", "Q5_12b_2016", c); c5 = cell("05", "Q5_12c_2016", c)
    if b5 == "X" or c5 == "X":
        parts.append((1, 1))
    else:
        v = x("05", "Q5_12a_2016", c)  # 0 if block answered
        parts.append((1, 0 if v is not None else None))
    # 2. auditors communicate illicit activity (BCL 5.9 -> 2019 5.11)
    parts.append((1, yn("05", "Q5_11_2016", c)))
    # 3. legal action against external auditor (BCL 5.12(b) -> 2019 5.5b)
    parts.append((1, x("05", "Q5_5b_2016", c)))
    # 4. force change of internal organisation (BCL 12.3.2 -> 2019 12.5)
    parts.append((1, yn("12", "Q12_5_2016", c)))
    # 5. off-balance sheet items disclosed to supervisors (BCL 10.5(b) -> 2019 10.7b)
    parts.append((1, x("10", "Q10_7b_2016", c)))
    # 6. provisions (BCL 11.1(f) -> 2019 11.1f)
    parts.append((1, x("11", "Q11_1f_2016", c)))
    # 7. dividends (BCL 11.1(j) -> 2019 11.1j)
    parts.append((1, x("11", "Q11_1j_2016", c)))
    # 8. bonuses / remuneration (BCL 11.1(k)*2 -> 2019 11.1k)
    parts.append((2, x("11", "Q11_1k_2016", c)))
    # 9-11. resolution powers by authority (BCL 11.5 -> 2019 11.8a/b/c)
    for code, w in [("Q11_8a_2016", 1), ("Q11_8b_2016", 2), ("Q11_8c_2016", 2)]:
        v = auth_score(cell("11", code, c))
        parts.append((w, v))
    labels = ["5.12", "5.11", "5.5b", "12.5", "10.7b", "11.1f", "11.1j", "11.1k", "11.8a", "11.8b", "11.8c"]
    miss = [l for (w, v), l in zip(parts, labels) if v is None]
    MISS["osp"] = miss
    if miss:
        return None
    return sum(w * v for w, v in parts)

def indep(c):
    parts = []
    # political: accountable to legislature (BCL 12.4c -> 2019 12.6c)
    parts.append(x("12", "Q12_6c_2016", c))
    # bank-protection: personal liability of staff (BCL 12.9, Yes=0, No=1 -> 2019 12.12)
    v = yn("12", "Q12_12_2016", c)
    parts.append(None if v is None else 1 - v)
    # fixed term of >=4 years (BCL 12.6/12.6.1 -> 2019 12.9/12.9.1)
    t = yn("12", "Q12_9_2016", c)
    if t == 0:
        parts.append(0)
    elif t == 1:
        yrs = cell("12", "Q12_9_1_2016", c)
        try:
            parts.append(1 if float(yrs) >= 4 else 0)
        except (TypeError, ValueError):
            parts.append(None)
    else:
        parts.append(None)
    MISS["indep"] = [l for v, l in zip(parts, ["12.6c", "12.12", "12.9/12.9.1"]) if v is None]
    if any(v is None for v in parts):
        return None
    return sum(parts)

def pcp(c):
    gate = yn("11", "Q11_4_2016", c)
    if gate is None:
        return None
    if gate == 0:
        return 0
    parts = [x("11", "Q11_1a_2016", c), x("11", "Q11_1f_2016", c),
             x("11", "Q11_1j_2016", c), x("11", "Q11_1k_2016", c), yn("12", "Q12_5_2016", c)]
    MISS["pcp"] = [l for v, l in zip(parts, ["11.1a", "11.1f", "11.1j", "11.1k", "12.5"]) if v is None]
    if any(v is None for v in parts):
        return None
    # BCL: 11.3 * [11.1(a) + 11.1(f) + 11.1(j) + 2*11.1(k) + 12.3.2]
    return parts[0] + parts[1] + parts[2] + 2 * parts[3] + parts[4]

def row_for(country):
    MISS.clear()
    r = {"osp": osp(country), "indep": indep(country), "pcp": pcp(country)}
    r["miss"] = {k: list(MISS.get(k, [])) for k in ["osp", "indep", "pcp"]}
    return r

rows = []
for name in COLS["11"].keys():
    if name not in name_to_iso:
        continue
    iso = name_to_iso[name]
    r = row_for(name)
    rows.append(dict(iso3=iso, country_name_in_source=name, agency=agency.get(iso, ""), **r))
df = pd.DataFrame(rows)
df.to_pickle(MODE + ".pkl")
import json
json.dump(rows, open(MODE + ".json", "w"), default=str, indent=1)
print(df.shape)
print(df[["osp", "indep", "pcp"]].notna().sum().to_dict())
print(df[["osp", "indep", "pcp"]].describe().loc[["min", "max"]].to_string())
print("names in sheet not in General:", [n for n in COLS["11"] if n not in name_to_iso])
