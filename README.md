# IBW Reconciliation App

**Version 0.0.1** · Institute of Beauty and Wellness

A standalone **Windows desktop application** that replaces the manual monthly
tuition reconciliation process. Staff upload two reports each month — one from
**QuickBooks**, one from **Advantage** — and the app maps student payments and
attendance hours into the correct reconciliation sheet, runs all 28 columns of
calculations, flags issues, and exports a clean consolidated Excel workbook.

The app runs **entirely offline**. All state (student roster, prior-month
carry-forwards, name-match corrections) lives in a single local SQLite file.

> This is the initial `v0.0.1` foundation. See [Status](#status--scope) for what
> is implemented and what is intentionally deferred.

---

## What it does

1. Parse a QuickBooks A/R — Tuition `.xlsx` (payments, Col I).
2. Parse a legacy Advantage attendance `.xls` (monthly hours, Col Q).
3. Fuzzy-match students across QuickBooks, Advantage and the local roster.
4. Carry forward prior-month balances (Col H / P / K).
5. Run the full 28-column reconciliation formula engine with all
   division-by-zero / floating-point / missing-ledger guards from the spec.
6. Let staff review name matches and edit manual columns in a grid.
7. Export `IBW_Reconciliation_[YYYY-MM].xlsx` — one sheet per school + program.

---

## Architecture

The code is split into **UI-independent core logic** and a **PyQt6 UI** so the
core can be unit-tested without a display.

```
main.py                     # entry point (launches the PyQt6 app)
ibwrecon/
  config.py                 # schools, programs, 28-column spec, mappings
  models.py                 # dataclasses (Student, ReconRow, QBPayment, …)
  database.py               # SQLite layer (roster, monthly data, aliases)
  program_map.py            # Advantage 'Program Version' -> program mapping
  matching.py               # fuzzy name matching (RapidFuzz + fallback)
  reconciliation.py         # the 28-column formula engine
  service.py                # orchestration + month carry-forward
  excel_writer.py           # consolidated .xlsx output
  baseline.py               # first-run import of existing spreadsheets
  parsers/
    quickbooks.py           # QB .xlsx parser
    advantage.py            # Advantage .xls parser
  ui/                       # PyQt6 screens (home, upload, match, grid, summary,
                            #   roster, baseline)
packaging/
  IBWReconApp.spec          # PyInstaller build spec
  installer.iss             # Inno Setup installer script
.github/workflows/
  build-windows.yml         # builds the .exe + installer on a Windows runner
tests/                      # pytest suite for the core logic
```

---

## Development

Requires Python 3.11+.

```bash
# Install runtime + dev dependencies
pip install -r requirements-dev.txt

# Run the test suite (no display required)
python -m pytest

# Launch the app
python main.py
```

The local database is created at:

* **Windows:** `C:\Users\<user>\AppData\Local\IBWReconApp\data.db`
* **Other OSes (dev):** `~/.local/share/IBWReconApp/data.db`

Set the `IBWRECON_DB` environment variable to override the location (used by the
tests).

---

## Building the Windows installer

The app ships as a single `.exe` (PyInstaller) wrapped in a Windows installer
(Inno Setup). Because these are Windows binaries, they are built on a Windows
machine or via the included GitHub Actions workflow.

### Via CI (recommended)

`.github/workflows/build-windows.yml` runs on `windows-latest` on every push to
`main` / `claude/**` and on `workflow_dispatch`. It:

1. installs dependencies and runs the tests,
2. builds `dist/IBWReconApp.exe` with PyInstaller,
3. compiles `Output/IBWReconApp-Setup-<version>.exe` with Inno Setup,
4. uploads both as build artifacts (and publishes a Release on `v*` tags).

Download the installer from the workflow run's **Artifacts** section.

### Locally on Windows

```powershell
pip install -r requirements-dev.txt
pyinstaller --noconfirm packaging/IBWReconApp.spec
# Install Inno Setup 6, then:
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=0.0.1 packaging\installer.iss
```

The installer is written to `Output\IBWReconApp-Setup-0.0.1.exe`.

> **Tip:** drop a `packaging/app.ico` into the repo to give the executable and
> installer a custom icon — the build picks it up automatically if present.

---

## Status & scope

**Implemented in v0.0.1**

- Full 28-column reconciliation engine with all guards (spec §5, §6.4, §11).
- QuickBooks + Advantage parsers with validation and netting rules.
- Fuzzy name matching with green/amber/red buckets and alias persistence.
- SQLite roster / monthly data / aliases / editable program-version map.
- Month-to-month carry-forward.
- All six screens + roster manager + first-run baseline import.
- Excel output matching the spec's formatting rules.
- PyInstaller spec, Inno Setup installer and Windows CI build.
- 36 passing core-logic / integration tests.

**Deferred (per spec §1 "out of scope" and §12 backlog)**

- Chicago program confirmation and IBTC legacy mapping.
- Direct QuickBooks / Advantage API integration.
- Multi-school tabs within a single session run.
- Cloud sync / multi-user, audit log, year-end rollup.

---

*Confidential — Institute of Beauty and Wellness.*
