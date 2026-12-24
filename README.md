# Zippto Night Owl: does midnight delivery burn cash or build a habit?

India AI Open, Round 2, Data Analyst (Build).

## Run it
1. Download the dataset: https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip
2. Unzip it into `data/raw/`
3. `pip install -r requirements.txt`
4. `python src/build.py`
5. `python src/answers.py` writes [docs/answers.md](docs/answers.md)
6. `python src/experiment.py` writes [docs/experiment.md](docs/experiment.md)
7. `python src/simulator_inputs.py` prepares the simulator
8. `streamlit run app/streamlit_app.py` opens the dashboard
9. `python tests/crosscheck_pandas.py` recalculates every answer independently. `tests/test_model.py` and `tests/test_app.py` check the simulator and dashboard

`build.py` runs the files in `sql/` in order, prints the data-quality tables, and stops if any check fails.

| File | What it does |
|---|---|
| `sql/01_load_raw.sql` | Loads the CSVs untouched, orders as text |
| `sql/02_clean.sql` | One table per fix |
| `sql/03_audit.sql` | Rows affected by each issue, and before/after counts |
| `sql/04_margin.sql` | Contribution margin for every order |
| `sql/05_checks.sql` | 14 checks that must all be 0 |
| `sql/06_experiment.sql` | One row per assigned customer, and per customer-week |
| `app/` | Dashboard. `model.py` holds the simulator's arithmetic |
| `sql/questions/` | One query per business question |

See [data quality](docs/data_quality.md) and [unit economics](docs/unit_economics.md) for findings, and [docs/ai_log.md](docs/ai_log.md) for where AI was used.
