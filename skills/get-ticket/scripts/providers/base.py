"""Common provider interface every ticket system adapter implements.

get-ticket, create-ticket and update-ticket all call these methods only; none of them knows
whether a ticket came from Jira, GitHub Issues or (later) ServiceNow. Adding a new system means
writing one adapter class here that implements this interface -- nothing else changes.

Every method returns the normalized ticket JSON described in references/schema.md, or raises one
of the typed errors below. Adapters never retry auth themselves and never read or write tokens;
each underlying CLI (acli, gh) owns its own signed-in session.
"""
from abc import ABC, abstractmethod


class ProviderError(Exception):
    """A ticket-system operation failed for a reason the caller should show as-is."""


class NotSignedIn(ProviderError):
    """The underlying CLI is installed but not authenticated. Caller should prompt sign-in, not retry."""


class NotFound(ProviderError):
    """No ticket matches the given reference."""


class TicketProvider(ABC):
    system = None  # "jira" | "github" | "servicenow"

    @abstractmethod
    def get(self, ticket_id: str) -> dict:
        """Fetch one ticket by its native id/key/number and return the normalized schema (schema.md)."""

    @abstractmethod
    def create(self, fields: dict) -> dict:
        """Create a ticket from normalized input fields (type, title, description, priority, labels,
        parent, acceptance_criteria) and return the normalized created ticket."""

    @abstractmethod
    def update(self, ticket_id: str, changes: dict) -> dict:
        """Apply field changes (same keys as create's `fields`) and return the normalized updated ticket."""

    @abstractmethod
    def add_comment(self, ticket_id: str, body: str) -> dict:
        """Post a comment; return {"author", "timestamp", "body"}."""

    @abstractmethod
    def list_transitions(self, ticket_id: str) -> list:
        """Return the statuses this ticket can currently move to."""

    @abstractmethod
    def set_status(self, ticket_id: str, status: str) -> dict:
        """Move the ticket to `status` (must be one of list_transitions's results) and return the
        normalized updated ticket."""

    @abstractmethod
    def link_pr(self, ticket_id: str, pr_url: str) -> dict:
        """Attach a pull-request URL to the ticket (a remote/web link where the system supports one,
        otherwise the closest substitute) and return the normalized updated ticket."""
