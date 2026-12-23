# Data Quality Observatory

[Public benchmark dashboard](https://vikash219.github.io/data-quality-observatory/) · Local FastAPI scanner with configurable built-in rules and SQLite execution history.

Profiles the official UCI Online Retail dataset (541,909 transaction lines; Daqing Chen, 2015, DOI 10.24432/C5BW33, CC BY 4.0). Source bytes are checked against a pinned SHA-256; no source rows or customer IDs are published. Rule flags are policy exceptions, not labeled errors. Cancellations are intentionally exempt from positive sale-quantity checks; duplicate rows can be legitimate.

## Run
```bash
pip install -r requirements.txt
python benchmarks/run.py
uvicorn app:app --host 127.0.0.1 --port 8000
python -m unittest discover -s tests -v
```

The public dashboard is a read-only interactive benchmark explorer, not a hosted ingestion API. The local scanner accepts CSV up to 20 MB / 200,000 rows and lets the operator choose safe built-in rules. Scores and history are stored locally. The full real-data benchmark is run directly in Python (no interactive CSV size limit). Missing columns are skipped explicitly; raw flags should be reviewed.

## Results
- Full source: 541,909 rows; 97.45% weighted rule score; 140,305 rows flagged by one or more controls.
- Controlled injection: 5,100 rows; 1,097 of 1,100 injected defects detected (99.73% recall, 100% precision). This is a synthetic challenge on clean rows, not a real-world labeled detection estimate.
- Causal robust (median + MAD) daily volume detector: five of eight injected daily shifts detected. Natural flagged days are unlabeled.
- Six unit/API tests passed locally.

The tool is a local prototype, not a Databricks/production monitoring deployment. The rule dimensions and thresholds are configurable by code; automatic notifications, enterprise SSO, scheduler and source-system connectors are not included. No employer data or logic was copied.
