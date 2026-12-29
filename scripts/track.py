"""Mirror aggregate reports into the local MLflow store without source rows."""

import json
import os
from pathlib import Path

os.environ["MLFLOW_ENABLE_TELEMETRY"] = "false"


def track():
    import mlflow

    folder = Path("artifacts/tracking").resolve()
    folder.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri("sqlite:///" + (folder / "experiments.db").as_posix())
    target = mlflow.get_experiment_by_name("ResolveAI")
    if target is None:
        mlflow.create_experiment(
            "ResolveAI", artifact_location=(folder / "artifacts").as_uri()
        )
    mlflow.set_experiment("ResolveAI")
    for path in sorted(
        Path("reports").glob("*-*-????????-????-????-????-????????????.json")
    ):
        report = json.loads(path.read_text())
        evaluation = report["evaluation"]
        runs = mlflow.search_runs(
            filter_string=f"tags.evaluation = '{evaluation}'", output_format="list"
        )
        if any(run.info.status == "FINISHED" for run in runs):
            continue
        with mlflow.start_run(
            run_name=report["task"] + "-" + report["split"],
            tags={"evaluation": evaluation},
        ):
            mlflow.log_params(
                {
                    key: report[key]
                    for key in (
                        "run",
                        "task",
                        "model",
                        "split",
                        "commit",
                        "dataset",
                        "checksum",
                    )
                }
            )
            mlflow.log_metrics(
                {
                    k: report[k]
                    for k in (
                        "macro_f1",
                        "coverage",
                        "p95_ms",
                        "n",
                        "error_when_accepted",
                    )
                    if report[k] is not None
                }
            )
            mlflow.log_dict(
                {"matrix": report["confusion"], "labels": report["labels"]},
                "confusion.json",
            )
    print(
        "Completed MLflow runs",
        sum(
            run.info.status == "FINISHED"
            for run in mlflow.search_runs(output_format="list")
        ),
    )


if __name__ == "__main__":
    track()
