# PMO Control Tower: Mine Implementation Project

**English** | [Português](README.pt-BR.md)

A multi-page Dash app that monitors a capital project, the implementation of an iron-ore mine, through Earned Value Management (EVM), a dependency-aware schedule simulator, Monte Carlo risk analysis, a baseline-vs-actual Gantt chart and a per-manager performance view.

## Overview

A project management office (PMO) on a large capital project has to answer a few questions over and over. Are we on budget? Are we on schedule? What finish date and final cost are realistic once known risks are included? Which manager owns each variance?

This app answers those questions from a single SQLite database. The database is seeded with a fictional project: 16 baseline tasks across 7 phases (engineering, permitting, procurement, infrastructure, civil works, assembly and commissioning), 10 managers, a monthly planned cash flow, 4 resource pools and 2 risk events. The reference status date is **17 Sep 2025**.

It is meant for PMO analysts, project directors and functional managers. The UI text is in Brazilian Portuguese and amounts are shown in BRL (R$).

## Key features

| Page (route) | What it does |
|---|---|
| **Control Panel (KPIs)** `/` | KPI cards (project, director, report date, status, % complete measured as EV / budget). Shows a task-status donut and a team scoreboard with each manager's EV progress, planned cost and actual cost. |
| **Financial Management (EVM)** `/financeiro` | Pick a status date to get CPI, SPI, EV, AC and PV. Shows a cost S-curve (cumulative planned cash flow vs. cumulative actual cost) and the budget split between CAPEX and OPEX. |
| **Resource Simulator** `/simulador-recursos` | Moves the project forward to a chosen date. A task starts once its planned start has passed, its predecessors are complete and its resource needs fit the available capacity. Its duration is adjusted by the productivity factor of the human resources assigned to it. New statuses are written back to the database. Shows a simulation log, counts of tasks waiting on dependencies or resources, a resource-utilization chart and a table of waiting tasks. |
| **Risk Analysis (Monte Carlo)** `/simulador-risco` | Takes a start date and a number of iterations (default 5,000). Each iteration samples task durations and costs from triangular distributions (optimistic / most likely / pessimistic), triggers risk events by their probability and chains tasks finish-to-start. Reports P50/P90 finish date and cost, histograms of both, and how often each risk fired. |
| **Detailed Schedule (Gantt)** `/gantt` | Baseline and actual bars for each task. Tooltips show the start and finish variance in days (late / early / on time). |
| **Manager Performance** `/desempenho-gerentes` | Select a manager in the scoreboard to see CPI and SPI gauges (red < 0.95, amber 0.95–1.05, green > 1.05) and that manager's task list. |

### Calculation engines (`engines.py`)

- **EVM.** PV is the planned monthly disbursement summed up to the status month. EV = Σ(% complete × most-likely cost). AC = Σ actual cost. CPI = EV / AC and SPI = EV / PV.
- **Resource simulation.** An iterative scheduler that checks dependencies and resource capacity, then saves task status, actual start and actual finish to SQLite.
- **Monte Carlo.** Triangular sampling plus probabilistic risk events and finish-to-start scheduling. Returns the distribution of completion dates and total costs.
- **Completion predictor.** `train_and_predict_completion` fits a scikit-learn linear regression of finish delay on duration and cost for completed tasks. It is implemented but not used by any page yet.

## Tech stack

- **Python** with **Dash 3** in multi-page mode (`use_pages=True`)
- **Dash Bootstrap Components** (Slate theme), **Dash Iconify** and custom CSS in `assets/style.css`
- **Plotly** (Express and Graph Objects): donut, S-curve, histograms, timeline and gauge charts
- **pandas**, **NumPy** and **scikit-learn**
- **SQLite** through the standard-library `sqlite3` module

## Data model

| Table | Contents |
|---|---|
| `gerentes` | Management team: name, area/role |
| `portfolio` | Project header: name, code, director, approved budget, overall status |
| `tarefas` | Approved baseline: phase, task, cost type (CAPEX/OPEX), planned dates, three-point duration and cost estimates, predecessors (comma-separated IDs), priority, critical-path flag, responsible manager |
| `status_tarefas` | Progress for each task: status, % complete, actual start/finish, actual cost |
| `recursos` | Resource pools: type, available quantity, productivity factor |
| `alocacao_recursos` | Resources each task requires (empty in the seed data) |
| `eventos_risco` | Risk events: probability, impact type, impact value, added cost, affected tasks |
| `fluxo_caixa_planejado` | Planned disbursement per month |

## Project structure

```
app.py                 # Dash entry point: header, sidebar navigation, page container
engines.py             # Resource simulation, EVM, Monte Carlo and ML predictor
setup_database.py      # Creates the schema and seeds projeto_unico.db
projeto_unico.db       # SQLite database with the sample project
assets/style.css       # Dark theme styling
pages/                 # One module per page (01_visao_geral.py ... 06_desempenho_gerentes.py)
requirements.txt
```

## Getting started

Requirements: Python 3.10 or newer. Development used CPython 3.13, and the pinned NumPy version needs at least 3.10.

```bash
git clone https://github.com/anielloheronville/PMO_Control_Tower_Final.git
cd PMO_Control_Tower_Final
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python setup_database.py           # optional: rebuild projeto_unico.db from the seed data
python app.py                      # http://127.0.0.1:8050
```

`requirements.txt` is a full environment export of roughly 280 packages, including TensorFlow and PyTorch. The application code imports only a handful of them, so a lighter install also works:

```bash
pip install dash dash-bootstrap-components dash-iconify plotly pandas numpy scikit-learn
```

- No environment variables are needed.
- For a WSGI deployment, the Flask server is exposed as `app.server`. For example, `gunicorn app:server` works on Linux/macOS.

## Data

All data is **fictional seed data** defined in `setup_database.py`:

- a mine-implementation project with a BRL 150M approved budget
- a baseline running from January 2024 to July 2026
- a progress snapshot taken on 17 Sep 2025

The manager names are placeholders. The Resource Simulator writes its results to `projeto_unico.db`, so the committed database can drift from the seed after simulations. Run `python setup_database.py` to reset it.

## Limitations and next steps

- **Resource constraints are not exercised.** The seed data leaves `alocacao_recursos` empty, so capacity checks never block a task and the utilization chart shows zero usage. Adding allocations would demonstrate the resource logic.
- **In-progress tasks never finish in the simulator.** Tasks seeded as "in progress" have no actual finish date, so they are never completed, and % complete does not advance over time.
- **Monte Carlo scope.** Only `ADD_DIAS` (add days) risk impacts change durations. The `MULT_DURACAO` impact type adds its cost but does not stretch durations. Tasks are scheduled only by finish-to-start links from the chosen start date, which defaults to 15 Jan 2025 while the baseline starts on 15 Jan 2024.
- **Manager EVM differs from the EVM page.** The Manager Performance page pro-rates PV by each manager's share of a hard-coded BRL 150M budget and uses the server's current date rather than a selectable status date.
- **Hard-coded values.** The report date (17 Sep 2025) and the "in execution" status card are fixed in code.
- **Unused predictor.** The ML completion predictor is not shown in the UI.
- **Engineering gaps.** There are no automated tests and no authentication. `requirements.txt` should be trimmed to direct dependencies, and compiled `__pycache__` files are committed.

## Author

[anielloheronville](https://github.com/anielloheronville) on GitHub
