# Study Reference — Quick Lookups & Concepts

Living document. Append to this every session — don't rewrite history, just
add new sections at the bottom under the date/step you learned them.

---

## Terminal Commands (Git Bash / Docker / Postgres)

| Command | What it does |
|---|---|
| `docker --version` | Confirms Docker CLI is installed |
| `docker run hello-world` | Confirms Docker can actually run containers, not just installed |
| `docker compose up -d` | Starts services defined in `docker-compose.yml`, detached (background) |
| `docker compose down -v` | Stops containers AND deletes their data volume — use when you need a clean-slate database |
| `docker ps` | Lists currently *running* containers |
| `docker ps -a` | Lists *all* containers, running or stopped |
| `docker exec -i synpuf_postgres psql -U synpuf_user -d synpuf_claims < file.sql` | Pipes a `.sql` file into Postgres running inside the container — how we run DDL |
| `docker exec -it synpuf_postgres psql -U synpuf_user -d synpuf_claims -c "..."` | Runs a single SQL command interactively against the container's Postgres |
| `\d table_name` (inside psql) | Shows a table's columns/types/constraints |
| `python -m venv venv` | Creates a Python virtual environment folder named `venv` |
| `source venv/Scripts/activate` | Activates the venv (Windows/Git Bash path — Mac/Linux uses `venv/bin/activate`) |
| `export PAGER=cat` | Stops `psql` output from going through a scrolling pager (fixes the "stuck" garbled-arrow-key issue in Git Bash) |

## Gotchas hit so far

- **`ls -la` output, not `source ls -la`** — `source` is only for activating venvs, not running normal commands.
- **Check `pwd` if a command says "not found"** — a zip can extract into a folder that already has the same name, leaving you one level too high. Always confirm you're inside the folder that actually contains `docker-compose.yml` before running compose commands.
- **`psql`'s pager can eat your terminal** — arrow keys get echoed as garbage (`ESCOBESC...`) instead of scrolling. Press `q` to exit, or set `export PAGER=cat` to avoid it entirely.
- **"failed to connect to the docker API"** — means Docker *Desktop the app* isn't running, separate from whether containers are configured correctly. Open the app itself first.
- **"password authentication failed"** — happens if Postgres initialized its data volume before `.env` had its final password. Fix: `docker compose down -v` (safe if you have no data loaded yet) then `docker compose up -d` again.

---

## CMS SynPUF Data Concepts

### The 1=yes / 2=no gotcha
CMS's chronic condition flags (`SP_DIABETES`, `SP_CHF`, etc.) use **1 = yes,
2 = no** — not the `1`/`0` you'd probably assume. Always check a source
system's actual codebook rather than assuming a convention. We converted
these to real Postgres `BOOLEAN` on load specifically so no future query
has to remember this.

### Wide vs. long (normalization) decision
Source CMS files store repeated things (diagnosis codes, procedure codes,
HCPCS codes) as **numbered columns** (`ICD9_DGNS_CD_1` ... `_10`). We
normalize these into **separate tables** with one row per (claim, code)
instead of one row per claim with 10 columns. Why: querying "does this
claim include diagnosis X" becomes one join/`WHERE` instead of 10 `OR`
conditions — and this is exactly the shape HEDIS numerator/denominator
logic needs later.

### Why `NUMERIC`, not `FLOAT`, for money
`NUMERIC(10,2)` stores exact decimal values. `FLOAT` can introduce tiny
rounding errors from binary floating-point representation — unacceptable
for financial/reimbursement data where totals need to add up exactly.

### Why NPIs and provider numbers are `VARCHAR`, not integer
They're identifiers, not quantities — storing them as numbers invites
accidental arithmetic on them and risks losing meaningful leading
structure. General rule: if you'd never average it or add it up, it's not
a number type, even if it looks numeric.

### `COPY` vs. row-by-row `INSERT`
We load data using Postgres's `COPY` command (via `psycopg2`'s
`copy_expert`), not looping through rows with individual `INSERT`
statements. `COPY` is a bulk-load path built for exactly this — orders of
magnitude faster once you're past toy data sizes, and it's the standard
approach for loading claims-scale data in production.

### `CLM_ID` isn't always unique on its own
Some inpatient claims get split across multiple `SEGMENT` rows sharing the
same `CLM_ID` (CMS's benefit-period billing mechanics for long stays), with
identical diagnosis/procedure codes repeated per segment. Lesson: don't
assume a source file's stated "unique ID" is actually unique at the row
level — check before using it as a primary key. Fix: dedupe on the ID,
keeping one row per claim, before loading.

### An empty result can be the correct result
`claim_hcpcs` loaded 0 rows for Inpatient Claims — not a bug. Inpatient
stays are billed by DRG, not HCPCS; HCPCS codes are a professional/outpatient
billing concept. Worth confirming *why* a count is zero before assuming
something's broken.

### Coding pattern differs by claim type
Inpatient claims: HCPCS effectively unused (0 rows), ICD-9 procedure codes
carry the procedure detail. Outpatient claims: the reverse — ICD-9 procedure
codes barely used (293 rows across ~780K claims), HCPCS carries almost all
procedure/service detail (3.3M rows). This isn't a data quality issue, it's
how each claim type is actually billed in the real Medicare system — worth
knowing cold, since HEDIS/quality measures often need to search "the right"
code system depending on claim type.

### `pd.wide_to_long()` doesn't scale well to millions of rows
It's convenient for melting several related "wide" column groups at once,
but internally it re-sorts/re-indexes the full dataset for every group it
processes. At ~4.7M rows × 13 line-columns, this caused severe memory
pressure — the process appeared "frozen" (near-0% CPU) because it was
actually swapping to disk, not stuck. **Diagnosis signal to remember:** a
script that's genuinely hung usually still shows CPU activity; a script
that's silently swapping shows very low CPU for a long stretch. Fix: an
explicit loop over each line number, building one line's worth of data at
a time and immediately dropping unused rows before moving to the next —
much lower peak memory since nothing large is held all at once.

---

## File-to-Table Map (so far)

| Source CSV | Postgres table(s) |
|---|---|
| `DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv` | `beneficiary_summary` |
| `DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv` | `inpatient_claims`, `claim_diagnosis`, `claim_procedure`, `claim_hcpcs` |
| `DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv` | `outpatient_claims`, `outpatient_diagnosis`, `outpatient_procedure`, `outpatient_hcpcs` |
| `DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.csv` + `_1B.csv` | `carrier_claims`, `carrier_claim_diagnosis`, `carrier_claim_line` |
| `DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv` | `prescription_drug_events` |

**All 5 SynPUF file types now loaded — schema and ETL phase complete.**

## Row counts (sanity-check reference)

| Table | Row count |
|---|---|
| `beneficiary_summary` | 116,352 |
| `inpatient_claims` | 66,705 |
| `claim_diagnosis` | 536,655 |
| `claim_procedure` | 95,637 |
| `claim_hcpcs` | 0 (expected) |
| `outpatient_claims` | 779,815 |
| `outpatient_diagnosis` | 2,021,345 |
| `outpatient_procedure` | 293 (expected) |
| `outpatient_hcpcs` | 3,318,394 |
| `carrier_claims` | 4,741,335 |
| `carrier_claim_diagnosis` | 10,122,005 |
| `carrier_claim_line` | 8,845,926 |
| `prescription_drug_events` | 5,552,421 |

**Total: ~36.2 million rows across 13 tables.**

### `LEAD()` window function — "look at the next row" without a self-join
`LEAD(column) OVER (PARTITION BY patient_id ORDER BY date)` returns that
same patient's *next* value of `column`, right there on the current row —
no self-join required. Used this to find each patient's next admission
date for the readmission measure. (`LAG()` is the mirror opposite — looks
at the *previous* row instead.) This class of window function is a core
SQL skill for any sequential/time-series claims analysis: readmissions,
gaps in coverage, medication refill timing, etc. all follow this same
"compare this event to the next/previous event for the same entity" shape.

### Right-censoring — a general problem, not just a readmissions issue
Any measure that looks FORWARD in time from an event (readmission within
30 days, follow-up visit within 7 days, refill within X days) can be
biased if the event happened near the end of your data's date range —
you can't see what happens after the data stops. The fix pattern is
always the same: find the study's last available date, and exclude
events too close to that edge from the denominator, since they can never
be fairly evaluated either way. Worth checking for this on every
time-window-based measure going forward, not just this one.

### `pandas.read_sql()` with a raw psycopg2 connection
Works fine, but pandas will print a `UserWarning` recommending SQLAlchemy
instead — pandas only officially "supports" SQLAlchemy engine objects or a
DB connection string, not a raw DBAPI2 connection like the ones
`psycopg2.connect()` returns. Harmless for our purposes; if it becomes
annoying, the fix is swapping to a SQLAlchemy engine, not a functional
problem to solve urgently.

### Validate a new measure visually before trusting the number
Any time you build a new metric from claims data, it's worth plotting it
against something clinically expected before treating the number as
final — a flat, noisy, or contradictory pattern is often the fastest way
to catch a logic bug, faster than staring at SQL. Built
`scripts/explore_readmissions.py` as a repeatable pattern for this:
pull a few cuts into pandas via `read_sql`, plot with matplotlib, and
specifically look for a known real-world relationship (here: readmission
rate should rise with chronic condition burden) as a validation signal —
not just "does the chart look nice."

### `EXISTS` subquery — checking presence/absence, not counting
`EXISTS (SELECT 1 FROM other_table WHERE ...)` returns TRUE/FALSE for
whether ANY matching row exists — used this for "did this person have a
qualifying claim at all in the window," which is exactly what a HEDIS
numerator usually asks. Cheaper and clearer than `COUNT(*) > 0` for this
purpose, since the database can stop as soon as it finds one match instead
of counting everything.

### `UNION ALL` across different claim-type tables — building one combined signal
When a service (like a mammogram) could legitimately be billed through
more than one claim type (Outpatient OR Carrier), `UNION ALL` combines
both sources into one list to check against, rather than writing the
numerator logic twice or missing one source entirely. Real claims analysis
constantly needs this — a "did they get service X" question is almost
never answerable from a single table.

### Adding a table without disturbing what already works
When we needed year-by-year enrollment data but `beneficiary_summary` was
already 2008-only with several tables' foreign keys pointing at it, the
move was a NEW, separate table (`beneficiary_enrollment_yearly`) rather
than restructuring the existing one. Lower risk, and it's honest about
scope — the new table exists for one specific analytical question, not as
a redesign of the core schema.

### Debugging a measure the same way you'd debug code: eliminate hypotheses one at a time
When the Breast Cancer Screening rate came back far below real-world
benchmarks (18% vs. an expected 60-75%+), the approach was NOT to guess
and adjust until the number "looked right." It was: form a specific,
testable hypothesis (e.g. "maybe we're missing film-based mammography
codes"), check it directly against the data, and only change the query
once a hypothesis was actually confirmed. One hypothesis (HMO coverage)
was checked and ruled out — that's a legitimate, useful outcome too, not
a wasted step. This produced a real audit trail (see
`notes/04_hedis_measures.md`) instead of an unexplained number.

### Know when a data source's own limitations are the answer
CMS explicitly states DE-SynPUF "has no inferential research validity" —
after exhausting every engineerable fix (right-censoring, enrollment
continuity, code completeness) and still seeing a gap to real-world
benchmarks, the correct move was attributing the remainder to this stated
limitation and stopping, not continuing to adjust the query until the
number matched an external benchmark. Chasing a number past what the data
can honestly support is itself a mistake worth avoiding — and recognizing
that boundary is as much a skill as finding a bug.

### Precompute-then-join beats per-row correlated subqueries at scale
For the risk score, each diagnosis-code lookup (metastatic cancer, chemo
treatment, metabolic syndrome, chronic pain) was built as its own small
CTE — filter the indexed diagnosis tables down to matching rows FIRST, get
the small distinct list of beneficiary IDs that have that condition, THEN
`LEFT JOIN` that small list into the final scoring query. The alternative
— a correlated `EXISTS` subquery re-checked for every one of 116,352
beneficiaries against the full 12M+ row diagnosis tables — would force a
nested-loop-style re-scan per beneficiary instead of one indexed filter
pass. Same principle as choosing `COPY` over row-by-row `INSERT`: do the
expensive work once, in bulk, not repeatedly per row.

### Verify before matching — don't trust a code/ID looks "real enough"
Before building the insulin-matching logic, checked whether the data's
`ndc_code` values were actual-format NDCs (they were — real labeler
prefixes, not synthetic placeholders) BEFORE searching for and verifying
real product NDC codes via the web, THEN confirming those specific codes
actually existed in the data before writing any matching SQL. Each step
could have failed and changed the plan (fake-looking codes -> don't
bother matching; unverifiable NDCs -> don't guess; zero matches in data ->
don't build on nothing). Never assume an identifier is matchable just
because it looks plausible.

### Prefix matching on identifiers with variable suffixes
NDC codes vary in their last segment by package size (vial vs. pen vs.
different fill quantities) while the labeler+product prefix stays
constant for "the same drug." Matched on `LIKE 'prefix%'` against the
first 9 digits rather than requiring an exact 11-digit match — catches
all package variants of a verified product without needing to enumerate
every possible suffix.

### Calibrating a threshold against an external benchmark, not by feel
When the cancer metastatic tier still looked too high after the first fix,
the move was NOT to nudge the threshold once and hope — it was to
systematically test several concrete options (any-position vs. primary-
position; 1, 2, and 3+ distinct claims) and lay them out side by side
against a real external benchmark (SEER's published metastatic-at-diagnosis
rate) before picking one. This turned a subjective "does this look right"
judgment call into a comparison table with a defensible reason for the
final choice — and the choice wasn't simply "lowest false-positive rate
wins": a stricter option (primary-position) was rejected despite scoring
better on paper, because it risked excluding real cases for a clinically
understood reason (metastatic disease often gets coded as a secondary,
not primary, diagnosis). Numbers alone don't make the decision — the
reasoning behind picking among close options is the actual skill.

### Re-validate after any weight/logic change — don't assume it still holds
After recalibrating the cancer and diabetes logic, the readmission
dose-response check (built to validate the ORIGINAL score) was re-run
before trusting the new version — changing underlying weights could have
broken a relationship that was true before the change. It held, and even
improved. The lesson: a validation check is only proof for the exact
version of the logic it was run against; any change to that logic
re-opens the question.

### Know when a limitation is a scale problem, not a completeness problem
When the insulin match rate stayed low even after adding verified
products, the next step was quantifying the actual size of the problem
(261,366 distinct NDC codes among diabetics alone) rather than continuing
to add individual drugs one at a time. That number reframed the issue:
this wasn't "we're missing a few more products," it was "manual
verification can never scale to this," which pointed to the correct kind
of fix (a real NDC-to-therapeutic-class crosswalk) instead of more
iterations of the same approach.

### Mermaid diagrams render natively on GitHub Markdown
A ` ```mermaid ` code block containing `erDiagram` (or `flowchart`, etc.)
renders as an actual diagram directly on GitHub — no image file, no extra
tooling, no separate rendering step. Used this for the schema ERD. Good
default choice for any diagram in a repo's docs, since it stays plain text
(diffable, editable) but displays visually where it's read.

### Never invent a number for a business-impact section — search and cite it
When asked to add financial framing to the write-up, the readmission cost
figure and the national Medicare readmission cost figure were both
verified via web search against published sources (a PMC-indexed Medicare
heart-failure cost study; CMS-focused readmission cost analyses) rather
than estimated from general knowledge. Same discipline as the earlier NDC
verification — a plausible-sounding dollar figure presented as fact is a
fabrication risk, even in a portfolio/illustrative context. Every
"illustrative" number in this project is illustrative in its *use*
(applying it to this specific dataset), never in its *sourcing*.

---

## HEDIS / Measure Notes
See `notes/04_hedis_measures.md` for individual measure definitions
(denominator/numerator logic, exclusions, results), and
`notes/05_risk_stratification.md` for the risk score's full spec, clinical
weighting rationale, and validation. This file stays focused on general,
transferable technique.


The Carrier Claims download links on the CMS Sample page point to
`http://downloads.cms.gov/...` instead of `https://`, even though the page
itself is secure. Modern browsers (Chrome, Edge) block this as "can't
download securely" — a mixed-content protection, not a sign anything is
actually wrong with the file. Fix: manually change `http://` to `https://`
in the URL and try again; `downloads.cms.gov` supports HTTPS even though
CMS's own link doesn't use it.

### Claim header + line items — a genuinely different (and more realistic) shape
Carrier Claims (physician/professional claims) aren't one-row-per-claim like
Inpatient/Outpatient. They're a **header** (`carrier_claims`: just an ID,
member, and date range) plus up to **13 service lines** per claim
(`carrier_claim_line`), each with its own physician, HCPCS code, and
payment amounts. This is the standard shape of a real professional (837P)
claim — one visit can bill several distinct, separately-priced services.

**`LINE_ICD9_DGNS_CD` is worth understanding specifically:** each service
line points back to *which* claim-level diagnosis it was billed against.
That's the actual mechanism of "medical necessity" linkage in claims data —
a service isn't just associated with a claim, it's justified by a specific
diagnosis on that claim.



## Git / GitHub Workflow

### Commands used to get this repo live

| Command | What it does |
|---|---|
| `git init` | Turns the current folder into a git repo |
| `git add .` | Stages all changed/new files for the next commit |
| `git status` | Shows what's staged vs. unstaged vs. ignored — **always check this before committing** |
| `git rm --cached <file>` | Un-stages a file without deleting it from disk (used to remove `column_check.txt` after it was accidentally staged) |
| `git commit -m "message"` | Creates a commit from everything staged |
| `git remote add origin <url>` | Links your local repo to a GitHub repo |
| `git pull origin main --allow-unrelated-histories` | Pulls down commits GitHub made (e.g. the LICENSE file added via the web UI) that your local repo doesn't share history with |
| `git push origin main` | Uploads your local commits to GitHub |

### Ongoing workflow (every session from now on)

```bash
git add .
git commit -m "short description of what changed"
git push
```

No remote setup or merge steps needed again — that was one-time.

### Gotchas hit

- **Always run `git status` before committing, not just `git add .`** — that's how we caught `column_check.txt` (a throwaway debug file) before it got permanently baked into history.
- **Double-check `.env` never appears in `git status`'s staged list.** `.gitignore` handled this correctly for us, but this is worth manually confirming every time, not just trusting blindly — a leaked DB password is a real (if low-stakes, locally-scoped) mistake to avoid building a habit of skipping.
- **"unrelated histories" error** — happens when your local repo and a GitHub repo each have their own independent first commit (e.g., you initialized locally AND added a LICENSE through GitHub's web UI). Fix: `git pull ... --allow-unrelated-histories` once, to merge the two starting points.
- **Vim opens for merge commit messages** — if you see `-- INSERT --` or a comment-only screen with `~` lines down the side, that's vim. To save and exit: press `Esc`, type `:wq`, press `Enter`. (This trips up almost everyone the first time.)
- **License choice**: MIT License — standard for portfolio work, permissive, GitHub can auto-generate it at repo creation. Note this only covers *your code*; the CMS SynPUF data itself has separate terms (public domain, no DUA), already documented in `data/raw/README.md`.

### Repo
https://github.com/brakonsc/payer-claims-portfolio

---

## Next up
- Second HEDIS-family measure (likely a preventive screening — different
  SQL pattern: age/gender eligibility + presence/absence of a service,
  rather than a time-gap window function)
- Then: risk stratification (HCC-style chronic condition scoring)