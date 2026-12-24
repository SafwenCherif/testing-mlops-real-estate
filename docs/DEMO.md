# Walkthrough for the defence

## Before (do not do live)
1. `scripts/start.sh --airflow`, then run the DAG once with `demo = false` so MLflow has a champion.
2. `minikube start`, deploy `realestate-api:1.0`, send a few predictions so Grafana has data.
3. Rehearse and time everything: training alone takes about two minutes.

## Live
| What to show | Where |
|---|---|
| Trigger the DAG with `demo = true` | Airflow :8081 |
| One ad scraped, its coordinates, the row loaded | logs of `scrape_geocode_load` |
| Old and new data hash | logs of `dvc_version` |
| Four runs, metrics, champion alias | MLflow :5000 |
| Price a flat | API :8000/docs |
| Traffic, predictions, drift table | Grafana :3000 |
| Push to `develop`; tests, then image on GHCR | GitHub Actions |
| Rolling update with `client_k8s.py` running | Jenkins and `kubectl get pods -w` |

The live GitHub variant of the pipeline: Actions → CI/CD → *Run workflow* → tick `demo`.
It uses the 300-row sample, and Mubawab may refuse GitHub's addresses, so test it beforehand.

## The demo ad
`--demo` takes the first ad of page 1 that has a price and is not already in the database,
so there is always a visible change. If page 1 holds no new priced ad, nothing is added.

## Jenkins webhook
A local Jenkins is not reachable from GitHub: relay the webhook with `smee.io`
(payload URL in GitHub, `smee -u <channel> -t http://localhost:8080/github-webhook/`).
