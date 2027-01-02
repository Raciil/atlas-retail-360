"""Pipeline order and secret scan, without Databricks."""
import argparse
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pipeline = load("run_pipeline")
ci = load("ci_local")


def args(**changes):
    return argparse.Namespace(**{"partial": False, "no_publish": False,
                                 "full_refresh": False, **changes})


def test_publish_is_last_and_optional():
    assert [n for n, _ in pipeline.build_steps("dbt", args())] == [
        "seed", "run", "snapshot", "test", "publish"]
    assert [n for n, _ in pipeline.build_steps("dbt", args(no_publish=True))] == [
        "seed", "run", "snapshot", "test"]
    assert pipeline.build_steps("dbt", args(partial=True))[-1][1][-1] == "--partial"


def test_nothing_is_published_after_a_failed_test():
    done = []

    def execute(command):
        done.append(command[0])
        return 1 if command[0] == "test" else 0

    steps = [(n, [n]) for n in ("run", "snapshot", "test", "publish")]
    report = pipeline.run_steps(steps, execute)
    assert done == ["run", "snapshot", "test"]
    assert report["status"] == "FAILED at test"


def test_secret_pattern():
    assert ci.SECRET.search("token: dapi" + "0123456789abcdef" * 2)
    assert not ci.SECRET.search("token: TON_TOKEN_ICI")
