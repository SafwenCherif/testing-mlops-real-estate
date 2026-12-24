// Same chain as GitHub Actions, plus deployment to the local Minikube cluster.
pipeline {
    agent any
    triggers { githubPush() }
    parameters {
        booleanParam(name: 'DEMO', defaultValue: false, description: 'Run the live one-ad pipeline')
        booleanParam(name: 'PUBLISH', defaultValue: true, description: 'Push the image to GHCR (develop only)')
        booleanParam(name: 'DEPLOY', defaultValue: true, description: 'Rolling update on Minikube')
    }
    environment {
        VENV = "${WORKSPACE}/.venv"
        IMAGE = "realestate-api:${BUILD_NUMBER}"
    }
    stages {
        stage('Install') {
            steps {
                sh 'python3.11 -m venv $VENV && $VENV/bin/pip install -q -r requirements-dev.txt && $VENV/bin/pip install -q --no-deps -e .'
            }
        }
        stage('Train on sample') { steps { sh '$VENV/bin/python ci/train_ci.py' } }
        stage('Tests')           { steps { sh '$VENV/bin/pytest -v' } }
        stage('Demo pipeline') {
            when { expression { params.DEMO } }
            environment {
                DATABASE_URL = "sqlite:///${WORKSPACE}/data/demo.db"
                MODEL_DIR = "${WORKSPACE}/data/champion"
            }
            steps {
                sh '''
                  rm -f data/demo.db
                  $VENV/bin/dvc remote add -f --local -d local /tmp/dvc-storage
                  $VENV/bin/python -m realestate.cli import-history --csv tests/fixtures/sample.csv
                  $VENV/bin/python -m realestate.cli run --demo
                '''
            }
        }
        stage('Build image') { steps { sh 'docker build -f docker/Dockerfile -t $IMAGE .' } }
        stage('Publish to GHCR') {
            // unset on the first build after adding the parameter, which counts as yes
            when { expression { params.PUBLISH != false && env.GIT_BRANCH?.endsWith('develop') } }
            steps {
                // the token lives in Jenkins' credential store (ID "ghcr"), never in Git
                withCredentials([usernamePassword(credentialsId: 'ghcr',
                        usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')]) {
                    sh '''
                      set -e
                      repo=$(git config --get remote.origin.url | sed -E 's#.*github.com[:/]##; s#[.]git$##' | tr 'A-Z' 'a-z')
                      image="ghcr.io/$repo/api"
                      export DOCKER_CONFIG=$(mktemp -d)   # do not touch the user's own docker login
                      trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                      echo "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
                      docker tag $IMAGE "$image:jenkins-$BUILD_NUMBER"
                      docker push "$image:jenkins-$BUILD_NUMBER"
                    '''
                }
            }
        }
        stage('Deploy to Minikube') {
            when { expression { params.DEPLOY } }
            steps {
                sh '''
                  minikube image load $IMAGE
                  kubectl apply -f k8s/00-namespace.yaml -f k8s/configmap.yaml -f k8s/service.yaml
                  sed "s|image: realestate-api:1.0|image: $IMAGE|" k8s/deployment.yaml | kubectl apply -f -
                  kubectl -n realestate rollout status deployment/realestate-api --timeout=180s
                '''
            }
        }
    }
}
