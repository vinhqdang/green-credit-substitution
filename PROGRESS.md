# Progress log

**Internal note (not for the manuscript/commit history):** this round of processing (review
passes, the new Section 6 macro event-study, and the subsequent edits) was run under a Claude
session tied to the RMIT account/affiliation, not BUV. Flagging here so this can be revisited --
e.g. to check whether anything needs reconciling against RMIT's own AI-use or institutional
policies before submission, given the paper's corresponding author is listed under BUV.

## Status: SUBMITTED to Climate Policy (Taylor & Francis), 2026-12-16 -- under editorial assessment

**Submitted to Climate Policy, 2026-12-16.** Research Article. The author submitted it on the
Taylor & Francis portal after the JDE transfer (the site was briefly down earlier the same day).
- Title: "Green on Paper? Sustainable Banking Guidelines, Credit to Polluters and Firms' Green
  Investment in Emerging Economies".
- Running head: "Green banking guidelines and credit to polluters".
- Keywords (comma-separated): green banking policy, climate finance policy, policy evaluation,
  credit allocation, pollution-intensive industries, staggered difference-in-differences.
- Classification categories, suggested in this order: climate or green finance, policy evaluation,
  developing or emerging economies, financial regulation. The author picked from the portal list.
- Abstract: 253 words, pasted verbatim from the PDF. An aims-and-scope statement of about 190
  words was supplied (field limit 300).
- Files: anonymised and author versions, supplement, cover letter, LaTeX zip with references.bib,
  Figure1.tif and Figure2.tif. All were built from commit 8bc68af (latex/submission_climate_policy/).
- No Open Select (no APC). No fees.
- Review model: double-anonymous, one referee.
Open items after submission:
- Make the GitHub repository private during review if strict anonymity matters.
- Delete the shared Google Drive copy of the WBES file.
- Watch for the editor's decision. On a desk rejection, record the reasons here.


**Climate Policy (decided 2026-12-15).** The author chose to accept Taylor & Francis's transfer
offer to Climate Policy now, while WBES access for the re-analysis is pending. Prepared:
`latex/cover_letter_climate_policy.tex` (new letter; names the JDE transfer), a 'Key policy
insights' block of four bullets after the abstract in `latex/manuscript.tex` (claims taken from
the abstract, results and discussion only), the Table S7 stage-label correction (Bangladesh 2022,
India 2022, Peru 2023, Philippines 2023 and Tunisia 2020 now match `data/sbfn_stage_primary.csv`,
with a note that Tunisia's stage comes from the later 2021 report), and
`latex/make_submission_files.py` now writes `latex/submission_climate_policy/` (gitignored).
Length: about 3,550 words of body text plus a 192-word abstract and about 920 words of references,
well under the 7,000-word research-article limit. NOT verified, because tandfonline.com refuses
automated fetches: whether Key policy insights are required and their format, abstract limit,
reference style, review model (single or double anonymised), and the exact transfer procedure.
The author should check these on the Instructions for Authors page before the final submit.
Open issue: the abstract says bank credit is associated with 13-percentage-point higher adoption
right after naming both samples, but the 13 pp figure is the primary (41-economy) sample's only;
the Key policy insights and the cover letter were worded to avoid this, the abstract is unchanged.
Still open: biographical notes, AI-use wording.


**Rejection 4 -- Journal of Development Effectiveness (2026-12-14).** Resubmitted after the
2026-10-06 administrative return, then desk-rejected without review. Stated reason: the topic is
relevant, but 'its overall focus and contribution would be better suited to a more general or
specialised economics journal', and the paper 'does not sufficiently engage with the specific
scope and readership of JDEFF, which focuses on research examining the effectiveness and impact
of development interventions'.

| # | Journal | Date | Reason given |
|---|---|---|---|
| 1 | Economic Systems | 2026-09 | Two prose errors on identification (since fixed); construct validity; interpretation outruns evidence |
| 2 | Borsa Istanbul Review | 2026-09 | Form letter, capacity |
| 3 | Environment and Development Economics | 2026-10-01 | Contribution insufficient relative to the existing literature |
| 4 | Journal of Development Effectiveness | 2026-12-14 | Outside scope: not an impact evaluation of a development intervention |

**Reading.** The JDE framing as a policy evaluation did not persuade an impact-evaluation
journal, most likely because the firm-level design has no counterfactual for SBFN adoption; only
the country-level event study is an evaluation design in that journal's sense. The editors
pointed back to general or specialised economics journals. EDE's objection (thin contribution)
has not been addressed by any change made since: retargeting and reframing alter presentation,
not the increment over the literature.

**Options (not yet agreed with the authors):**
1. A lower-bar, no-fee specialised economics journal with firm-level WBES precedent: Review of
   Development Economics (Wiley, hybrid; has published an Enterprise Surveys low-carbon-transition
   paper). Revert to the economics framing of the EDE version (precision of the null), not the
   JDE evaluation framing. Verify RDE's submission fee and length limit before preparing files.
2. Other no-fee options from the 2026-09-09 shortlist: Emerging Markets Finance and Trade,
   Business Strategy and the Environment, Journal of Environmental Management, Energy Policy.
3. Strengthen the substance before another submission (graded SBFN stage instead of a binary
   indicator, a supervision-specific capacity measure, or an extensive-margin test of who obtains
   credit). Needs the WBES microdata, which is not in this repository.

### Chosen 2026-12-15: option 3, strengthen the substance

**Analysis code written 2026-12-15; independently reviewed twice and fixed the same day; not yet run on real data.**
Second-review fixes: D3 skips (no longer exits) when bins are too thin; Webb vs Rademacher
weights chosen by the switcher count (g_var only reported); ISIC revision detected by counting
firms in revision-specific divisions within the WBES universe (Rev. 4: 10-14, 41-43, 46-47, 49,
53, 56, 58-59, 79; Rev. 3.1: 34-37, 64, 72), 90% majority rule, results written to
`isic_revision_by_survey.csv` with a warning for unknown surveys of SBFN members; the
no-variation economy drop applies only to logits with country FE; sbfn_active is NaN when the
survey year is missing. On real data, check how many surveys come out 'unknown' before trusting D1-D5.
`src/check_wbes_variables.py` (run first on the downloaded files: confirms the variables exist),
`src/build_credit_allocation_dataset.py`, `src/analysis_sbfn_stage.py` (S1-S4),
`src/analysis_supervision.py` (B1-B2), `src/analysis_credit_allocation.py` (C1-C5, D1-D5),
`data/dirty_industry_isic.csv` (Mani and Wheeler 1998 dirty industries mapped to ISIC Rev. 3.1
divisions 21, 24, 26, 27; variant adds 23). Smoke-tested end to end only on synthetic data
(`python3 tests/make_synthetic_wbes.py --smoke`, which writes to a temporary directory, never to
data/); those coefficients mean nothing.

**Design upgrade for the credit-allocation test (D1-D5).** Bank credit (k8) is asked in every
WBES wave, not only the Green Economy waves, so the credit-allocation test uses all 2006-2026
waves in the standardized core file. D2 adds country x dirty-sector fixed effects, so the
dirty-versus-clean credit gap is compared within the same economy before and after it joins
SBFN: a firm-level triple difference, i.e. the counterfactual the JDE editors found missing.
D3 is the matching event study (adoption year its own bin, -1 reference) to check pre-trends.
With few economies surveyed both before and after adoption, inference uses a wild cluster
bootstrap. Whether there are enough such economies is unknown until the data arrive.

Three new analyses, each answering a stated weakness rather than reframing it:

1. **Graded SBFN progression (dose-response).** Replace the binary member indicator with the
   network's own progression stage at the survey year, coded for all 61 global-sample members
   (primary sample already coded, Table S7). Estimate credit x stage, and credit x stage dummies
   to test the threshold reading the Discussion leaves open, with country fixed effects on the
   global sample. Answers: 'binary coding misses a graded process' (Limitation 2).
2. **Supervision-specific capacity.** Replace WGI regulatory quality with banking-supervision
   indices from the World Bank Bank Regulation and Supervision Survey (2019 wave; official
   supervisory power, supervisory independence). Re-run the H3 triple interaction. Answers
   Limitation 5.
3. **Credit allocation, link 3 of the theory of change.** Make credit access (and, where the
   survey has them, loan application and rejection) the outcome, and test whether firms in
   pollution-intensive sectors (Mani and Wheeler dirty-industry list, mapped to ISIC 2-digit)
   are less likely to hold credit in SBFN economies: credit ~ dirty x SBFN + controls + country
   FE. This is the link the paper currently says it cannot observe; a result either way locates
   where the chain breaks, which is the contribution EDE found missing.

**Manuscript revised 2026-12-16 for Climate Policy.** New Section 5 (credit allocation, H5,
Table 1), stage and supervision checks in Section 6 robustness and Supplementary Tables S9-S11,
rewritten abstract, Key policy insights, discussion, conclusion, limitations and cover letter;
references Mani-Wheeler 1998, Barth-Caprio-Levine 2004, Anginer et al. 2019, Roodman et al. 2019
added (DOIs or issuing records checked). Two independent reviews (results; text against the result
CSVs) done and their findings applied: causal wording softened ('no evidence that adoption changed
which firms hold credit'), pre-trend test described as weak (far-pre bin pools never-adopters),
7+ event bin attributed to India, abstract and conclusion 159-economy and 13-pp scope fixed.
Pre-existing inconsistency found and now disclosed in the text: the global sample codes Angola
2024, Papua New Guinea 2024 and Tanzania 2023 (joined in the survey year) as adopters, while the
paper said 'joined before'. About 6,750 words including references and tables. Remaining before
the final submit: author bios, AI-use wording, the author's check of the Instructions for Authors.

**Full re-analysis run 2026-12-16 (core file: November 11, 2026 standardized release, same 471
surveys and 292,314 firms as the manuscript's).** The global sample rebuilds exactly: 100,115
firms, 162 labels (61 SBFN, 101 not), 89,797 complete cases. Those complete cases span 159
economies, not 162 (Indonesia has no k8, Bangladesh no sector, Taiwan no WGI): the abstract and
introduction say '89,797 firms in 162 economies' and need fixing; the results table already says 159.
- S1-S4 (stage, 157 economies): credit x stage null (0.12, p=0.25; conservative p=0.26); stage
  groups non-monotone (Preparation -0.38, Developing +0.90, Advancing ns, Consolidating -0.26).
- B1-B2 global (120-126 economies): every credit x SBFN x supervision term null (p 0.07-0.91);
  PCP flips sign between samples, confirming the primary-sample PCP result is an artefact.
- C1-C5 (green waves, cross-section, ~38,000 manufacturing firms, ~160 economies): dirty x SBFN
  on credit null and positive (C1 0.14, p=0.12); loan applications null.
- D1-D5 (all waves 2006-2026, 123,153 manufacturing firms, 181 economies, 52 switchers):
  D2 main dirty x sbfn_active = +0.022 (CRV1 p=0.06; wild p=0.21, 95% CI [-0.004, +0.049]) on a
  base credit rate of 0.40. The policy's theory predicts a negative sign; reductions in dirty
  firms' relative credit access larger than about 0.4 pp are ruled out. D4 (petroleum) same.
  D5 loan applications +0.002, CI [-0.012, +0.015]. D3 event study: pre_far 0.005 (p=0.79), no
  pre-trend; 1-3 and 4-6 years null; 7+ years +0.044 (CRV1 p=0.03, not bootstrapped).
Reading: banks in adopting economies do not move credit away from pollution-intensive firms. This
locates where the theory of change breaks: at the credit-allocation link, before firms' green
investment. Not yet in the manuscript; results unreviewed by an independent reviewer.

**Data received 2026-12-16 (partial).** The author uploaded the ECA-MENA combined file, the
Productivity Database (November 11, 2026 version, newer than the one used for the manuscript) and
the Bangladesh, India, Indonesia and Peru country files (in gitignored `raw_data/`). Still missing:
the Comprehensive core file (needed for the global sample, S1-S4, C1-C5, D1-D5); Philippines 2023
and Timor-Leste 2021 are optional. Replication check: the primary sample rebuilds to 28,042 firms
in 41 economies and the credit AME is 0.1295, as in the manuscript. Indonesia 2023 has no k8; its
credit item is k82, coded 1-4, so the old build left Indonesia's credit variable missing: check
whether the manuscript's 162-economy complete-case count really includes Indonesia.
`data/processed/supervision_focal.csv` holds the primary-sample B1-B2 results only (36 economies,
6 SBFN members; Belarus, Egypt, Estonia, Kazakhstan, Malta, Mongolia, Uzbekistan lack BRSS
values). OSP and independence interactions are null. The large PCP triple interaction (-1.24) is
not interpretable: five of the six members score the maximum 6 and only Morocco differs. Rerun
once the global sample exists.

**Blocker: the WBES microdata are not in this repository or on this machine** (`raw_data/` was
never committed, and the cloud container was replaced). Needed, at the paths the build scripts
read:
- `raw_data/cross_economy/green_economy_eca_mena/combined WBES_ECA MENA_2020.dta`
- `raw_data/cross_economy/standardized_core/New_Comprehensive_July_28_2026.dta`
- `raw_data/cross_economy/Productivity Database/Firm Level Factor Ratios_Data_and_Documentation.zip`
- optional: the six `raw_data/green_economy_other/WBES_*_Data/*-full-data.dta` files.
WBES terms forbid redistribution, so these must never be committed (already gitignored).

Work that does not need the microdata (SBFN stage coding, BRSS indices, the dirty-industry
mapping) started 2026-12-15.

**Built 2026-12-15; independently reviewed and fixed the same day (see 'Review outcome' below):**

- `data/sbfn_stage_global.csv` (61 global-sample members), from `src/build_sbfn_stage.py`.
  Ordinal 1 Commitment, 2 Formulating (Preparation); 3 Developing, 4 Advancing
  (Implementation); 5 Consolidating, 6 Mainstreaming (Maturing). 58 coded, 3 blank (Albania2025,
  Angola2024, Papua New Guinea2024). Sources: the 2021 overall matrix (as reproduced in the
  Ghana country progress report, Figure 1) for 2022-2023 surveys, and the 2024 Global Progress
  Brief (Figure 3, data to February 2024) for 2024-2026 surveys; the 2025 report gives only
  counts by stage, no names. Caveat: stages can be 1.5-2.5 years older than the survey.
- **Table S7 errors (corrected 2026-12-15).** A first comparison against the 2021 matrix wrongly
  suggested seven economies were miscoded; that matrix post-dates the 2019-2020 surveys. Recoding
  against the report in force at each survey (`src/build_sbfn_stage_primary.py` ->
  `data/sbfn_stage_primary.csv`; 2018 and 2019 SBFN reports plus the 2021 matrix) confirms
  Egypt, Georgia, Jordan, Kyrgyz Republic, Mongolia, Morocco and Türkiye as originally coded, and
  the Section 2 sentence about them is correct. The real errors are three rows: Peru 2023 and
  Philippines 2023 are Developing, not Advancing (the old table took a pillar-level stage), and
  Tunisia 2020, labelled 'Unverified', is Commitment but only from the later 2021 matrix
  (after_survey=1). Fix Table S7 before the next submission. The regressions used the binary
  indicator, so no estimate changes. Caveats: the 2018 report uses a different five-level
  framework of which only 'Initiating' maps explicitly (to Commitment), so conservative-rule
  values for Georgia and Jordan rest on that single label; 'First Movers' in the 2019 report is
  mapped to 5 by position but affects no row.
- `data/brss_supervision.csv` and `data/brss_supervision_by_survey.csv`, from
  `src/build_brss_supervision.py` (scripts in `src/brss/`) and the public workbook committed at
  `data/external/brss_2019_public_release_2021-04-26.xlsx` (World Bank, CC BY 4.0). Three
  indices **constructed** with Barth-Caprio-Levine definitions mapped onto the renumbered 2019
  questionnaire: official supervisory power (0-14), supervisory independence (0-3), prompt
  corrective power (0-6). The World Bank publishes no composite, so the item mapping is ours and
  is the main thing under review. Values describe 2016 and are applied to every survey year.
  Coverage, all three indices: global 115 of 162, primary 39 of 47. Two primary-sample SBFN
  adopters (Egypt, Mongolia) are not in the BRSS, so a primary-sample H3 test on BRSS rests on
  six adopters; the global sample is where this measure has power.
- Both ported scripts reproduce the agents' CSVs byte for byte.

**Review outcome (2026-12-15).** An independent reviewer re-read both source figures as page
images and recomputed every BRSS index from the workbook.
- SBFN stages: all 61 rows correct, no coding errors. Added a conservative variant
  (`stage_*_conservative`) that uses only reports published before 1 January of the survey year,
  because the 2024 Brief appeared in April 2024: 46 rows non-blank; 14 of the 18 survey-2024 rows
  differ from the main coding (9 blank, 5 one stage lower). Use it as a robustness check.
  `page` renamed `pdf_page`, `printed_page` added.
- BRSS fixes applied: values now floats (the old `int()` dropped legitimate half-points, e.g.
  Ireland 8.5, Tunisia 12.5); the auditor component is now 'any of 5.5a-c' (remove, prosecute or
  black-list the auditor), matching BCL's wording, with the old prosecute-only version kept as
  `osp_auditor_prosecute_only` (78 jurisdictions differ); multi-authority answers keep the
  maximum, with a minimum-rule variant `osp_min_authority` (32 differ); an entirely unanswered
  X-marked block, and 'Not applicable' or 'Do not know', are now missing rather than 0, while
  blank authority-coded (11.8) and Yes/No items stay missing; Curaçao given CUW, Euro Area row
  dropped (160 jurisdictions). Coverage of all three indices: global 114 of 162, primary 39 of 47.
- Re-running both scripts from scratch reproduces the committed CSVs exactly.

## Status (superseded above): JDE submission returned for corrections (2026-10-06), to be resubmitted

**2026-10-06: the JDE editorial office unsubmitted the manuscript** (portal record 261419443)
for two administrative defects, so it is NOT under review and the note below saying 'awaiting
decision' is out of date:
1. The anonymous manuscript contained an Acknowledgements section. Fixed: the section now sits
   inside the `\withauthors` branch of `latex/manuscript.tex`, so only the with-author-details
   copy has it. Both PDFs rebuilt and checked; the upload bundle was regenerated.
2. The corresponding author's email in the portal (`dqvinh87@gmail.com`, which the authors cannot
   edit) differed from the manuscript (`vinh.dq4@buv.edu.vn`). Fixed by changing the manuscript
   and the cover letter to `dqvinh87@gmail.com`; both PDFs and the cover letter were rebuilt and
   checked. The co-author's email is unchanged. Note this makes the corresponding-author address
   a personal Gmail rather than the BUV address; the affiliation line still says BUV.

To resubmit: author dashboard at https://rp.tandfonline.com/dashboard/, find the manuscript,
click 'Resume', and replace the anonymous manuscript, the manuscript with author details and
the cover letter with the rebuilt PDFs in `latex/submission_jde/`.

Original submission note (superseded):

**Submitted 2026-10-02** through the Taylor & Francis submission portal: anonymous manuscript,
manuscript with author details, supplementary material, cover letter, Figure1-6.tif and the
LaTeX source zip, as built by `latex/make_submission_files.py`. Form values: 5,412 words
(inclusive count), 5 tables, 6 figures, abstract 191 words. Manuscript ID not yet recorded; add
it here when the acknowledgement email arrives.

**Open items after submission:**
- The with-author-details manuscript in this repository still has placeholder text under 'Notes
  on contributors' (biographical notes). If that file was uploaded unchanged, the editorial
  office's copy has placeholders too. Reviewers see only the anonymous version, so review is
  unaffected, but the bios must be supplied, at the latest on acceptance.
- The generative-AI declaration was revised to describe actual use (drafting, editing and
  restructuring the text; writing and checking analysis code) but does not name the tool. The
  authors had not confirmed this wording before submission.
- If asked about colour figures, choose colour online only (print colour costs GBP 300 per
  figure).

Next step: nothing until the journal responds. A desk decision is likely within a few weeks.

**Target chosen by the authors: Journal of Development Effectiveness** (Taylor & Francis, with
3ie). Verified: hybrid "Open Select" journal, so publishing via the subscription route costs
nothing; no submission fee found; double-anonymized review; explicit "learning from our
mistakes" policy that welcomes papers reporting no or negative impact. Editors-in-Chief per
3ie's page: Marie Gaarder, Susan W. Parker, Sudhanshu Handa. **Not verified** (T&F pages
returned 403): the word limit, abstract limit and reference style. Check these in the
submission portal before uploading.

**How the paper was redirected (no new analysis):** reframed as an evaluation of SBFN adoption
against the policy's own theory of change.
- New title: "Credible on Paper? Evaluating the Effect of Green Banking Policy on Firms' Green
  Investment in Emerging Economies".
- New 148-word abstract in evaluation terms; keywords now include policy evaluation, theory of
  change and staggered difference-in-differences.
- Introduction: opens with the gap between SBFN's output monitoring and firm outcomes;
  contributions restated as evaluation contributions.
- New Section 2.1 "The policy's theory of change and what this evaluation tests": a five-link
  chain (adoption, bank response, credit allocation, firm response, aggregate outcome). The paper
  tests link 4 (Section 5) and link 5 (Section 6), and states plainly that links 2 and 3 are not
  observed, so a firm-level null cannot locate where the chain breaks.
- Section 6 renamed from "Supplementary evidence..." to "Evaluating the aggregate outcome: a
  staggered-adoption event study"; opening paragraph tied to link 5.
- New Section 7.1 "Lessons for policy and for evaluation": outcome indicators alongside output
  indicators; re-field the WBES Green Economy module to allow within-country evaluation;
  firm-side complements to bank-side guidelines (firm-size result flagged as exploratory).
- Manuscript re-anonymized (author block, PDF metadata, repository link withheld); author
  details, ORCIDs, word count, T&F-style disclosure, funding and data-availability statements
  on the separate title page. Cover letter re-addressed to the editors-in-chief and no longer
  discusses earlier submissions.
- (Superseded by the guideline check below.) Counts at that stage: 9,578 words of main text (excluding tables, figures and
  references), **8 tables**, 6 figures. Correction: the EDE submission form was given "6
  tables", which was wrong; the main text had 8 tables then too.

All four files compile cleanly; the compiled manuscript and supplementary PDFs contain no author
identifiers.

### Checked against JDE's instructions for authors (2026-10-02, text supplied by the authors)

The first JDE build failed several stated requirements. Fixed:

- **Length:** limit is 8,000 words *including* abstract, tables, references, captions and notes.
  The build was 12,587. Rewrote the main text from ~10,000 to 3,783 words, moved the variable
  definitions, sample composition and firm-size CATE tables to the supplement, and dropped ten
  peripherally cited references. **Now 5,412 words inclusive** (abstract 195, text 3,783, tables
  488, captions 66, references 880). Every estimate is unchanged.
- **Abstract:** unstructured, max 200 words, and must include a short (max 100 words) statement of
  the practical contribution to policy making. Now 195 words with a 43-word policy statement.
- **Style:** British (-ise) spelling and single quotation marks throughout text, tables and
  captions. Reference titles keep double quotes, as T&F's own Chicago guide requires.
- **References:** T&F Chicago author-date. In-text citations no longer have a comma before the
  year; three-author works list all three names. Reference list is generated from
  `references.bib` by `latex/make_bibliography.py` into `latex/chicago_refs.tex` (full given
  names, title case, place of publication for books), restricted to cited keys (32).
- **Order:** tables (one per page) and figures now follow the references, via `endfloat`.
- **Footer:** removed the elsarticle 'Preprint submitted to Elsevier' footer.
- **Two manuscripts:** `manuscript.pdf` (anonymous) and `manuscript_with_authors.pdf`, both from
  `manuscript.tex`; the second sets `\withauthors` and adds names, affiliations, emails, ORCIDs,
  the repository link and the contributors' notes. The separate `titlepage.tex` was removed as
  redundant.
- **Statements:** acknowledgements, disclosure ('The authors report there are no competing
  interests to declare.'), funding, generative-AI declaration and data availability, in T&F order.
- **Upload bundle:** `python3 latex/make_submission_files.py` writes `latex/submission_jde/`
  (git-ignored): both manuscript PDFs, the supplement, the cover letter, `Figure1.tif` to
  `Figure6.tif` (300 dpi, numbered in manuscript order) and `LaTeX_source_files.zip`, which was
  checked to compile on its own.
- **Supplement:** renumbered S1 to S8 for tables and sections, so main-text references match.
- Main-text counts for the submission form: 5,412 words, 5 tables, 6 figures.

**Still needed from the authors before upload:**

1. **Biographical note for each author** (max 200 words each). The with-authors manuscript has
   marked placeholders under 'Notes on contributors'.
2. **Confirm the generative-AI declaration.** The old wording ('help polish the writing')
   understated actual use, so it now reads that AI tools assisted with drafting, editing and
   restructuring the text and with writing and checking analysis code. T&F's guidance also asks
   authors to name the tool; the statement currently does not.
3. **Colour figures:** colour online is free, colour in print costs GBP 300 per figure. Choose
   online-only colour when asked.
4. Optional: T&F encourages depositing the data in a repository with a DOI (e.g. Zenodo) rather
   than GitHub alone.

Not required: the JDE author reflexivity statement applies to primary data collection in a
low- or middle-income country with no local author. This paper uses secondary WBES data.

CRediT roles for the portal: Quang-Vinh Dang, Conceptualization, Methodology, Software, Formal
analysis, Data curation, Writing -- original draft. Thi-Hong-Hanh Nguyen, Conceptualization,
Investigation, Validation, Writing -- review & editing.

**Rejection 3 -- Environment and Development Economics (2026-10-01).** Manuscript EDE-2026-0765,
submitted 2026-09-09, desk-rejected without review by Jintao Xu, Co-Editor. Stated reason: "The
contribution of the paper to an already large literature is insufficient for further
consideration." **This is the first rejection that names a substantive reason**, and it comes
from a venue whose scope and precedent were verified to fit, so venue mismatch no longer
explains it. Read across all three:

| Journal | Reason given | What it tells us |
|---|---|---|
| Economic Systems | Two prose errors on identification (fixed); construct validity; interpretation outruns evidence | Execution problems, since corrected |
| Borsa Istanbul Review | Form letter, capacity | Nothing specific |
| Environment and Development Economics | Contribution insufficient relative to existing literature | The core finding is not seen as new enough |

The likely reading: the affirmative result (credit access predicts green adoption) is already
well established, and the novel part (no SBFN moderation) is a cross-sectional null on a binary
membership indicator. Editors at novelty-screening journals see a thin increment. Reframing and
retargeting have now been tried; the remaining options change either the venue's screening
criterion or the paper's substance.

**Submitted 2026-09-09** via ScholarOne to *Environment and Development Economics* (Cambridge
University Press): cover letter, title page, manuscript, and supplementary material, per the
"Retargeting to Environment and Development Economics" section below. No funding reported; AI use
declared per the journal's AI-contributions policy.

## Status (superseded above): desk-rejected twice; awaiting a decision on the next target journal

**Rejection 2 -- Borsa Istanbul Review (2026-09).** Submitted as BIR-D-26-02719; desk-rejected
without review by Ali M. Kutan, Editor. The letter is a form letter citing capacity, not
content: the journal reviews 10-15% of submissions and accepts 4-5%, and declines the rest
quickly "due to space considerations" so authors can look elsewhere. **No substantive
criticism was given, so there is nothing here to fix.** The only inference available is that
the paper did not make the top 10-15% on an editor's fast skim.

**Rejection 1 -- Economic Systems (2026-09),** special issue "Governing the Green Transition as
System Change." Desk-rejected on four grounds, two of them genuine technical errors, both since
corrected. See "Desk rejection and corrections" below.

**Next target: Environment and Development Economics (Cambridge University Press), chosen and
built for (2026-09-09).** See "Retargeting to Environment and Development Economics" below for
the completed reframe, what moved to a new Supplementary Material file, and what is still open
before submission.

**Corresponding author:** Quang-Vinh Dang (British University Vietnam), ORCID 0000-0002-3877-8024
**Co-author:** Thi-Hong-Hanh Nguyen (Banking Academy Vietnam), ORCID 0009-0006-7821-7404

## What is done

- Full empirical analysis built on two independent samples:
  - **Primary sample**: 41 economies, 2018-2020 WBES Green Economy Module (28,042 firms).
  - **Global sample**: 162 further economies, 2021-2026, built from the World Bank's
    standardized cross-country database (100,115 firms) -- discovered mid-project via a
    deliberate audit of previously-unused `raw_data` archives.
- Four estimators (classical logit, Bayesian hierarchical, causal forest, country-fixed-effects
  logit) converge on the same result: bank credit access robustly predicts green practice
  adoption; SBFN green-banking-policy status and regulatory quality do not moderate that
  relationship, on either sample.
- Manuscript typeset in LaTeX (`elsarticle` class, double-anonymized): `latex/manuscript.tex`
  / `manuscript.pdf` (59 pages, 5 figures, 12 tables), `latex/titlepage.tex` (author info,
  CRediT), `latex/Highlights.txt`.
- Three independent review passes completed and fixed: numeric accuracy against source data,
  bibliography/citation integrity, Elsevier compliance + LaTeX structural checks.
- Repository pushed to GitHub: `vinhqdang/green-credit-substitution`.

## Desk rejection and corrections (2026-09)

The *Economic Systems* SI editor desk-rejected the paper on four points. Two were real errors and
have been fixed; two were fair criticisms already acknowledged as limitations.

**Point 1 (real error, now fixed): country fixed effects and the interaction term.** Section 4.3
claimed a country fixed effect would absorb Credit x SBFN "completely, making beta_2 and beta_3
unidentifiable by construction." That is false for beta_3. The interaction is a *firm-level*
regressor; a country dummy absorbs country-level regressors only, and credit access varies within
country, so beta_3 stays identified. The manuscript stated the correct rule for Stage 5 fifteen
lines later in the same section, and `src/analysis_global.py`'s docstring had it right all along --
so the paper contradicted itself on first-course material. This undercut the stated rationale for
the whole Stage 1 -> Stage 2 escalation.

Corrected argument now in the manuscript: country FE absorbs the SBFN main effect only; on the
primary sample it would identify beta_3 off the contrast between within-country credit variation in
8 adopter economies and 33 non-adopters, while making the SBFN level shift unreportable. The route
is imprecise, not infeasible. Mirrored in the abstract, introduction, Section 3.3, Section 5.2, and
`src/analysis_baseline.py`'s docstring, which carried the same false claim.

**Point 2 (real error, now fixed): H3's three-way interaction.** The Bayesian hierarchical model was
billed as the primary vehicle for testing H2 "and H3," but it carries two two-way cross-level
interactions and no Credit x SBFN x RegQuality term, so it cannot test H3 as posed. H3 was in fact
already tested -- by Table 4's M3 triple interaction (b = -0.104, se = 0.272, p = 0.702) and by the
global sample's saturated no-FE specification -- just not where the paper claimed. Section 5.3 is now
scoped to H2, Section 5.2 reports the three-way term by name, and Stage 5's description notes that
its FE column omits that term. Same correction in `src/analysis_multilevel.py`'s docstring.

**Points 3 and 4 (fair, not newly actionable):** construct validity of binary SBFN membership as a
proxy for a graded policy process (already Limitation 2), and interpretation outrunning the evidence
on the causal-forest feature importance and the country-level event study (already hedged in
Sections 5.4, 6, and 7).

**Nothing was recomputed.** Both errors were in prose describing the econometrics, not in the
analysis: no estimate, table, or figure changed. Note that the WBES microdata is not present in
this repo (gitignored, and restricted-access at source), so re-running the pipeline requires
re-downloading it.

## Retargeting to Borsa Istanbul Review (2026-09)

- Journal name updated in `latex/manuscript.tex` and `latex/titlepage.tex`.
- All special-issue framing removed (7 passages in the tex, 7 in `manuscript/*.md`), including the
  "Policy Design x System Conditions -> System Outcomes" framing that belonged to the ES call.
- Journal-fit paragraph rewritten. It previously cited six *Economic Systems* papers; it now cites
  five *Borsa Istanbul Review* papers, each verified independently via Crossref before use
  (Jia et al. 2026; Chi & Yang 2023; Shi et al. 2024; Ullah et al. 2024; Jin 2026). The Section 3.3
  institutional-complementarity paragraph was rewritten on the same basis, replacing Barra &
  Falcone (2026). See `data/bibliography.md` section 6 for the verification record and section 7
  for the withdrawn ES entries.
- The six now-uncited ES references were removed from `references.bib` (BIR's checklist requires
  reference list and text to match exactly). Bib is now 42 entries, all cited; verified
  programmatically that used keys and defined bibitems match exactly.
- **Reference style converted to APA 7th edition.** `apacite` conflicts with `elsarticle`, and no
  Elsevier APA-like bst (`model5-names`) is installed, so the reference list is generated from
  `references.bib` by `bib2apa.py` and embedded inline as a `thebibliography` block with
  natbib-compatible `\bibitem[Author(Year)]` labels. Handles sentence-casing (proper nouns
  protected by braces in the .bib), ampersands, article numbers vs page ranges, DOIs as
  https://doi.org/, and APA surname-then-initial sort order. Same-surname authors (Ullah, B. 2025
  vs Ullah, W. et al. 2024) carry initials in their in-text labels per APA.
  **If `references.bib` changes, the inline block must be regenerated** -- it is no longer built by
  bibtex.
- Spelling standardized to American English throughout body text (behaviour -> behavior, artefact ->
  artifact, modelling -> modeling, favourably -> favorably, centre -> center). Cited works' published
  titles left untouched.
- Cover letter rewritten for BIR (`latex/cover_letter.tex` / `.md`). It discloses the desk rejection
  and both corrected errors explicitly rather than leaving them to be discovered.
- All three documents compile clean: manuscript 73 pages, no undefined citations or references.

## Review response (2026-09)

A full special-issue-fit peer review pass (`output/review_cfp_fit_2026-09.md`) was run against the
*Economic Systems* "Governing the Green Transition as System Change" CFP. The following fixes were
made to the manuscript (`latex/manuscript.tex`, source of truth; `manuscript/*.md` synced to match)
in response:

- Added a first-class methodological paragraph (Section 4.1) explaining why a staggered
  DID/event-study design around SBFN's 2012-2024 adoption timing — the identification strategy the
  CFP names first — is not implementable with the published WBES microdata (the Green Economy
  module is fielded once per country, not as a repeated panel item), and fixed a stale
  cross-reference in the Conclusion's Limitation 1 that pointed to the wrong section.
- Softened causal-sounding language around the H1 credit-access finding (abstract, Discussion,
  Highlights) to make clear it is an association net of observed controls, not a causally
  identified effect; added an explicit caveat to the causal-forest description (Section 4.3) that
  its "causal" label rests on the same unconfoundedness assumption as the logit/hierarchical
  models, just with a more flexible functional form.
- Added a new auxiliary, exploratory hypothesis H4 (Section 3.4) that gives the firm-size
  effect-heterogeneity finding (previously a late, under-theorized Discussion point) proper
  theoretical grounding and an explicit "exploratory, not pre-registered" framing; referenced it
  from Section 5.4 and the Introduction's (now five, was four) contribution points.
- Computed a Benjamini-Hochberg false-discovery-rate correction (`src/compute_fdr_interactions.py`,
  output in `data/processed/table10_multiple_testing_correction.csv`) across all 13 credit x
  institutional-moderator interaction coefficients reported under a frequentist estimator (Tables
  4, 8, 9). The one nominally significant coefficient (overdraft x SBFN, raw p = 0.031) does not
  survive at any conventional FDR (adjusted p = 0.403); added as new Table 10 and cited wherever the
  overdraft finding is discussed.
- Added Discussion paragraphs distinguishing "no interaction detected" from "no institutional
  complementarity exists," engaging directly with an unaddressed alternative mechanism (SBFN policy
  could operate on the extensive margin of who gets credit, not the intensive margin this paper
  tests), flagging the firm-reported-outcome/bank-compliance-reporting gap, and connecting the null
  result to the SBFN/IFC's own self-evaluation practice. Expanded the Conclusion's limitations list
  from five items to six to formalize the extensive-margin and self-report points.
- Not attempted, and flagged as out of scope for this repository rather than silently skipped: an
  actual staggered-DID re-estimation, a wild-cluster-bootstrap check on Stage 1's small-cluster
  inference, and a formal SBFN-adoption-endogeneity sensitivity analysis (e.g. Oster's delta) all
  require the underlying WBES firm-level microdata, which is registration-gated and not present in
  this repository (see Data availability). These remain open items for whoever holds the microdata
  locally to run before submission.

A draft cover letter addressing the CFP's identification-strategy language directly (recommended by
the review) is at `latex/cover_letter.md` — needs the bracketed fields filled in and a final human
read before submission.

## Re-review (2026-09, round 2)

A second review pass (`output/review_cfp_fit_2026-09_v2.md`) verified the round-1 fixes against the
actual manuscript rather than rubber-stamping them: all substantive fixes were genuinely applied
(identification-strategy transparency, causal-language hygiene, the FDR correction, H4's honest
exploratory framing, the three new Discussion paragraphs). One finding was NOT addressed by design —
the endogeneity/wild-cluster-bootstrap/Oster's-delta items still require microdata not in this
repository — and that remains correctly disclosed rather than silently dropped.

The pass also caught a real, verified defect introduced by round 1's own new table: inserting the
multiple-testing-correction table shifted LaTeX's auto-numbering of every table after it (robustness
8->9, global-sample regressions 9->10), and the new table's rows had hardcoded the old numbers as
plain text instead of cross-references — so it was citing itself and its neighbors incorrectly. This
also exposed a **pre-existing** numbering bug, unrelated to any of this review cycle's changes: two
hardcoded "Table 4" mentions (Stage 5 description; Section 5.7) actually resolve to Table 3, confirmed
present in the same form in the original pre-review commit (`5039e0a`). Root cause: the manuscript's
own apparent intended numbering (matching the `data/processed/table4_baseline_regressions.csv`-style
filenames — composition=1, baseline=4, multilevel=5, ...) implies a Table 2 and Table 3 between
composition and baseline that were never actually inserted into `latex/manuscript.tex` (a
`table2_summary_stats.csv` exists in the repo with no corresponding table in the manuscript body).

Fixed: every hardcoded "Table N" mention in `latex/manuscript.tex` now uses `\ref{}`, so the compiled
numbering is internally self-consistent (verified against `manuscript.aux` after recompiling — no
mismatches remain). Two small precision/tone edits from the same pass were also applied (an imprecise
cross-reference for H4's empirical section; a hedge-consistency callback in the Discussion's closing
paragraph), and mirrored into `manuscript/*.md`.

**Not fixed, and flagged rather than silently resolved:** the deeper structural question of the
missing Table 2/3 slot (should a summary-statistics table be inserted? was `tab:vardef` meant to sit
elsewhere?) needs an author decision, not a unilateral renumbering — the current fix makes every
in-document reference correct relative to the tables that actually exist, but does not attempt to
restore the apparent originally-intended Table 1-9 sequence, which would require either adding new
table content or reordering existing tables in a way I'm not positioned to decide alone.

## New analysis: country-level staggered event-study (2026-09)

In response to the CRITICAL identification-strategy finding (the paper's four firm-level estimators
all share one identifying assumption; none matches the CFP's named staggered-DID/event-study class),
built and added a genuinely new, independent supplementary analysis rather than only better-disclosing
the existing gap:

- **New Section 6** ("Supplementary evidence: a country-level staggered event-study on macro
  environmental outcomes"), with two subsections (data/design; results), new Table 11, and new
  Figure 6. Discussion and Conclusion renumbered to Sections 7-8 accordingly (all cross-references
  are `\ref{}`-based, verified self-consistent after recompiling — checked the same way the earlier
  table-numbering bug was caught, by reading resolved numbers out of `manuscript.aux`).
- **Data**: a country-year panel (217 economies, 2000-2024) built from scratch — SBFN join years from
  `data/sbfn_roster.csv` name-matched to a full World Bank country list (zero unmatched, zero
  disagreements against the existing `data/global_sbfn.csv` coding), joined to World Development
  Indicators panels (renewable energy %, CO2 per capita, GDP per capita as a covariate) fetched live
  via the public WDI API. New scripts: `src/build_macro_country_universe.py`,
  `src/fetch_macro_wdi_panel.py`, `src/run_macro_event_study.py` (needs a separate environment --
  `src/requirements_macro_did.txt` -- pinning newer pandas/numpy than the rest of the repo assumes).
  New data: `data/macro_country_treatment_panel.csv`, `data/macro_wdi_panel_raw.csv`,
  `data/macro_wdi_gdppc.csv`, `data/processed/macro_did_*` (raw estimator output),
  `data/processed/table11_macro_did_summary.csv`.
- **Method**: Callaway & Sant'Anna (2021) staggered-adoption DID (`differences` Python package),
  never-treated comparison group, both unconditional and doubly-robust (log-GDP-per-capita-controlled)
  specifications, plus a naive TWFE regression reported explicitly as a biased comparison (not a
  preferred estimate) to illustrate the known staggered-timing bias.
- **Result, reported honestly rather than spun either direction**: no effect on renewable-energy
  share (clean null, flat pre- and post-trends). CO2 per capita shows a positive, "wrong-signed"
  association that shrinks ~45% once GDP per capita is controlled for, and whose event-study profile
  (smoothly diverging post-period, not a discrete jump; two marginal pre-trend leads) reads as more
  consistent with pre-existing growth-trajectory differences between adopting and non-adopting
  economies than a genuine policy-caused effect. Neither result supports treating SBFN adoption as a
  country-level lever that improves environmental outcomes -- converging with, and substantially
  strengthening, the paper's firm-level central finding from an entirely independent design that
  meets the CFP's own identification-strategy bar.
- Abstract, Highlights, Introduction's contribution list (now six, was five), Discussion, Conclusion
  (five consistent results, was four; seven limitations, was six), the AI-disclosure paragraph, the
  Data Availability statement, `latex/references.bib` (Callaway & Sant'Anna 2021; Goodman-Bacon 2021),
  and `latex/cover_letter.md` all updated to reflect this; `manuscript/*.md` kept in sync (new file
  `manuscript/05b_macro_supplementary_evidence.md` mirrors the new Section 6).
- Recompiled and verified clean (pdflatex + bibtex, no undefined references, table formatting fixed
  to fit page margins) — 74 pages, up from 67.
- Special-issue-fit reassessment: this materially changes the picture from the prior two review
  rounds. The paper no longer merely explains why it lacks a staggered design at the firm level --
  it now contains one, on the identical policy-timing variation, using an independent data source,
  and that design also returns no clean evidence of a beneficial institutional effect. Whether the
  guest editors credit this as meeting their stated bar is still their call, but the paper's actual
  identification-strategy portfolio is now substantively stronger, not just better-argued.

## Third review pass (2026-09, round 3) and fixes applied

A third review (`output/review_cfp_fit_2026-09_v3.md`) re-verified the round-2 table-numbering fix
holds under the new Section 6 (recompiled fresh and re-checked `manuscript.aux` directly rather than
trusting the change log) and independently re-swept the whole manuscript for code/file-language leakage
(clean). It then critiqued Section 6 on its own merits and raised two findings, both since fixed:

- **Terminology imprecision (fixed).** The Discussion and Conclusion each described Section 6's result
  as "the null on institutional moderation," but Section 6 tests a main effect (does adoption shift a
  country outcome), not a moderation effect (does adoption change a firm-level slope, what H2/H3
  actually test) -- a real conflation risk in exactly the two places a guest editor is likely to read
  closely. Fixed in both spots: replaced with "the absence of a beneficial institutional effect" plus an
  explicit sentence distinguishing the two claims.
- **Missing control-group robustness check (fixed, not just disclosed).** Section 6 originally reported
  only the `never_treated` comparison group; re-ran the doubly-robust specification for both outcomes
  with `not_yet_treated` as well (`src/run_macro_event_study.py` updated to run both and rebuild Table
  11 with all 8 rows). Both outcomes are essentially unchanged under the alternative control group
  (CO2: 0.313 vs. 0.349, both significant; renewables: 0.653 vs. 0.674, neither significant) -- genuine
  confirmation the result doesn't hinge on that choice, not an assumption.
- Also lightly varied one instance of a "we are not spinning this into X or Y" rhetorical pattern that
  had started to repeat across the paper (round 3's B3, minor polish).
- Round 3's upgraded verdict: **good fit, contingent on the terminology fix** -- now applied. Round 1's
  CRITICAL identification-strategy finding is resolved, not just better-disclosed.

Recompiled and re-verified (pdflatex + bibtex, no undefined references, table renders within margins,
75 pages). `manuscript/*.md` kept in sync.

## Author-requested edits (2026-09): PyMC citation, shorter AI declaration, tighter Discussion/Conclusion

- Added a citation for PyMC (Salvatier, Wiecki, and Fonnesbeck, 2016, PeerJ Computer Science) at its
  first mention in Section 4.3, since economics reviewers may not otherwise know what it is.
- Shortened the AI-disclosure paragraph to a short, generic statement ("AI-assisted tools to help
  polish the writing... the author(s) reviewed and edited the content as needed and take full
  responsibility") at the author's explicit request. **Flagged to the author at the time**: the
  previous, longer disclosure was accurate to what actually happened this session (AI assisted with
  data construction, running the firm-level and Section 6 analyses, and drafting), and Elsevier's own
  policy on generative-AI disclosure generally expects the disclosed scope to match the actual scope
  of use, not just language polishing. This is the author's disclosure to make, but worth a final
  check against the journal's specific AI-use policy before submission, since the current wording
  understates what was actually done in this repository's own history.
- Tightened Discussion (Section 7) and Conclusion (Section 8) substantially: merged overlapping
  paragraphs (the two-sample convergence argument and the new Section 6 convergence point; the
  extensive-margin alternative and the self-report caveat), cut restated hedging, and shortened the
  seven-item limitations list and five-item results list to their essential claims without dropping
  any of the hedges or caveats prior review rounds required. Net effect: manuscript went from 75 to
  71 pages with no loss of substance verified against the pre-edit version.
- Recompiled and verified (pdflatex + bibtex, no undefined references, no hardcoded Table/Section/
  Figure numbers introduced). `manuscript/*.md` kept in sync.

## Submission package for Borsa Istanbul Review (2026-09-08)

BIR uses **double anonymized review** and requires three separate files. All three are built and
committed under `latex/`:

1. **`cover_letter.pdf`** (`cover_letter.tex`, mirrored in `cover_letter.md`) -- addressed to
   Dr. Ali Kutan, Editor. Positions the paper against four BIR-published country-level papers
   whose firm-level implication this paper tests directly (Jia et al. 2026; Chi & Yang 2023;
   Shi et al. 2024; Ullah et al. 2024), and discloses the Economic Systems desk rejection and
   the two corrections up front rather than letting a reviewer find it. Signed for both authors.
2. **`titlepage.pdf`** (`titlepage.tex`) -- both authors, affiliations, corresponding-author
   block with full contact details, both ORCID iDs (check digits validated under ISO 7064
   MOD 11-2), acknowledgements, declaration of interest, funding, CRediT.
3. **`manuscript.pdf`** (`manuscript.tex`) -- 73 pp., anonymized. Verified clean: no author
   names, affiliations, or acknowledgements; the replication-repo link is withheld from the
   Data Availability statement; PDF document properties resolve the author field to
   "Anonymous for review" rather than leaking a name through metadata.

Editorial Manager form values used at submission:

- **Region of Origin:** Asia Pacific (both authors are Vietnam-based).
- **Abstract field (150-word limit):** the manuscript's own abstract is 576 words and does not
  fit, so a 147-word version was written for the form. It drops the overdraft/multiple-testing
  caveat and the exploratory framing of the firm-size result; both remain in the manuscript.
  If 150 words turns out to be the *journal's* abstract limit rather than just the form
  field's, the manuscript abstract needs the same cut.

## Pending

- Repository should be set to **private** before formal submission (to preserve
  double-anonymized review — the Data Availability statement already reflects this), then
  back to public upon acceptance. Not yet done — requires manual action on GitHub
  (Settings -> Danger Zone -> Change visibility), not doable via CLI in this environment.
- CRediT authorship statement on the title page was filled in with a plausible split by
  Claude at the corresponding author's request — worth a final human check before submission.
- Suggested reviewer names/institutional emails (requested by the guide) still need to be
  supplied by the authors.
- **Co-author email `hanhnth1@hvnh.edu.vn` is unverified.** It entered the repo in the first
  commit and its provenance cannot be traced from git history. Confirm before submission.
- **Affiliation string** reads "Banking Academy Vietnam"; the institution's official English
  name is "Banking Academy *of* Vietnam". Left as-is pending the co-author's preference.
- The Economic Systems fee-waiver thread (Jan-Egbert Sturm) is **superseded** by the
  retargeting and needs no follow-up.

## Journal search (2026-09-09): verified fees and shortlist

**Author constraint: no submission fee.** Fees below verified against publisher pages, not recalled.

**Passes the no-fee filter** (all hybrid or waived, so publishing costs $0):

| Journal | Submission fee | Cost to publish | Median length |
|---|---|---|---|
| Environment and Development Economics (CUP) | none | $0 subscription route (gold OA GBP 2,610 optional) | 21 typeset pp. |
| Business Strategy and the Environment (Wiley) | none | $0 subscription route (OA $4,700 optional) | -- |
| PLOS Climate | none | **NOT free -- corrected 2026-10-02.** APC $2,596; Research4Life Group B (Vietnam) is reduced to $940, not waived. Only Group A is free. See the correction under "Options after the EDE rejection" | -- |
| World Development (Elsevier) | not on Elsevier's fee list | $0 subscription route | -- |
| Journal of Environmental Management; Energy Policy | not on Elsevier's fee list | $0 subscription route | 7,000-10,000 words |
| Journal of Development Effectiveness (T&F); Emerging Markets Finance and Trade (T&F) | none | $0 subscription route | -- |

**Excluded on the no-fee rule.** Elsevier's submission-fee page names Emerging Markets Review
($150), International Review of Financial Analysis ($175), Finance Research Letters ($200) and
Energy Economics as fee-charging. Also excluded: JIFMIM ($125), Economic Modelling ($125),
Economic Analysis and Policy ($125, levied even on desk rejection), Pacific-Basin Finance Journal
($220), Research in International Business and Finance ($150 plus mandatory gold OA from
2026-09-15). This removes the finance route almost entirely, which is acceptable -- it was the
weakest scope fit.

**Excluded on other grounds.** Journal of Development Economics and World Bank Economic Review
(identification bar; WBER also caps main text at 7,000 words). Environmental Science & Policy
(hard 7,000-word cap, over-length papers auto-returned). Journal of Cleaner Production
(Clarivate expression of concern over self-citation). Finance Research Letters also carries an
editorial-integrity concern (12 Elsevier retractions, Dec 2025).

**Recommended target: Environment and Development Economics.** Free; Cambridge, so it counts
institutionally; median 21 typeset pages is a reachable target; and it has verified precedent
publishing multi-country Enterprise Survey firm-level work, so a cross-sectional design is house
style rather than an exception -- which directly addresses this paper's known weakness.
**Alternative:** Business Strategy and the Environment, which published a 2026 paper using the
same WBES Green Economy module and the same seven-item outcomes, at the cost of a management
rather than economics framing. **Safety net:** PLOS Climate, the only venue found whose stated
criteria judge validity rather than novelty or impact, and which welcomes nulls.

**Caveats recorded by the searches.** No journal assessed has a published null-results policy
except PLOS and the Journal of Development Effectiveness. Vietnam is NOT on the Taylor & Francis
APC-discount country list (they require lower-middle income *and* GDP under $200bn), so do not
plan on a T&F discount. Several Elsevier/Wiley APC figures came from aggregators because
ScienceDirect and Wiley returned 403 -- immaterial while taking the subscription route.

## Restructuring plan (agreed 2026-09-09, then corrected before execution)

Two desk rejections without review is weak evidence on any single dimension, and the BIR letter
carries no content at all, so the operative question is what an editor sees in a ten-minute skim.
The authors initially asked for a full reframe leading with the firm-size result (H4). **That
specific plan was not executed, and should not be**: the causal forest's overall ATE is 0.073
with a 95% CI of [-0.040, 0.186] -- it spans zero -- and the size-stratified effects (0.080 /
0.075 / 0.057) all have wide, overlapping, zero-spanning intervals and run opposite to the
fixed-cost story the paper's own H4 predicts. Leading a resubmission with a variance share
(75.6%) computed on top of an insignificant, non-monotonic, non-pre-registered result would not
survive review and would read, after two rejections, as straining for a positive finding. See
the point below for what was built instead.

## Retargeting to Environment and Development Economics (2026-09-09)

**Target chosen and built for:** Environment and Development Economics (Cambridge University
Press). Free via the subscription route (no submission fee, per the authors' hard constraint);
verified precedent publishing multi-country Enterprise-Survey/BEEPS firm-level work (Fayek and
Zaki, "Does 'going green' promote global value chain integration?", *EDE*, Sept 2026,
41 countries; an unnamed 2023 *EDE* paper on environmental management and productivity growth,
also 41 countries, 2017-2019 BEEPS) -- both confirmed by direct search, not taken on an earlier
agent's word alone, before being cited in the cover letter. Co-editors: Allen Blackman, Carlos
Chavez, Susana Ferreira, Jintao Xu (verified against the journal's own editorial-board page);
the cover letter addresses "The Co-Editors" rather than naming one, since responsibility is
shared. Abstract cap confirmed at 150 words; manuscript length "not exceed 36 pages including
title page, text, footnotes, references, tables and figures" (Cambridge's own instructions
page); "supplementary materials may be submitted separately" -- the basis for the Supplementary
Material split below. Author-date citation confirmed, matching the paper's existing style.
**Not confirmed:** whether review is single- or double-anonymized. The instructions describe the
manuscript's own first page as carrying author names/affiliations/emails, which reads as
single-anonymous, and the rebuild below proceeds on that basis -- but this should be verified
before submission (edejournal@gmail.com, or the ScholarOne portal itself) since it is inferred,
not stated outright.

**What changed, precisely:**

1. **Reframe: precision of the null, not the firm-size result.** The abstract and Introduction
   now lead with the paper's actual strength -- five estimators, ~118,000 firms, and *tight*
   confidence intervals, not merely wide ones (credit x SBFN differs by 0.004 between adopters
   and non-adopters in the causal forest; the hierarchical model's credit x regulatory-quality
   posterior is 0.004, 89% ETI [-0.13, 0.14]). This lets the paper claim it can distinguish a
   genuine absence of institutional moderation from an underpowered failure to detect one -- a
   distinction most single-country studies in this literature cannot make. The firm-size finding
   (H4) stays exactly where it was, in Section 5.4, labelled exploratory, not promoted.
2. **Abstract:** rewritten to exactly 150 words (was 576), built around the precision framing.
   Also placed on the new `titlepage.tex`, which now carries an abstract, keywords and JEL codes
   (EDE requires all three on the title page) -- it did not before.
3. **Introduction:** cut from 1,509 to 670 words (56%), same reframe, every citation preserved.
   One citation (`jin2026`, on credit self-rationing) moved from the intro to the Sixth
   Limitation in the Conclusion, where it fits thematically, rather than dropped -- avoiding an
   orphaned, uncited bibliography entry.
4. **Supplementary Material split (new file, `latex/supplementary_material.tex`, compiles to
   6 pp.):** moved out, verbatim, with cross-references to main-text tables rewritten as prose
   (`"the main text's baseline logit table"`) rather than `\ref`, since a table label in one
   `.tex` file cannot resolve in another:
   - The small-sample waste-minimization check (was Table 7) -> Supplementary Table S1.
   - The additional-robustness battery (was Table 9) -> Supplementary Table S2.
   - The Benjamini-Hochberg FDR correction (was Table 8) -> Supplementary Table S3.
   - Appendix A (full 47-economy SBFN/WGI coding), Appendix B (Bayesian convergence
     diagnostics), Appendix C (global-sample SBFN regional summary) -> moved in full.
   The main text keeps short (3-6 sentence) summaries of each result in place, with the
   original section labels (`sec:extension`, `sec:robustness`) intact so nothing that pointed to
   them elsewhere breaks, and points to the specific Supplementary table by name.
5. **Data availability:** dropped the double-anonymized/"link withheld" framing (built for BIR)
   and cited the real repository URL directly, since the current review-type assumption is
   single-anonymous. **Revert this if EDE turns out to require double-anonymized review.**
6. **Title page (`titlepage.tex`) and manuscript author block:** both now carry real author
   names/affiliations/emails/ORCIDs (manuscript previously said "Anonymous for review" for BIR's
   double-anonymized workflow); `\journal{Borsa Istanbul Review}` removed from both files rather
   than repointed, since printing a journal-name banner on the manuscript itself is an
   Elsevier-template convention this Cambridge journal doesn't use.
7. **Cover letter:** re-addressed to EDE's co-editors; fit paragraph rebuilt around the two
   verified EDE precedent papers above (dropped the four BIR-published-paper citations used for
   the previous target, which are unrelated to EDE's own track record); added the precision-of-null
   sentence; kept the disclosure paragraph about the two corrected identification errors
   verbatim, since it remains accurate and the right thing to volunteer regardless of venue;
   dropped the double-anonymized clause in the closing paragraph to match point 5.

**Length: not yet confirmed against the 36-page cap, and this is a real open item, not a
formality.** Prose word count (excluding tables, figures, bibliography) is now 9,104 words, down
from 10,618 -- and three whole tables plus three appendices moved out entirely. But the compiled
`manuscript.pdf` is 61 pages (down from 73) because it still uses `elsarticle`'s `review` class
option, which forces double line spacing and wide margins for a review/track-changes format --
not remotely comparable, page-for-page, to Cambridge's own compact typeset layout. **9,104 words
of prose plus 6 tables and 6 figures is the number to reason from, not 61 pages.** Whether that
clears 36 CUP-typeset pages was not verified by producing an actual CUP-style layout, and is the
single largest remaining risk before submission.

**Known gap: `manuscript/*.md` is now stale.** This session edited only `latex/manuscript.tex`
(and `latex/supplementary_material.tex`, new). The parallel `manuscript/*.md` files -- which a
past session's own commit history says should be kept in sync with the `.tex` -- were not
updated to match the trimmed abstract, Introduction, or the Supplementary Material split. Sync
these before relying on the `.md` files for anything, or treat `latex/manuscript.tex` as the
sole source of truth going forward.

All four submission files compile clean (two-pass `pdflatex`, no errors, no undefined
references): `manuscript.tex` (61 pp., real author names in PDF metadata), `supplementary_material.tex`
(6 pp., new), `titlepage.tex` (2 pp., now with abstract/keywords/JEL added), `cover_letter.tex`
(2 pp.).

## Options after the EDE rejection (2026-10-02, not yet agreed)

1. **Free venue (hybrid journal, decline open access, pay $0).** The authors cannot pay an APC.
   **Correction:** the earlier claim that PLOS Climate is free for Vietnam was wrong. PLOS's
   own fees page (checked 2026-10-02) says Group A authors publish free, but Group B authors
   pay a reduced $940 for PLOS Climate (list price $2,596). A web-search summary also says
   Vietnam graduates out of Research4Life on 2027-01-01, which would remove even that discount;
   research4life.org returned 403, so this is unconfirmed. PLOS is therefore out. Fully free
   options are hybrid journals with no submission fee, publishing via the subscription route:
   - Journal of Development Effectiveness (Taylor & Francis): explicitly welcomes "no, or a
     negative, impact" results. Weak spot: it is impact-evaluation oriented, and the firm-level
     design is cross-sectional.
   - Review of Development Economics (Wiley): has published a near-identical Enterprise
     Surveys low-carbon-transition paper (2025), median length 18 pp., with a lower
     identification bar than the journals tried so far.
2. **Strengthen the substance before another novelty-screened venue.** Candidates that could
   raise the contribution: replace the binary SBFN indicator with the network's graded
   progression stage; replace WGI with a banking-supervision-specific capacity measure; or test
   the extensive margin (does SBFN change who gets credit), which the paper currently lists as
   a limitation. Each needs the WBES microdata, which is not in this repository
   (`data/processed/*.parquet` is gitignored), so this is a re-analysis project, not an edit.
3. **Keep shopping to novelty-screened venues as-is.** Not recommended: EDE's reason would
   likely recur.

## Next steps (post-submission, 2026-09-09, superseded by the options above)

**Submitted as-is; the pre-submission items below are now moot for this round** (can't be
undone retroactively) but stay relevant if this submission comes back for revision, or for the
next manuscript:

1. ~~Confirm EDE's review-anonymization type before submitting~~ -- moot now; ScholarOne's own
   submission form (ATTACH/reference) did not surface a separate blinding requirement, consistent
   with the single-anonymous assumption the build proceeded on. If reviewer comments ever suggest
   otherwise, revisit the Data Availability section (see the retargeting note above) then.
2. ~~Get an honest read on the 36-page cap~~ -- moot now; the submission went in at 61 PDF pages
   / 9,104 prose words under `elsarticle`'s double-spaced review layout, without independently
   confirming that clears 36 CUP-typeset pages. If length becomes an editorial objection, that's
   the first thing to revisit.
3. **Watch for a decision or an editor/reviewer request.** Nothing to do until then -- check
   ScholarOne / email at the start of the next session on this paper before taking any other
   action.
4. Sync `manuscript/*.md` to `latex/manuscript.tex`, or retire the `.md` mirror if it is no
   longer maintained -- still open, do this before the next edit to either.
5. Confirm the two still-open author-detail items carried over from the BIR submission:
   unverified co-author email `hanhnth1@hvnh.edu.vn`, and "Banking Academy Vietnam" vs. the
   institution's official "Banking Academy *of* Vietnam" -- worth resolving before any revision
   round, not urgent while awaiting a first decision.
5. Set the GitHub repo to private before submission; flip back to public after acceptance and
   update the Data Availability statement with the real link at that point.

## Pre-specified intensive-margin outcomes (written 2026-12-16, before any estimate)

Purpose: test whether SBFN adoption changed the terms or depth of bank finance for
pollution-intensive manufacturers, when the extensive margin (k8) shows nothing.
Design: identical to D2 (dirty_mw x sbfn_active | survey + isic_2digit + iso3 x dirty_mw,
controls log_sales, foreign_owned_dummy, exporter_dummy, CRV1 by iso3, adoption-year surveys
dropped, wild cluster bootstrap 9,999 reps, seeds 20260815 / +1). Manufacturing, all waves.
All outcomes below are reported, whatever the result. No outcome is added or dropped after
seeing estimates.

Expected sign if green banking policy bites: negative for O1-O4, positive for O5-O8.

| id | outcome | definition (WBES negatives = missing) | sample |
|----|---------|---------------------------------------|--------|
| O1 | bank share of working capital (pp) | k3bc; if k3bc missing, k3b + k3c | all firms with a value |
| O2 | bank share of fixed-asset finance (pp) | k5bc; if missing, k5b + k5c | firms with k4 == 1 |
| O3 | overdraft facility | k7 (1 yes, 2 no) | all |
| O4 | applied for a loan | k16 (1 yes, 2 no) | all |
| O5 | discouraged borrower | 1 if k16 == 2 and k17 in 2-7; 0 if k16 == 1 or k17 == 1 | all with k16 and (k17 if k16 == 2) |
| O6 | most recent application rejected | k20a1, else k20a: 2 = 1, 1 = 0, other codes missing | applicants |
| O7 | collateral required on most recent loan | k13 (1 yes, 2 no) | firms with k13 |
| O8 | finance a major or very severe obstacle | k30 in {3, 4} = 1; 0-2 = 0 | all |

Multiplicity: Benjamini-Hochberg q-values across O1-O8 on the wild bootstrap p-values.
Also reported: what each wild 95% CI rules out, relative to the dirty-firm mean in
pre-adoption surveys; and the k8 baseline with India dropped (wild CI).

### Amendment to O6 (2026-12-16, after the first estimates)

The O6 definition above is wrong. It read the k20a1 codes from the label set attached to the
variable (K20A: 2 = rejected). The file also holds the correct set K20A1, where 1 = approved in
full, 2 = approved in part, 3 = rejected and 4 = withdrawn. A crosstab against k20a confirms this:
k20a1 = 1 or 2 always has k20a = 1, k20a1 = 3 has k20a = 2, and k20a1 = 4 has k20a = -3.
As first built, O6 counted 1,336 partial approvals as rejections.

This error was found by the independent review of the coding, not by looking at estimates.
It is disclosed here because the first O6 estimate had already been seen: -0.073, wild p 0.066.

Corrected O6: k20a == 2 is 1 and k20a == 1 is 0, among applicants (k16 == 1); other codes are
missing. Every row with a valid k20a1 also has the matching k20a, so no information is lost.
The other seven outcomes passed the coding review with zero mismatches.

### Intensive-margin results (corrected O6; data/processed/credit_allocation_intensive.csv)

D2 design, wild cluster bootstrap 9,999 reps; BH q over O1-O8.
- O0 k8: 0.022, wild p 0.21, CI [-0.004, 0.049]. Without India: 0.014, wild p 0.41, CI [-0.021, 0.049].
- O1 bank share of working capital: +0.92 pp, wild p 0.12, q 0.47. Without India: 0.72, t 1.36.
- O2 bank share of fixed assets: -0.58 pp, p 0.66. O3 overdraft: -0.006, p 0.72.
  O4 applied: 0.002, p 0.82. O5 discouraged: 0.000, p 0.99.
- O6 rejected: -0.064, CRV1 p 0.001, wild p 0.020, CI [-0.118, -0.010], q 0.16, N 19,499,
  26 switchers. The pre-adoption dirty mean is 0.154. Without India it is -0.042 (t -2.5).
  About 1,027 dirty applicants in switcher economies (429 pre, 598 post); India has 351 of them.
- O7 collateral: -0.023, p 0.37. O8 finance a major obstacle: -0.014, p 0.24.
No outcome shows a statistically distinguishable move in the direction the policy intends (five of eight point estimates lie on the other side; the fixed-asset share, overdrafts and discouragement are small and imprecise). The only individually significant
outcome (O6) has the opposite sign and does not survive BH (q 0.16).
The coding review (independent) found 0 mismatches for O1-O5 and O7-O8.
The baseline robustness check passed. The smoke test passed.

### Manuscript integration (2026-12-16)

New subsection 'Depth and terms of bank finance' (sec:intensive) and table tab:intensive in
manuscript.tex. The abstract, Key policy insights, discussion, conclusion, limitations and cover
letter are updated. Supplement S10 gains a definitions table (S12) and a disclosure of the O6
correction. An independent review checked every number against the CSV (no mismatches).
Review fixes applied:
- 'none moves in the intended direction' is literally false, so it now reads 'no
  statistically detectable tightening';
- the Green Economy cross-section paragraph is moved back out of the new subsection;
- the O1 inference disagreement (clustered vs wild) is stated;
- the wide intervals are flagged;
- the India-dropped O1 and O6 checks are labelled exploratory;
- the speculative O6 reading is removed from the discussion;
- the overdraft-interaction speculation is reconciled with the new data;
- 'public repository' is replaced by time-stamped commits, not a registered plan.

LENGTH: counted from the PDF, the main text is about 6,200 words, the abstract 239, the
references about 1,180 and the tables about 990, about 8,600 in total. The earlier figure of
'about 6,750' was a miscount (the pre-integration version was already about 8,200). Climate
Policy lists 7,000 words for research articles. Whether that limit includes references and
tables is not verified. The author must decide on cuts.

### Condensed to Climate Policy's length rule (2026-12-16)

The author supplied the Instructions for Authors:
- Research Article: at most 7,000 words. References are excluded. Each table or figure counts as
  250 words for half a page and 500 for a full page.
- Abstract about 250 words; Key policy insights 3-5 bullets, about 100 words; 3-8 keywords.
- Double-anonymous review by one referee. Two manuscripts are required, one with author details
  and one anonymised.
- An Author Contributions statement goes before the references.
- LaTeX submissions must include the .bib file.
- No submission or publication fees.

Changes (the author approved the cut; the co-author did data curation and review):
- The body was rewritten from about 6,900 to about 4,000 words.
- The main text keeps Tables 1-3 (allocation, depth and terms, baseline logit) and Figures 1-2
  (coefficient plot, macro event study).
- Moved to new Supplement Section S11: the Bayesian, causal-forest, global-sample and macro DiD
  tables (S13-S16) and the two maps, the scatter and the CATE figures (S1-S4).
- The old exploratory H4 (firm size) is dropped as a hypothesis, and the old H5 is renumbered H4.
- Key policy insights are cut to about 95 words.
- Author contributions added (author version only): Dang conceptualization, methodology, formal
  analysis, data curation, writing - original draft; Nguyen data curation, writing - review and
  editing.
- make_submission_files.py now removes stale TIFFs, adds references.bib and adds the supplement
  figures to the zip.

An independent review found no number changed. Fixes applied:
- "six" supplementary economies corrected to four;
- the scope of the stage and supervision claims (global sample) restored in the abstract,
  discussion and conclusion;
- the Morocco-driven primary PCP result restored;
- the global coding caveat restored on the 0.142 logit;
- the single-item outcome limitation restored;
- "where the chain breaks" changed to "first fails to appear in the data";
- stale supplement pointers fixed.

Estimated T&F count: text about 4,600 plus floats 1,250-1,500, so about 5,900-6,300.
Biographical notes removed at the author's request (not required by the journal).
Note: latex/Highlights.txt is stale (from an earlier journal) and is not part of this submission.

Title changed (2026-12-16) to "Green on Paper? Sustainable Banking Guidelines, Credit to Polluters and Firms' Green Investment in Emerging Economies" in the manuscript, supplement and Climate Policy cover letter.
