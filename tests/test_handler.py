"""Tests for PipelineHandler."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from worker_pipeline import DataRequirements, PipelineHandler, ProcessingResult


class SimpleHandler(PipelineHandler[str]):
    """Simple handler for testing."""

    def __init__(self, data_store: dict[int, dict[str, Any]] | None = None):
        self.data_store = data_store or {}
        self.saved_items: dict[int, str] = {}

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> dict[str, Any] | None:
        return self.data_store.get(item_id)

    def process(self, data: dict[str, Any]) -> ProcessingResult[str]:
        # Simple processing: uppercase the "value" field
        if "value" not in data:
            return ProcessingResult.fail("Missing 'value' field")
        return ProcessingResult.ok(data["value"].upper())

    def save(self, item_id: Any, result: ProcessingResult[str]) -> bool:
        if result.data:
            self.saved_items[item_id] = result.data
            return True
        return False


class CustomRequirementsHandler(SimpleHandler):
    """Handler with custom requirements."""

    def get_data_requirements(self) -> DataRequirements:
        return DataRequirements(
            required_fields=["value"],
            custom={"include_metadata": True},
        )


class FailingFetchHandler(PipelineHandler[str]):
    """Handler that fails during fetch."""

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> Any:
        raise ConnectionError("Database unavailable")

    def process(self, data: Any) -> ProcessingResult[str]:
        return ProcessingResult.ok("processed")

    def save(self, item_id: Any, result: ProcessingResult[str]) -> bool:
        return True


class FailingProcessHandler(PipelineHandler[str]):
    """Handler that fails during process."""

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> dict[str, Any]:
        return {"id": item_id}

    def process(self, data: dict[str, Any]) -> ProcessingResult[str]:
        raise ValueError("Processing error")

    def save(self, item_id: Any, result: ProcessingResult[str]) -> bool:
        return True


class FailingSaveHandler(PipelineHandler[str]):
    """Handler that fails during save."""

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> dict[str, Any]:
        return {"id": item_id}

    def process(self, data: dict[str, Any]) -> ProcessingResult[str]:
        return ProcessingResult.ok("processed")

    def save(self, item_id: Any, result: ProcessingResult[str]) -> bool:
        raise IOError("Disk full")


class TestPipelineHandler:
    """Tests for PipelineHandler base class."""

    def test_successful_execution(self) -> None:
        """Test successful end-to-end execution."""
        data_store = {1: {"value": "hello"}}
        handler = SimpleHandler(data_store)

        result = handler.execute(1)

        assert result["status"] == "success"
        assert result["item_id"] == 1
        assert handler.saved_items[1] == "HELLO"

    def test_item_not_found(self) -> None:
        """Test execution when item doesn't exist."""
        handler = SimpleHandler({})

        result = handler.execute(999)

        assert result["status"] == "error"
        assert result["item_id"] == 999
        assert "not found" in result["error"].lower()

    def test_processing_failure(self) -> None:
        """Test execution when processing fails."""
        data_store = {1: {"wrong_field": "value"}}  # Missing "value" field
        handler = SimpleHandler(data_store)

        result = handler.execute(1)

        assert result["status"] == "error"
        assert "Missing 'value' field" in result["error"]

    def test_save_returns_false(self) -> None:
        """Test execution when save returns False."""
        data_store = {1: {"value": "test"}}
        handler = SimpleHandler(data_store)

        # Make process return result with no data
        handler.process = lambda data: ProcessingResult(success=True, data=None)  # type: ignore

        result = handler.execute(1)

        assert result["status"] == "error"
        assert "save" in result["error"].lower()

    def test_fetch_exception_handled(self) -> None:
        """Test that fetch exceptions are handled gracefully."""
        handler = FailingFetchHandler()

        result = handler.execute(1)

        assert result["status"] == "error"
        assert "Database unavailable" in result["error"]

    def test_process_exception_handled(self) -> None:
        """Test that process exceptions are handled gracefully."""
        handler = FailingProcessHandler()

        result = handler.execute(1)

        assert result["status"] == "error"
        assert "Processing error" in result["error"]

    def test_save_exception_handled(self) -> None:
        """Test that save exceptions are handled gracefully."""
        handler = FailingSaveHandler()

        result = handler.execute(1)

        assert result["status"] == "error"
        assert "Disk full" in result["error"]

    def test_custom_requirements_used(self) -> None:
        """Test that custom requirements are passed to fetch_data."""
        data_store = {1: {"value": "test"}}
        handler = CustomRequirementsHandler(data_store)

        # Spy on fetch_data to capture requirements
        original_fetch = handler.fetch_data
        captured_requirements: list[DataRequirements] = []

        def spy_fetch(item_id: Any, requirements: DataRequirements) -> Any:
            captured_requirements.append(requirements)
            return original_fetch(item_id, requirements)

        handler.fetch_data = spy_fetch  # type: ignore

        handler.execute(1)

        assert len(captured_requirements) == 1
        assert captured_requirements[0].required_fields == ["value"]
        assert captured_requirements[0].custom == {"include_metadata": True}

    def test_metadata_included_in_response(self) -> None:
        """Test that processing metadata is included in success response."""

        class MetadataHandler(SimpleHandler):
            def process(self, data: dict[str, Any]) -> ProcessingResult[str]:
                return ProcessingResult.ok(
                    "result",
                    processing_time_ms=150,
                    items_processed=5,
                )

        data_store = {1: {"value": "test"}}
        handler = MetadataHandler(data_store)

        result = handler.execute(1)

        assert result["status"] == "success"
        assert result["processing_time_ms"] == 150
        assert result["items_processed"] == 5

    def test_default_requirements_empty(self) -> None:
        """Test that default requirements are empty."""
        handler = SimpleHandler({})
        reqs = handler.get_data_requirements()

        assert reqs.required_fields == []
        assert reqs.optional_fields == []

    def test_handler_name_in_logs(self) -> None:
        """Test that handler class name appears in logs."""
        handler = SimpleHandler({1: {"value": "test"}})

        with patch("worker_pipeline.handler.logger") as mock_logger:
            handler.execute(1)

            # Check that class name was logged
            calls = str(mock_logger.info.call_args_list)
            assert "SimpleHandler" in calls


class TestCustomErrorHandling:
    """Tests for custom error handling hooks."""

    def test_on_fetch_error_custom_handling(self) -> None:
        """Test custom fetch error handling."""

        class CustomFetchErrorHandler(FailingFetchHandler):
            def on_fetch_error(self, item_id: Any, error: Exception) -> dict[str, Any]:
                return {
                    "status": "fetch_failed",
                    "item_id": item_id,
                    "error_type": type(error).__name__,
                }

        handler = CustomFetchErrorHandler()
        result = handler.execute(1)

        assert result["status"] == "fetch_failed"
        assert result["error_type"] == "ConnectionError"

    def test_on_process_error_custom_handling(self) -> None:
        """Test custom process error handling."""

        class CustomProcessErrorHandler(FailingProcessHandler):
            def on_process_error(
                self, item_id: Any, data: Any, error: Exception
            ) -> dict[str, Any]:
                return {
                    "status": "process_failed",
                    "item_id": item_id,
                    "data_received": data,
                }

        handler = CustomProcessErrorHandler()
        result = handler.execute(1)

        assert result["status"] == "process_failed"
        assert result["data_received"] == {"id": 1}

    def test_on_save_error_custom_handling(self) -> None:
        """Test custom save error handling."""

        class CustomSaveErrorHandler(FailingSaveHandler):
            def on_save_error(
                self, item_id: Any, result: ProcessingResult[str], error: Exception
            ) -> dict[str, Any]:
                return {
                    "status": "save_failed",
                    "item_id": item_id,
                    "had_data": result.data is not None,
                }

        handler = CustomSaveErrorHandler()
        result = handler.execute(1)

        assert result["status"] == "save_failed"
        assert result["had_data"] is True
