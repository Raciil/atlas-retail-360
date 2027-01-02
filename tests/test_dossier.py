import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import dossier  # noqa: E402


def test_manifests_keep_their_folders(tmp_path):
    for name in ("micro/clean/T01", "standard/I03", "standard/clean", "micro_flat/T01"):
        (tmp_path / "raw" / name).mkdir(parents=True)
        (tmp_path / "raw" / name / "manifest.json").write_text("{}")
    assert dossier.copy_manifests(tmp_path / "raw", tmp_path / "out") == 3
    assert (tmp_path / "out" / "standard" / "I03" / "manifest.json").exists()


def test_an_artefact_with_a_secret_is_not_copied(tmp_path):
    source = tmp_path / "a.json"
    source.write_text('{"x": "secret-value"}')
    with pytest.raises(SystemExit):
        dossier.copy_checked(source, tmp_path / "b.json", ["secret-value"])
    assert not (tmp_path / "b.json").exists()
