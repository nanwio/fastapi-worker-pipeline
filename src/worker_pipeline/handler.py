"""
Pipeline handler implementing Get-Process-Save pattern with Template Method.

Provides a reusable abstraction for workers that follow the three-phase
processing pattern:
1. GET: Retrieve data (with customizable requirements)
2. PROCESS: Heavy computation without I/O
3. SAVE: Persist results

Uses Template Method pattern with Hook Methods for customization.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from .requirements import DataRequirements
from .results import ProcessingResult

T = TypeVar("T")  # Processing result type

logger = logging.getLogger(__name__)


class PipelineHandler(ABC, Generic[T]):
    """
    Abstract base class implementing Get-Process-Save with Template Method.

    TEMPLATE METHOD PATTERN:
    - execute() is the template method (DO NOT OVERRIDE in subclasses)
    - Subclasses customize behavior via hook/abstract methods

    HOOK METHODS (optional override):
    - get_data_requirements(): Customize data fetching requirements

    ABSTRACT METHODS (must override):
    - fetch_data(): Retrieve data for processing
    - process(): Core processing logic (no I/O)
    - save(): Persist results

    Example:
        class MyHandler(PipelineHandler[ProcessedData]):
            def get_data_requirements(self):
                return DataRequirements(required_fields=["email"])

            def fetch_data(self, item_id, requirements):
                return self.db.get_user(item_id)

            def process(self, data):
                normalized = data["email"].lower()
                return ProcessingResult.ok(ProcessedData(email=normalized))

            def save(self, item_id, result):
                self.db.update_user(item_id, result.data)
                return True

        handler = MyHandler()
        result = handler.execute(item_id=123)
    """

    # ===== HOOK METHODS (Override for customization) =====

    def get_data_requirements(self) -> DataRequirements:
        """
        Hook method: Define data retrieval requirements.

        Override this method to customize what data is required
        for processing. Default returns empty requirements.

        Returns:
            DataRequirements with validation rules
        """
        return DataRequirements()

    def on_fetch_error(self, item_id: Any, error: Exception) -> dict[str, Any]:
        """
        Hook method: Handle fetch errors.

        Override to customize error handling during fetch phase.
        Default logs the error and returns an error dict.

        Args:
            item_id: The item being processed
            error: The exception that occurred

        Returns:
            Dict with error status
        """
        logger.error(f"Fetch error for {item_id}: {error}")
        return {"status": "error", "item_id": item_id, "error": str(error)}

    def on_process_error(
        self, item_id: Any, data: Any, error: Exception
    ) -> dict[str, Any]:
        """
        Hook method: Handle processing errors.

        Override to customize error handling during process phase.
        Default logs the error and returns an error dict.

        Args:
            item_id: The item being processed
            data: The data that was being processed
            error: The exception that occurred

        Returns:
            Dict with error status
        """
        logger.error(f"Process error for {item_id}: {error}")
        return {"status": "error", "item_id": item_id, "error": str(error)}

    def on_save_error(
        self, item_id: Any, result: ProcessingResult[T], error: Exception
    ) -> dict[str, Any]:
        """
        Hook method: Handle save errors.

        Override to customize error handling during save phase.
        Default logs the error and returns an error dict.

        Args:
            item_id: The item being processed
            result: The processing result that failed to save
            error: The exception that occurred

        Returns:
            Dict with error status
        """
        logger.error(f"Save error for {item_id}: {error}")
        return {"status": "error", "item_id": item_id, "error": str(error)}

    # ===== ABSTRACT METHODS (Must override) =====

    @abstractmethod
    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> Any:
        """
        GET phase: Fetch data for processing.

        This method should retrieve all data needed for processing.
        Use the requirements parameter to know what fields are needed.

        Args:
            item_id: Identifier for the item to fetch
            requirements: Data requirements from get_data_requirements()

        Returns:
            The fetched data (type depends on your domain)

        Raises:
            Exception: If data cannot be fetched
        """
        pass

    @abstractmethod
    def process(self, data: Any) -> ProcessingResult[T]:
        """
        PROCESS phase: Heavy computation without I/O.

        This method should contain your core processing logic.
        IMPORTANT: Do NOT perform any I/O operations here
        (no database calls, no file operations, no network requests).

        Args:
            data: Data returned from fetch_data()

        Returns:
            ProcessingResult with success/error state and data
        """
        pass

    @abstractmethod
    def save(self, item_id: Any, result: ProcessingResult[T]) -> bool:
        """
        SAVE phase: Persist results.

        This method should save the processing results.
        Use Unit of Work pattern for transactional safety.

        Args:
            item_id: Identifier for the item
            result: Processing result to save

        Returns:
            True if save successful, False otherwise
        """
        pass

    # ===== TEMPLATE METHOD (DO NOT OVERRIDE) =====

    def execute(self, item_id: Any) -> dict[str, Any]:
        """
        TEMPLATE METHOD: Execute the Get-Process-Save pipeline.

        DO NOT OVERRIDE THIS METHOD. Use hook methods instead:
        - Override get_data_requirements() to customize fetching
        - Override fetch_data() for data retrieval
        - Override process() for core logic
        - Override save() for persistence
        - Override on_*_error() for error handling

        Args:
            item_id: Identifier for the item to process

        Returns:
            Dict with execution status and results
        """
        handler_name = self.__class__.__name__
        logger.info(f"Starting {handler_name} for item {item_id}")

        # ===== PHASE 1: GET =====
        try:
            requirements = self.get_data_requirements()
            data = self.fetch_data(item_id, requirements)

            if data is None:
                logger.warning(f"No data found for item {item_id}")
                return {
                    "status": "error",
                    "item_id": item_id,
                    "error": "Item not found or missing required data",
                }

        except Exception as e:
            return self.on_fetch_error(item_id, e)

        # ===== PHASE 2: PROCESS =====
        try:
            result = self.process(data)

            if not result.success:
                logger.warning(f"Processing failed for {item_id}: {result.error}")
                return {
                    "status": "error",
                    "item_id": item_id,
                    "error": result.error,
                    **result.metadata,
                }

        except Exception as e:
            return self.on_process_error(item_id, data, e)

        # ===== PHASE 3: SAVE =====
        try:
            save_success = self.save(item_id, result)

            if not save_success:
                logger.warning(f"Failed to save results for {item_id}")
                return {
                    "status": "error",
                    "item_id": item_id,
                    "error": "Failed to save results",
                }

        except Exception as e:
            return self.on_save_error(item_id, result, e)

        # ===== SUCCESS =====
        logger.info(f"Successfully completed {handler_name} for item {item_id}")

        response: dict[str, Any] = {
            "status": "success",
            "item_id": item_id,
        }
        response.update(result.metadata)

        return response


class AsyncPipelineHandler(PipelineHandler[T]):
    """
    Specialized handler for async processing scenarios.

    Provides additional response handling for cases where
    processing may be delegated to background tasks.
    """

    def execute(self, item_id: Any) -> dict[str, Any]:
        """Execute with async-specific response handling."""
        result = super().execute(item_id)

        # Allow subclasses to indicate async processing
        if result.get("status") == "success" and result.get("async_pending"):
            result["status"] = "accepted"
            result["message"] = "Processing queued"

        return result
