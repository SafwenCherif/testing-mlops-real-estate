# Manual setup, step by step

Everything that a person has to do by hand, on this machine or on a new one.

## A. Once per machine

1. Docker running, now and at every boot:
   ```bash
   sudo systemctl enable --now docker
   ```
2. Your user in the `docker` group (`id -nG` must list `docker`).
3. Python 3.11 (`python3.11 --version`) and the project environment:
   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-dev.txt
   pip install --no-deps -e .
   ```
4. The historical data, which is **not in Git** (your partner needs a copy too):
   ```bash
   cp /path/to/tunisian_apartments_geo_final_130.csv data/history.csv
   ```

## B. Start the stack

```bash
scripts/start.sh --airflow
grep PASSWORD .env
```
`.env` is generated with random passwords. Airflow and Grafana both use the user `admin`.

## C. Airflow

1. Open http://localhost:8081 and log in.
2. On a fresh install the DAG is paused: switch on the toggle left of `tunisian_real_estate`.
   Unpaused, it also runs every day at 03:00 UTC while the stack is up.
3. Full run: ▶ → leave `demo` unticked → Trigger.
4. Demo run: ▶ → tick `demo` → Trigger.
5. Click a task → *Logs* to read what it did.

## D. GitHub

Nothing to configure for CI/CD: no secret to create, `GITHUB_TOKEN` is provided by GitHub.

For a **new** repository:
1. Create it empty (no README).
2. `git remote add origin git@github.com:<user>/<repo>.git`, then push `develop` **first**.
3. *Settings → General → Default branch* must be `develop` (the *Run workflow* button only
   appears for workflows on the default branch).
4. *Settings → Collaborators*: add your partner.
5. After the first publish: the image is under *Packages* on your profile. Check its visibility.

Every day:
```bash
git switch develop
git add <files>
git commit -m "Project: what changed"
git push
```
Then *Actions*: `test` and `publish` run by themselves. `demo-pipeline` shows as skipped on a
push, which is normal. To run it: *Actions → CI/CD → Run workflow → tick demo*.

If `publish` ends with `denied` on the very first publish of a repository, use
*Re-run failed jobs*.

## E. Kubernetes (Minikube)

Install:
```bash
curl -LO https://github.com/kubernetes/minikube/releases/latest/download/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
rm minikube-linux-amd64
```
Deploy:
```bash
minikube start --driver=docker --cpus=2 --memory=2200
docker build -f docker/Dockerfile -t realestate-api:1.0 .
minikube image load realestate-api:1.0
kubectl apply -f k8s/
kubectl -n realestate get pods
minikube service realestate-api -n realestate --url
```
Two pods must show `1/1 Running`. Rolling update and rollback: see `DEMO.md`.

## F. Jenkins

1. Java 21 (current Jenkins no longer runs on Java 17):
   ```bash
   sudo apt install openjdk-21-jre
   ```
2. Download and start Jenkins as your own user (keep this terminal open):
   ```bash
   mkdir -p ~/jenkins
   curl -L -o ~/jenkins/jenkins.war https://get.jenkins.io/war-stable/latest/jenkins.war
   JENKINS_HOME=~/jenkins/home /usr/lib/jvm/java-21-openjdk-amd64/bin/java -jar ~/jenkins/jenkins.war --httpListenAddress=127.0.0.1 --httpPort=8080
   ```
3. http://localhost:8080: paste the password from `~/jenkins/home/secrets/initialAdminPassword`,
   *Install suggested plugins*, create your admin user.
4. *New Item* → `realestate` → *Pipeline*:
   - *Triggers*: tick *GitHub hook trigger for GITScm polling*
   - *Pipeline script from SCM* → Git → `https://github.com/<user>/<repo>.git`
   - Branch `*/develop`, script path `Jenkinsfile`
5. Start Minikube (section E), then *Build Now*. The first build reads the parameters; after it,
   the menu becomes *Build with Parameters* (`DEMO`, `DEPLOY`).

## Jenkins: publish to GHCR

1. Create a **classic** token with only `write:packages`:
   https://github.com/settings/tokens/new?scopes=write:packages (set an expiry date).
2. Jenkins → *Manage Jenkins → Credentials → System → Global credentials → Add Credentials*:
   kind *Username with password*, username = your GitHub user, password = the token,
   **ID = `ghcr`**.

Each build of `develop` then pushes `ghcr.io/<user>/<repo>/api:jenkins-<build number>`.
Never put the token in a file, a commit or a screenshot.

## G. Webhook (GitHub → local Jenkins)

1. Open https://smee.io/new and copy the channel address.
2. In a second terminal (keep it open):
   ```bash
   npx smee-client --url https://smee.io/<channel> --target http://localhost:8080/github-webhook//
   ```
   The double slash is intended: smee-client removes one, and Jenkins needs the other
   (without it the delivery fails with `405`).
3. GitHub repository → *Settings → Webhooks → Add webhook*: payload URL = the smee address,
   content type `application/json`, *Just the push event*.
4. Push a commit: Jenkins must start a build by itself.

Anyone who knows the smee address can read what goes through it: use it for testing only.
