"""
Data requirements configuration for pipeline handlers.

Defines what data is needed before processing can begin,
enabling validation and selective data fetching.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DataRequirements:
    """
    Configures what data is required for processing.

    Use this to specify which fields must be present before
    processing begins. Extend this class to add domain-specific
    requirements.

    Attributes:
        required_fields: Fields that must be present (fail if missing)
        optional_fields: Fields to fetch if available (don't fail if missing)
        custom: Additional custom requirements as key-value pairs

    Example:
        >>> reqs = DataRequirements(
        ...     required_fields=["email", "name"],
        ...     optional_fields=["phone"],
        ...     custom={"include_history": True}
        ... )
        >>> reqs.to_dict()
        {'required_fields': ['email', 'name'], 'optional_fields': ['phone'], 'include_history': True}
    """

    required_fields: list[str] = field(default_factory=list)
    optional_fields: list[str] = field(default_factory=list)
    custom: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """
        Convert to kwargs for fetch operations.

        Returns:
            Dictionary suitable for passing as **kwargs
        """
        return {
            "required_fields": self.required_fields,
            "optional_fields": self.optional_fields,
            **self.custom,
        }

    def validate(self, data: dict[str, Any]) -> list[str]:
        """
        Validate that data contains all required fields.

        Args:
            data: Dictionary to validate

        Returns:
            List of missing required field names (empty if all present)
        """
        missing = []
        for field_name in self.required_fields:
            if field_name not in data or data[field_name] is None:
                missing.append(field_name)
        return missing
