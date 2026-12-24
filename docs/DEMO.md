# Demo guide: the whole chain, live

All commands run from the project folder.

## 0. Before the defence (not live)
```bash
sudo systemctl start docker
scripts/start.sh --airflow
grep PASSWORD .env            # logins: user "admin" for Airflow and Grafana
```
Run the DAG once with `demo` off, so that MLflow has a champion and the images are built.

| Service | Address |
|---|---|
| Airflow | http://localhost:8081 |
| MLflow | http://localhost:5000 |
| API docs | http://localhost:8000/docs |
| Grafana (dashboard "Tunisian real estate") | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

## 1. Turn demo mode on
| Where | How |
|---|---|
| Airflow | DAG `tunisian_real_estate` → ▶ Trigger → tick **demo** → Trigger |
| Terminal | `python -m realestate.cli run --demo` (uses the local SQLite database) |
| GitHub | Actions → CI/CD → Run workflow → tick **demo** |
| Jenkins | Build with Parameters → tick **DEMO** |

Demo mode reads results page 1 and keeps the first ad that has a price and is not yet known.
Off, the DAG reads `max_pages` pages (default 2) and keeps every new ad.

## 2. Live order (rehearsed: the demo DAG took about one minute)
1. **Airflow**: trigger with `demo`, open the *Graph* view and watch the tasks turn green.
2. **Scraping and geo**: log of `scrape_geocode_load` (ad URL, price, coordinates).
3. **Database**:
   ```bash
   docker compose -f docker/docker-compose.yml --env-file .env exec postgres \
     psql -U realestate -d realestate -c 'select "City","SalePrice",scraped_at from raw_listings order by scraped_at desc nulls last limit 3'
   ```
4. **DVC**: log of `dvc_version` (old hash → new hash), then `git diff data/listings.csv.dvc`.
5. **MLflow**: experiment `tunisian-apartment` (four runs, compare metrics), *Models* (alias `champion`).
6. **API**: `/docs` → `POST /predict`.
7. **Monitoring**: send traffic with `python client_k8s.py http://localhost:8000`, then show Grafana.
8. **CI/CD**: change something small, push to `develop`, show *Actions* and the image under *Packages*.
9. **Kubernetes**: see below.

## 3. Kubernetes
```bash
minikube start --driver=docker --cpus=2 --memory=2200
docker build -f docker/Dockerfile -t realestate-api:1.0 .
minikube image load realestate-api:1.0
kubectl apply -f k8s/
kubectl -n realestate get pods
minikube service realestate-api -n realestate --url
```
Zero-downtime update: keep `client_k8s.py <url>` running, then
```bash
docker tag realestate-api:1.0 realestate-api:2.0
minikube image load realestate-api:2.0
kubectl -n realestate set image deployment/realestate-api api=realestate-api:2.0
kubectl -n realestate rollout status deployment/realestate-api
kubectl -n realestate rollout undo deployment/realestate-api
```

## 4. Jenkins
Jenkins must run on this machine (it needs `docker`, `kubectl`, `minikube`, `python3.11`).
Create a *Pipeline* job from SCM: this repository, branch `develop`, script `Jenkinsfile`.
For the webhook, relay GitHub to the local Jenkins:
`npx smee-client --url https://smee.io/<channel> --target http://localhost:8080/github-webhook//`
(double slash intended, see `SETUP.md`).

## 5. Change scenarios (demo off)
| Change | File | What should happen |
|---|---|---|
| A model parameter or a new candidate | `src/realestate/training.py` | tests run; next DAG run compares it with the champion |
| An API field | `api/app.py`, `tests/test_api.py` | tests run; new image on GHCR |
| Replicas or resources | `k8s/deployment.yaml` | `kubectl apply -f k8s/` |
| More pages per day | DAG parameter `max_pages` | more ads, new data version |
| A broken test | any | the image is **not** published |

CI publishes the model committed in `api/model/`. To publish a newly trained one:
```bash
python -m realestate.cli train && python -m realestate.cli export
git add api/model && git commit -m "Project: new champion" && git push
```
That uses the local database and MLflow, not the Docker ones.

## Notes
- The GitHub demo job uses the 300-row sample, and Mubawab may refuse GitHub's addresses.
- After changing `api/` or `src/`, rebuild the stack with `scripts/start.sh --airflow`.
