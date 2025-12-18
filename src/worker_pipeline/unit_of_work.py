"""
Unit of Work pattern for transaction management.

Provides a protocol and base implementation for managing
transactional boundaries in data operations.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class UnitOfWorkProtocol(Protocol):
    """
    Protocol for Unit of Work implementations.

    Defines the contract that any Unit of Work must follow,
    enabling dependency injection and testing.

    Example implementation:
        class MyUnitOfWork:
            def __enter__(self):
                self.connection = get_connection()
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                if exc_type:
                    self.rollback()
                self.connection.close()
                return False

            def commit(self):
                self.connection.commit()

            def rollback(self):
                self.connection.rollback()
    """

    def __enter__(self) -> UnitOfWorkProtocol:
        """Enter the context manager."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> bool:
        """Exit the context manager, handling any exceptions."""
        ...

    def commit(self) -> None:
        """Commit the current transaction."""
        ...

    def rollback(self) -> None:
        """Rollback the current transaction."""
        ...


class BaseUnitOfWork:
    """
    Base implementation with context manager support.

    Subclass and add your repositories as properties.
    Override commit() and rollback() with your persistence logic.

    Example:
        class MyUnitOfWork(BaseUnitOfWork):
            def __init__(self, session_factory):
                self._session_factory = session_factory
                self._session = None

            def __enter__(self):
                self._session = self._session_factory()
                return self

            @property
            def users(self):
                return UserRepository(self._session)

            def commit(self):
                self._session.commit()

            def rollback(self):
                self._session.rollback()
    """

    def __enter__(self) -> BaseUnitOfWork:
        """Enter the context manager."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> bool:
        """
        Exit the context manager.

        Automatically rolls back on exception.
        Does not suppress exceptions.
        """
        if exc_type is not None:
            self.rollback()
        return False

    def commit(self) -> None:
        """
        Commit the current transaction.

        Override this method in subclasses to implement
        actual commit logic.
        """
        raise NotImplementedError("Implement commit() in subclass")

    def rollback(self) -> None:
        """
        Rollback the current transaction.

        Override this method in subclasses to implement
        actual rollback logic.
        """
        raise NotImplementedError("Implement rollback() in subclass")
