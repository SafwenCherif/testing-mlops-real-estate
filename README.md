# Tunisian apartment price prediction — end-to-end MLOps

```
Mubawab ─> scrape ─> geo ─> PostgreSQL ─> transform ─> DVC snapshot ─> train ─> MLflow registry
   (Airflow, daily)              │                                                 │
                                 │          prediction logs <── FastAPI <── champion
                                 ▼                                  │   │
                          Alibi Detect drift ──> Grafana <── Prometheus │
                                                                        ▼
                     Git push ─> GitHub Actions ─> GHCR      Jenkins ─> Kubernetes (rolling update)
```

| Folder | Content |
|---|---|
| `src/realestate/` | the package: scraping, geo, ETL, features, training, drift, CLI |
| `data/` | entry script and the DVC pointer (the CSV itself is not in Git) |
| `training/`, `registry/` | MLflow training, run comparison, champion alias, export |
| `api/` | FastAPI service and the exported champion |
| `dags/` | Airflow DAG |
| `docker/`, `k8s/`, `monitoring/` | Compose stack, manifests, Prometheus and Grafana |
| `ci/`, `tests/`, `.github/`, `Jenkinsfile` | continuous integration and delivery |
| `notebooks/` | last year's experiments, not part of the pipeline |

## Run locally (Python 3.11)

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt && pip install --no-deps -e .
python -m realestate.cli import-history          # reads data/history.csv
python -m realestate.cli transform               # then: version, train, export, drift
python -m realestate.cli run --demo              # whole chain with one new ad
pytest
```

## Run with Docker

```bash
cp /path/to/tunisian_apartments_geo_final_130.csv data/history.csv   # once
scripts/start.sh --airflow
```

Airflow (:8081) → `tunisian_real_estate` → *Trigger DAG w/ config* → `demo = true`.
Passwords are generated in `.env`, which is never committed.

## Kubernetes (Lab 7)

```bash
minikube start --driver=docker --cpus=2 --memory=2200
docker build -f docker/Dockerfile -t realestate-api:1.0 .
minikube image load realestate-api:1.0
kubectl apply -f k8s/
minikube service realestate-api -n realestate --url
```

See `docs/DEMO.md` for the walkthrough and `docs/REFLEXION.md` for the model results.

## Known limits

- The amenity test for sea view matches the substring "mer" (also "commerce"). It is kept so
  that new rows stay comparable with the historical ones.
- "Champion" is compared on a stable hash-based test set; metrics are on `log1p(price)`.
