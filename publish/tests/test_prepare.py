"""A new UI build must not change the installed dependencies of older previews."""

import json
import shutil
from unittest.mock import patch

import pytest

from publish import prepare, preview, release


def test_original_workspace_reuses_its_own_modules(tmp_path):
    installed = prepare.ROOT / "web"
    shutil.copyfile(installed / "package-lock.json", tmp_path / "package-lock.json")
    with patch.object(prepare.subprocess, "run") as run:
        prepare.frontend_dependencies(tmp_path)
        run.assert_not_called()
    assert (tmp_path / "node_modules").resolve() == (installed / "node_modules").resolve()


def test_unreviewed_lock_stops_before_installation(tmp_path):
    (tmp_path / "package-lock.json").write_text("{}")
    with patch.object(prepare.subprocess, "run") as run:
        with pytest.raises(ValueError, match="dependency lock"):
            prepare.frontend_dependencies(tmp_path)
        run.assert_not_called()
    assert not (tmp_path / "node_modules").is_symlink()


@pytest.mark.parametrize("lock", [
    "publish/tests/fixtures/mp42-package-lock.json",
    "MacroPulse4_4/web/package-lock.json",
])
def test_isolated_locked_dependencies(tmp_path, lock):
    shutil.copyfile(prepare.ROOT / lock, tmp_path / "package-lock.json")
    with patch.object(prepare.subprocess, "run") as run:
        prepare.frontend_dependencies(tmp_path)
    args, kwargs = run.call_args
    assert args[0][:3] == ["npm", "ci", "--ignore-scripts"]
    assert kwargs["cwd"] == tmp_path and kwargs["check"]


@pytest.mark.parametrize("field,value,reason", [
    ("release", "concurrent", "Production changed"),
    ("seed", "bbbbbbbbbbbb", "Production seed differs"),
    ("status", "degraded", "Production changed"),
])
def test_deployment_refuses_unexpected_target(tmp_path, field, value, reason):
    cache = tmp_path / "web/.cache"
    cache.mkdir(parents=True)
    (cache / "batch.json").write_text(json.dumps({"batch_id": "a" * 64}))
    state = {"status": "ok", "release": "previous", "seed": "a" * 12, "batch": "c" * 12}
    state[field] = value
    with (
        patch.object(release.subprocess, "check_output", return_value=json.dumps(state)),
        pytest.raises(SystemExit, match=reason),
    ):
        release.check_target(tmp_path, "previous")


def test_explicit_preview_rejects_wrong_version_and_batch(tmp_path):
    target = {"build": "build-test", "release": "demo", "port": 5455}
    (tmp_path / "release.json").write_text(json.dumps(target))
    (tmp_path / "inputs.json").write_text(
        json.dumps({"snapshot": {"web/.cache/batch.json": "expected"}})
    )
    for version, reason in (("other", "Local release"), ("demo", "Local snapshot")):
        with (
            patch.object(preview, "verify", return_value=(None, version, {})),
            pytest.raises(SystemExit, match=reason + " differs"),
        ):
            preview.checked_work(tmp_path)
