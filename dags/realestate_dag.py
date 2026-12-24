"""Daily ETL, training and monitoring. Trigger with {"demo": true} for the one-ad walkthrough."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

PYTHON = ("cd /opt/project && PYTHONPATH=/opt/project/src "
          "/home/airflow/pipeline/bin/python -m realestate.cli ")

with DAG(
    "tunisian_real_estate",
    schedule="0 3 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    params={"demo": Param(False, type="boolean", description="1 results page, 1 new ad"),
            "max_pages": Param(2, type="integer", minimum=1, maximum=200)},
) as dag:
    commands = {
        "import_history": "import-history",
        "scrape_geocode_load": "scrape {{ '--demo' if params.demo else '--max-pages %d' % params.max_pages }}",
        "transform": "transform",
        "dvc_version": "version",
        "train_and_register": "train",
        "export_champion": "export",
        "detect_drift": "drift",
    }
    tasks = [BashOperator(task_id=name, bash_command=PYTHON + args) for name, args in commands.items()]
    tasks.append(BashOperator(task_id="reload_api",
                              bash_command="curl -fsS -X POST http://api:8000/reload || echo 'API not running'"))
    for upstream, downstream in zip(tasks, tasks[1:]):
        upstream >> downstream
