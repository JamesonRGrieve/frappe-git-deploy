# SPDX-License-Identifier: AGPL-3.0-or-later
"""Git Deploy Settings: its schema, and the app list it allows."""

import frappe
from frappe.tests import IntegrationTestCase

from git_deploy.tests import schema

SETTINGS = "Git Deploy Settings"


class TestGitDeploySettingsSchema(schema.SchemaCase):
	DOCTYPE = SETTINGS


class TestGitDeploySettings(IntegrationTestCase):
	def test_allowed_apps_are_the_non_blank_lines_trimmed(self) -> None:
		settings = frappe.get_single(SETTINGS)
		settings.apps = " git_deploy \n\n  frappe\n"
		self.assertEqual(settings.allowed_apps(), ("git_deploy", "frappe"))

	def test_no_apps_allows_none(self) -> None:
		settings = frappe.get_single(SETTINGS)
		settings.apps = None
		self.assertEqual(settings.allowed_apps(), ())

	def test_saves_valid_app_names(self) -> None:
		settings = frappe.get_single(SETTINGS)
		settings.apps = "git_deploy\nfrappe"
		settings.save()
		self.assertEqual(frappe.get_single(SETTINGS).allowed_apps(), ("git_deploy", "frappe"))

	def test_refuses_a_name_that_is_not_an_app_name(self) -> None:
		settings = frappe.get_single(SETTINGS)
		settings.apps = "git_deploy\nNot-An-App\n../etc"
		with self.assertRaises(frappe.ValidationError) as raised:
			settings.save()
		self.assertIn("Not-An-App, ../etc", str(raised.exception))
