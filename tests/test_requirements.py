"""Tests for DataRequirements."""

import pytest

from worker_pipeline import DataRequirements


class TestDataRequirements:
    """Tests for DataRequirements class."""

    def test_default_initialization(self) -> None:
        """Test default initialization with empty fields."""
        reqs = DataRequirements()

        assert reqs.required_fields == []
        assert reqs.optional_fields == []
        assert reqs.custom == {}

    def test_initialization_with_fields(self) -> None:
        """Test initialization with specific fields."""
        reqs = DataRequirements(
            required_fields=["name", "email"],
            optional_fields=["phone"],
            custom={"include_history": True},
        )

        assert reqs.required_fields == ["name", "email"]
        assert reqs.optional_fields == ["phone"]
        assert reqs.custom == {"include_history": True}

    def test_to_dict_returns_all_fields(self) -> None:
        """Test that to_dict includes all configuration."""
        reqs = DataRequirements(
            required_fields=["id"],
            optional_fields=["metadata"],
            custom={"limit": 100, "include_deleted": False},
        )

        result = reqs.to_dict()

        assert result == {
            "required_fields": ["id"],
            "optional_fields": ["metadata"],
            "limit": 100,
            "include_deleted": False,
        }

    def test_to_dict_with_empty_requirements(self) -> None:
        """Test to_dict with empty requirements."""
        reqs = DataRequirements()

        result = reqs.to_dict()

        assert result == {
            "required_fields": [],
            "optional_fields": [],
        }

    def test_validate_passes_with_all_required(self) -> None:
        """Test validate returns empty list when all required fields present."""
        reqs = DataRequirements(required_fields=["name", "email"])

        data = {"name": "John", "email": "john@example.com", "extra": "ignored"}
        missing = reqs.validate(data)

        assert missing == []

    def test_validate_returns_missing_fields(self) -> None:
        """Test validate returns list of missing required fields."""
        reqs = DataRequirements(required_fields=["name", "email", "phone"])

        data = {"name": "John"}  # Missing email and phone
        missing = reqs.validate(data)

        assert "email" in missing
        assert "phone" in missing
        assert "name" not in missing

    def test_validate_treats_none_as_missing(self) -> None:
        """Test that None values are considered missing."""
        reqs = DataRequirements(required_fields=["name", "email"])

        data = {"name": "John", "email": None}
        missing = reqs.validate(data)

        assert missing == ["email"]

    def test_validate_with_empty_requirements(self) -> None:
        """Test validate with no required fields always passes."""
        reqs = DataRequirements()

        missing = reqs.validate({})

        assert missing == []

    def test_optional_fields_not_validated(self) -> None:
        """Test that optional fields don't affect validation."""
        reqs = DataRequirements(
            required_fields=["name"],
            optional_fields=["phone", "address"],
        )

        data = {"name": "John"}  # No optional fields
        missing = reqs.validate(data)

        assert missing == []

    def test_custom_fields_merged_in_to_dict(self) -> None:
        """Test that custom fields are spread into the dict."""
        reqs = DataRequirements(
            required_fields=["id"],
            custom={
                "sort_by": "created_at",
                "order": "desc",
            },
        )

        result = reqs.to_dict()

        assert result["sort_by"] == "created_at"
        assert result["order"] == "desc"
        assert result["required_fields"] == ["id"]
