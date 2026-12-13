# Setup — CityPulse Team 06 (POS medallion pipeline)

Goal: from a fresh clone to a passing end-to-end pipeline run in **≤ 10 minutes**.

## 1. Prerequisites

- Python **3.11+** (`python3 --version`; on Windows the `py` launcher works too)
- Git (`git --version`)
- ~1 GB free disk space (virtualenv + pandas/matplotlib wheels)
- No API keys or secrets are needed for a local run (see §4)

## 2. Clone

```bash
git clone https://github.com/AiHello-ux/citypulse-team-06.git
cd citypulse-team-06
```

## 3. Virtual environment

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Sanity check: `which python` (Linux/macOS) or `Get-Command python` (Windows)
must point inside `.venv` (path ends in `.venv/bin/python` or `.venv\Scripts\python.exe`).

## 4. Secrets

The pipeline reads committed CSVs only, so no secret is required locally.
If you ever need one (e.g. tooling that calls the GitHub API):

```bash
cp .env.example .env
chmod 600 .env
```

`.env` is git-ignored — never commit it. Verify with
`git check-ignore .venv .env` (both paths must be reported as ignored).

## 5. Verify

```bash
python -c "import pandas, numpy, matplotlib; print('deps ok')"
python scripts/bronze.py
python scripts/silver.py
python scripts/gold.py --city ALL
python scripts/bi.py
```

Expected results on the committed 1,235-row dataset:

- Bronze audit: 1,235 raw → **1,119 rows**, `Remaining null cells: 0`
- Silver: shape `(1119, 25)`, 0 nulls
- Gold: 14 `reports/gold_*.csv` files; `gold_executive_topline.csv` shows
  914 settled receipts and `Net_Sales_USD = 295301.62`
- BI: 11 chart PNGs in `reports/` (01–11)

Optional presentation rebuild: `python presentation/build_deck.py` (13 slides).

**Cold-run timing:** see the measured line at the end of this file.

## 6. Troubleshooting

1. **`python3: command not found`** — install Python 3.11+ from python.org or
   your distro package manager; on Windows use the `py` launcher (`py -3 --version`).
2. **`ModuleNotFoundError: No module named 'pandas'`** — the venv is not
   activated or dependencies were never installed. Activate (§3), confirm
   `which python` points into `.venv`, then re-run
   `pip install -r requirements.txt`.
3. **`pip install` times out / network error** — retry once (pip resumes from
   its cache); on a flaky connection run
   `pip install -r requirements.txt --timeout 120`.
4. **`Permission denied` writing `.venv`** — delete any stale `.venv` folder
   created by a different Python version, then recreate it (§3). Do not run
   pip with `sudo`.
5. **Pipeline finds no input file** — you are not in the repo root. `cd` to the
   clone directory; scripts use repo-relative paths like `data/raw_data.csv`.

## Cold-run record

- Author cold run (fresh clone → §5 green): **1m 59s** on 2026-12-13 —
  fresh `git clone`, new `.venv` (Python 3.14, Windows/PowerShell),
  `pip install --no-cache-dir -r requirements.txt`, import check, then
  bronze → silver → gold (`--city ALL`) → bi; topline verified
  (914 settled receipts, net $295,301.62, 0 nulls).
- Independent teammate cold run (did not author this guide): pending — please
  log your time and any failed step here or in the PR.
