"""
Processing result container with success/error state.

Provides a type-safe wrapper for pipeline processing results,
supporting both successful outcomes and error handling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

T = TypeVar("T")


@dataclass
class ProcessingResult(Generic[T]):
    """
    Container for processing results with success/error state.

    Attributes:
        success: Whether processing succeeded
        data: The result data (only set on success)
        error: Error message (only set on failure)
        metadata: Additional metadata about the processing

    Example:
        >>> result = ProcessingResult.ok({"processed": True}, duration_ms=150)
        >>> result.success
        True
        >>> result.metadata
        {'duration_ms': 150}

        >>> error = ProcessingResult.fail("Connection timeout")
        >>> error.success
        False
        >>> error.error
        'Connection timeout'
    """

    success: bool
    data: T | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def ok(cls, data: T, **metadata: Any) -> ProcessingResult[T]:
        """
        Factory for successful result.

        Args:
            data: The result data
            **metadata: Additional metadata to include

        Returns:
            ProcessingResult with success=True and the provided data
        """
        return cls(success=True, data=data, metadata=metadata)

    @classmethod
    def fail(cls, error: str, **metadata: Any) -> ProcessingResult[T]:
        """
        Factory for failed result.

        Args:
            error: Error message describing what went wrong
            **metadata: Additional metadata to include

        Returns:
            ProcessingResult with success=False and the error message
        """
        return cls(success=False, error=error, metadata=metadata)

    def __bool__(self) -> bool:
        """Allow using result in boolean context."""
        return self.success
