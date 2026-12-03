
"""Base interface for supported application portal adapters."""

from abc import ABC, abstractmethod


class BaseApplicationAdapter(ABC):
    """Common interface for portal-specific application adapters."""

    portal_name = None

    @abstractmethod
    def inspect(self, page, job):
        """Inspect the application page and return available fields."""
        raise NotImplementedError

    @abstractmethod
    def prepare(self, page, candidate_profile):
        """Prepare form data without submitting the application."""
        raise NotImplementedError

    def submit(self, page):
        """Live submission is deliberately disabled in this phase."""
        return {
            "success": False,
            "status": "manual_required",
            "reason": "Live application submission is disabled.",
        }
