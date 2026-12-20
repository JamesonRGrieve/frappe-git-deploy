# SPDX-License-Identifier: AGPL-3.0-or-later
import json
from pathlib import Path
from typing import cast

import pytest

from git_deploy import protocol, queue


def _request(sha: str) -> protocol.DeployRequest:
	return protocol.DeployRequest(app="zephyrex_inventory", sha=sha, ref="refs/heads/main", timestamp=1)


def test_write_request_replaces_the_pending_one(tmp_path: Path) -> None:
	queue.write_request(_request("a" * 40), tmp_path)
	path = queue.write_request(_request("b" * 40), tmp_path)
	assert path == tmp_path / "zephyrex_inventory.json"
	assert json.loads(path.read_text()) == {"sha": "b" * 40, "ref": "refs/heads/main", "requested_at": 1}
	assert [p.name for p in tmp_path.iterdir()] == ["zephyrex_inventory.json"]


def test_write_request_leaves_no_partial_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
	def refuse(_source: str, _target: Path) -> None:
		raise OSError("disk full")

	monkeypatch.setattr(queue.os, "replace", refuse)
	with pytest.raises(OSError, match="disk full"):
		queue.write_request(_request("a" * 40), tmp_path)
	assert list(tmp_path.iterdir()) == []


def test_read_status(tmp_path: Path) -> None:
	assert queue.read_status("zephyrex_inventory", tmp_path) is None
	(tmp_path / "zephyrex_inventory.json").write_text(
		json.dumps({"sha": "a" * 40, "state": queue.SUCCEEDED, "detail": "", "updated_at": 5})
	)
	status = cast("queue.DeployStatus", queue.read_status("zephyrex_inventory", tmp_path))
	assert status == queue.DeployStatus("zephyrex_inventory", "a" * 40, queue.SUCCEEDED, "", 5)
	assert status.as_dict()["state"] == queue.SUCCEEDED
