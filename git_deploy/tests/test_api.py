# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two guest endpoints against the site's real Git Deploy Settings. ``status`` is called under
frappe's rate limiter (``__wrapped__``), with no request for it to count; ``deploy`` reads the request,
so it runs whole, from a stand-in request with an address the limiter counts (a few calls, far below
its limit). The request body and signature header are stood in for, and the queue's file hand-off is
replaced, since its directories belong to the host service (tests/test_queue.py tests the queue)."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from git_deploy import api, protocol, queue

if TYPE_CHECKING:
	from git_deploy.git_deploy.doctype.git_deploy_settings.git_deploy_settings import GitDeploySettings

SECRET = "test-webhook-secret"
APP = "git_deploy"
SHA = "b" * 40


class GitDeployApiCase(IntegrationTestCase):
	def setUp(self) -> None:
		self.configure(enabled=1, branch="main", apps=f"{APP}\nnot_installed_app", secret=SECRET)

	def tearDown(self) -> None:
		frappe.db.rollback()
		frappe.clear_document_cache(api.SETTINGS, api.SETTINGS)

	def configure(self, enabled: int, branch: str | None, apps: str, secret: str) -> None:
		settings: GitDeploySettings = cast("GitDeploySettings", frappe.get_single(api.SETTINGS))
		settings.enabled = enabled
		settings.branch = branch
		settings.apps = apps
		settings.webhook_secret = secret
		settings.save()
		frappe.clear_document_cache(api.SETTINGS, api.SETTINGS)


class TestSettings(GitDeployApiCase):
	def test_allows_only_installed_apps_on_the_configured_branch(self) -> None:
		self.assertEqual(api._settings(), (SECRET, frozenset({APP}), frozenset({"refs/heads/main"})))

	def test_branch_defaults_to_main(self) -> None:
		self.configure(enabled=1, branch=None, apps=APP, secret=SECRET)
		self.assertEqual(api._settings()[2], frozenset({"refs/heads/main"}))

	def test_disabled_allows_nothing(self) -> None:
		self.configure(enabled=0, branch="main", apps=APP, secret=SECRET)
		self.assertEqual(api._settings(), ("", frozenset(), frozenset()))


class TestDeploy(GitDeployApiCase):
	def call(self, body: bytes, signature: str | None) -> tuple[dict[str, str], MagicMock]:
		def get_data(cache: bool = False) -> bytes:
			del cache
			return body

		# A request with a method and an address: frappe 16.62's limiter counts it whenever there is a request.
		request = SimpleNamespace(get_data=get_data, method="POST")
		with (
			patch("frappe.request", request, create=True),
			patch.object(frappe.local, "request_ip", "127.0.0.1", create=True),
			patch("frappe.get_request_header", return_value=signature) as header,
			patch.object(queue, "write_request") as write,
		):
			result = api.deploy()
		header.assert_called_once_with(protocol.SIGNATURE_HEADER)
		return result, write

	def test_queues_a_signed_request(self) -> None:
		request = protocol.DeployRequest(app=APP, sha=SHA, ref="refs/heads/main", timestamp=int(time.time()))
		body = request.body()
		result, write = self.call(body, protocol.sign(body, SECRET))
		self.assertEqual(result, {"app": APP, "sha": SHA, "state": queue.QUEUED})
		write.assert_called_once_with(request)
		self.assertEqual(frappe.local.response.http_status_code, 202)

	def test_refuses_a_bad_signature(self) -> None:
		request = protocol.DeployRequest(app=APP, sha=SHA, ref="refs/heads/main", timestamp=int(time.time()))
		body = request.body()
		with self.assertRaises(frappe.PermissionError) as raised:
			self.call(body, protocol.sign(body, "another secret"))
		self.assertEqual(str(raised.exception), api.REJECTED)

	def test_refuses_an_app_not_installed(self) -> None:
		request = protocol.DeployRequest(
			app="not_installed_app", sha=SHA, ref="refs/heads/main", timestamp=int(time.time())
		)
		body = request.body()
		with self.assertRaises(frappe.PermissionError):
			self.call(body, protocol.sign(body, SECRET))


class TestStatus(GitDeployApiCase):
	def test_unknown_app_does_not_exist(self) -> None:
		with patch.object(queue, "read_status") as read, self.assertRaises(frappe.DoesNotExistError):
			api.status.__wrapped__("not_installed_app")
		read.assert_not_called()

	def test_no_status_yet_is_an_empty_state(self) -> None:
		with patch.object(queue, "read_status", return_value=None) as read:
			self.assertEqual(api.status.__wrapped__(APP), {"app": APP, "state": ""})
		read.assert_called_once_with(APP)

	def test_reports_the_host_services_status(self) -> None:
		current = queue.DeployStatus(app=APP, sha=SHA, state=queue.SUCCEEDED, detail="", updated_at=1)
		with patch.object(queue, "read_status", return_value=current):
			self.assertEqual(api.status.__wrapped__(APP), current.as_dict())
