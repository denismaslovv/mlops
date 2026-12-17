"""Execute the actual DAG in an isolated Airflow container."""
import json
import uuid

from ops_checks import ROOT, record, run


def main():
    project = "chem-etl-test-" + uuid.uuid4().hex[:8]
    compose = ("docker", "compose", "-p", project, "-f", "airflow/compose.yaml")
    run(*compose, "config", "--quiet")
    code = """
import json
from pathlib import Path
import pendulum
from airflow.models import DagBag
bag = DagBag(dag_folder='/opt/airflow/dags', include_examples=False)
assert not bag.import_errors, bag.import_errors
dag = bag.get_dag('chem_etl')
assert dag is not None
run = dag.test(execution_date=pendulum.datetime(2026, 1, 2, tz='UTC'))
assert run.state == 'success', run.state
folder = Path('/opt/airflow/output')
summary = json.loads((folder / 'summary.json').read_text())
assert summary == {'input_rows': 6, 'clean_rows': 4, 'invalid_rows': 1,
                   'duplicates': 1, 'total_amount_mol': 2.75}, summary
print('CHEM_ETL_RESULT=' + json.dumps({
    'dag_id': dag.dag_id, 'state': run.state,
    'tasks': {ti.task_id: ti.state for ti in run.get_task_instances()},
    'summary': summary, 'csv': (folder / 'clean.csv').read_text(),
}))
"""
    try:
        # Run without publishing ports; the standalone UI can be started separately.
        run(*compose, "run", "--rm", "airflow", "airflow", "db", "migrate", timeout=1200)
        # Both containers use the same named airflow-home volume.
        result = run(*compose, "run", "--rm", "airflow", "python", "-c", code,
                     capture=True, timeout=600)
        lines = [line for line in result.splitlines() if line.startswith("CHEM_ETL_RESULT=")]
        if len(lines) != 1:
            raise RuntimeError("Missing DAG result: " + result[-4000:])
        data = json.loads(lines[0].split("=", 1)[1])
        assert set(data["tasks"]) == {"wait_for_csv", "extract", "transform", "load"}
        assert all(state == "success" for state in data["tasks"].values())
        csv_text = data.pop("csv")
        record("hw15.json", data)
        (ROOT / "results" / "hw15_clean.csv").write_text(csv_text, encoding="utf-8")
    finally:
        run(*compose, "down", "-v", "--remove-orphans")


if __name__ == "__main__":
    main()
