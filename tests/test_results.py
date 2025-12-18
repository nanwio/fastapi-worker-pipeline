"""Tests for ProcessingResult."""

import pytest

from worker_pipeline import ProcessingResult


class TestProcessingResult:
    """Tests for ProcessingResult class."""

    def test_ok_factory_creates_success_result(self) -> None:
        """Test that ok() creates a successful result."""
        result = ProcessingResult.ok({"key": "value"})

        assert result.success is True
        assert result.data == {"key": "value"}
        assert result.error is None
        assert result.metadata == {}

    def test_ok_factory_with_metadata(self) -> None:
        """Test that ok() includes metadata."""
        result = ProcessingResult.ok(
            "data",
            duration_ms=150,
            source="test",
        )

        assert result.success is True
        assert result.data == "data"
        assert result.metadata == {"duration_ms": 150, "source": "test"}

    def test_fail_factory_creates_error_result(self) -> None:
        """Test that fail() creates a failed result."""
        result = ProcessingResult.fail("Something went wrong")

        assert result.success is False
        assert result.data is None
        assert result.error == "Something went wrong"
        assert result.metadata == {}

    def test_fail_factory_with_metadata(self) -> None:
        """Test that fail() includes metadata."""
        result = ProcessingResult.fail(
            "Connection timeout",
            retry_count=3,
            endpoint="api.example.com",
        )

        assert result.success is False
        assert result.error == "Connection timeout"
        assert result.metadata == {"retry_count": 3, "endpoint": "api.example.com"}

    def test_bool_true_for_success(self) -> None:
        """Test that result is truthy when successful."""
        result = ProcessingResult.ok("data")

        assert bool(result) is True
        assert result  # Also test in if context

    def test_bool_false_for_failure(self) -> None:
        """Test that result is falsy when failed."""
        result = ProcessingResult.fail("error")

        assert bool(result) is False
        assert not result  # Also test in if context

    def test_direct_initialization(self) -> None:
        """Test direct initialization of ProcessingResult."""
        result = ProcessingResult(
            success=True,
            data=42,
            error=None,
            metadata={"test": True},
        )

        assert result.success is True
        assert result.data == 42
        assert result.error is None
        assert result.metadata == {"test": True}

    def test_generic_type_hint(self) -> None:
        """Test that generic type hints work correctly."""
        # This is mainly a compile-time check, but we can verify runtime behavior
        int_result: ProcessingResult[int] = ProcessingResult.ok(42)
        str_result: ProcessingResult[str] = ProcessingResult.ok("hello")

        assert int_result.data == 42
        assert str_result.data == "hello"

    def test_none_data_with_success(self) -> None:
        """Test that success can have None data (edge case)."""
        result = ProcessingResult(success=True, data=None)

        assert result.success is True
        assert result.data is None
