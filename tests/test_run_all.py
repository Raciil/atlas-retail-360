from generator import cli
from generator.config import Profile
from generator.manifest import verify_manifest
from generator.run_all import run_all

SPEC = Profile("TEST", 600, 200, 60, 0, 120)


def test_micro_writes_sixteen_cases(tmp_path):
    written = cli.write_micro(tmp_path)
    assert list(written) == [f"T{n:02d}" for n in range(1, 17)]
    for cid in written:
        assert verify_manifest(tmp_path / cid) == [], cid
    t15 = {r["source"]: r for r in written["T15"]}
    header = (tmp_path / "T15" / "order_lines" / "order_lines__B0001_FULL.csv").read_text().splitlines()[0]
    assert header.endswith(",op") and t15["order_lines"]["rows"] == 4
    assert {r["source"] for r in written["T12"]} >= {"crm_customers", "customer_segment_events"}


def test_run_all_passes_every_step(tmp_path):
    report = run_all(42, SPEC, tmp_path)
    assert len(report) == 3 + 12
    assert all(ok for _, ok, _ in report), [r for r in report if not r[1]]
    assert (tmp_path / "test" / "I05" / "manifest.json").exists()
