# SPDX-License-Identifier: AGPL-3.0-or-later
import frappe
from frappe import _
from frappe.model.document import Document
from git_deploy import protocol


class GitDeploySettings(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		apps: DF.SmallText | None
		branch: DF.Data | None
		enabled: DF.Check
		webhook_secret: DF.Password | None
	# end: auto-generated types

	def validate(self) -> None:
		bad = [a for a in self.allowed_apps() if not protocol.APP_NAME.match(a)]
		if bad:
			frappe.throw(_("Not an app name: {0}").format(", ".join(bad)))

	def allowed_apps(self) -> tuple[str, ...]:
		return tuple(line.strip() for line in (self.apps or "").splitlines() if line.strip())
