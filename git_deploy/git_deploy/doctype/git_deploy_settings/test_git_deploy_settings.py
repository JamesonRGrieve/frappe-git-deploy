# SPDX-License-Identifier: AGPL-3.0-or-later
"""Git Deploy Settings: its schema, and the app list it allows."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import frappe
from frappe.tests import IntegrationTestCase
from git_deploy.tests import schema

if TYPE_CHECKING:
	from git_deploy.git_deploy.doctype.git_deploy_settings.git_deploy_settings import GitDeploySettings

SETTINGS = "Git Deploy Settings"


def _settings() -> GitDeploySettings:
	return cast("GitDeploySettings", frappe.get_single(SETTINGS))


class TestGitDeploySettingsSchema(schema.SchemaCase):
	DOCTYPE = SETTINGS


class TestGitDeploySettings(IntegrationTestCase):
	def test_allowed_apps_are_the_non_blank_lines_trimmed(self) -> None:
		settings = _settings()
		settings.apps = " git_deploy \n\n  frappe\n"
		self.assertEqual(settings.allowed_apps(), ("git_deploy", "frappe"))

	def test_no_apps_allows_none(self) -> None:
		settings = _settings()
		settings.apps = None
		self.assertEqual(settings.allowed_apps(), ())

	def test_saves_valid_app_names(self) -> None:
		settings = _settings()
		settings.apps = "git_deploy\nfrappe"
		settings.save()
		self.assertEqual(_settings().allowed_apps(), ("git_deploy", "frappe"))

	def test_refuses_a_name_that_is_not_an_app_name(self) -> None:
		settings = _settings()
		settings.apps = "git_deploy\nNot-An-App\n../etc"
		with self.assertRaises(frappe.ValidationError) as raised:
			settings.save()
		self.assertIn("Not-An-App, ../etc", str(raised.exception))
