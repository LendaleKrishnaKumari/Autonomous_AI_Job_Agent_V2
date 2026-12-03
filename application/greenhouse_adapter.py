"""Greenhouse application form inspection and preparation."""

from application.base_adapter import BaseApplicationAdapter
from application.form_field_mapper import map_form_fields


class GreenhouseAdapter(BaseApplicationAdapter):
    portal_name = "greenhouse"

    def inspect(self, page, job):
        """Inspect visible application fields without submitting."""
        job_url = job.get("job_url") or job.get("url")

        if not job_url:
            raise ValueError("Job URL is missing.")

        page.goto(job_url, wait_until="domcontentloaded")

        fields = page.locator(
            "form input, form textarea, form select"
        )

        discovered_fields = []

        for index in range(fields.count()):
            element = fields.nth(index)

            if not element.is_visible():
                continue

            discovered_fields.append({
                "name": element.get_attribute("name"),
                "id": element.get_attribute("id"),
                "label": self._get_label(element),
                "type": element.get_attribute("type"),
            })

        return {
            "portal": self.portal_name,
            "fields": discovered_fields,
            "submission_performed": False,
        }

    def prepare(self, page, candidate_profile, job):
        """Map inspected fields to available candidate data."""
        inspection = self.inspect(page, job)

        mapping = map_form_fields(
            inspection["fields"],
            candidate_profile,
        )

        return {
            "portal": self.portal_name,
            "inspection": inspection,
            "field_mapping": mapping,
            "ready_for_review": mapping["ready_for_review"],
            "submission_performed": False,
        }

        return {
            "portal": self.portal_name,
            "field_mapping": mapping,
            "ready_for_review": mapping["ready_for_review"],
            "submission_performed": False,
        }

    @staticmethod
    def _get_label(element):
        """Find a field's associated label safely."""
        field_id = element.get_attribute("id")

        if field_id:
            label = element.page.locator(
                f'label[for="{field_id}"]'
            )

            if label.count():
                return label.first.inner_text().strip()

        return (
            element.get_attribute("aria-label")
            or element.get_attribute("placeholder")
            or element.get_attribute("name")
            or field_id
            or ""
        )