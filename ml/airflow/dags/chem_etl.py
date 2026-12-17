"""Daily ETL of a small chemistry dataset."""
from datetime import timedelta

import pendulum
from airflow.decorators import dag, task
from airflow.sensors.filesystem import FileSensor

import chem_etl_lib as etl


@dag(
    dag_id="chem_etl",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=10)},
    tags=["chemistry", "etl"],
)
def chemistry():
    ready = FileSensor(
        task_id="wait_for_csv", fs_conn_id="fs_default", filepath="substances.csv",
        poke_interval=10, timeout=120, mode="reschedule",
    )

    @task
    def extract():
        return etl.extract("/opt/airflow/input/substances.csv")

    @task
    def transform(rows):
        return etl.transform(rows)

    @task
    def load(result):
        return etl.load(result, "/opt/airflow/output")

    rows = extract()
    ready >> rows
    load(transform(rows))


dag = chemistry()
