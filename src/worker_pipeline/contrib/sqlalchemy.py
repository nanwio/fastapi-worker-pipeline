"""
SQLAlchemy integration for worker-pipeline.

Install with: pip install fastapi-worker-pipeline[sqlalchemy]

Provides a ready-to-use Unit of Work implementation for SQLAlchemy,
with automatic session management and transaction handling.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Callable

from ..unit_of_work import BaseUnitOfWork

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class SQLAlchemyUnitOfWork(BaseUnitOfWork):
    """
    SQLAlchemy-based Unit of Work implementation.

    Manages SQLAlchemy session lifecycle with automatic cleanup
    and rollback on exceptions.

    Example:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        engine = create_engine("sqlite:///app.db")
        SessionLocal = sessionmaker(bind=engine)

        def get_session():
            return SessionLocal()

        # Use in your handler
        class MyHandler(PipelineHandler[dict]):
            def __init__(self):
                self.uow_factory = lambda: SQLAlchemyUnitOfWork(get_session)

            def save(self, item_id, result):
                with self.uow_factory() as uow:
                    uow.session.add(MyModel(**result.data))
                    uow.commit()
                return True

    Note:
        For FastAPI with dependency injection, you can also inject
        the session factory:

            def get_uow():
                return SQLAlchemyUnitOfWork(SessionLocal)

            @app.post("/process/{item_id}")
            def process(item_id: int, uow: SQLAlchemyUnitOfWork = Depends(get_uow)):
                with uow:
                    # ... use uow.session
                    uow.commit()
    """

    def __init__(self, session_factory: Callable[[], Session]):
        """
        Initialize the Unit of Work.

        Args:
            session_factory: Callable that returns a new SQLAlchemy Session.
                            Typically a sessionmaker instance or a function
                            that calls SessionLocal().
        """
        self._session_factory = session_factory
        self._session: Session | None = None

    @property
    def session(self) -> Session:
        """
        Access the underlying SQLAlchemy session.

        Returns:
            The active Session

        Raises:
            RuntimeError: If accessed outside of context manager
        """
        if self._session is None:
            raise RuntimeError(
                "UnitOfWork not initialized. Use within 'with' statement."
            )
        return self._session

    def __enter__(self) -> SQLAlchemyUnitOfWork:
        """
        Enter the context manager, creating a new session.

        Returns:
            Self with active session
        """
        self._session = self._session_factory()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> bool:
        """
        Exit the context manager.

        Rolls back on exception, always closes session.

        Args:
            exc_type: Exception type if an exception occurred
            exc_val: Exception value if an exception occurred
            exc_tb: Traceback if an exception occurred

        Returns:
            False (does not suppress exceptions)
        """
        if exc_type is not None:
            logger.warning(f"Exception in UnitOfWork, rolling back: {exc_val}")
            self.rollback()

        if self._session:
            self._session.close()
            self._session = None

        return False

    def commit(self) -> None:
        """
        Commit the current transaction.

        Raises:
            RuntimeError: If no active session
        """
        if self._session:
            self._session.commit()
            logger.debug("UnitOfWork committed successfully")
        else:
            raise RuntimeError("No active session to commit")

    def rollback(self) -> None:
        """
        Rollback the current transaction.

        Safe to call even if no active session.
        """
        if self._session:
            self._session.rollback()
            logger.debug("UnitOfWork rolled back")

    def flush(self) -> None:
        """
        Flush pending changes to the database without committing.

        Useful for getting generated IDs before commit.

        Raises:
            RuntimeError: If no active session
        """
        if self._session:
            self._session.flush()
        else:
            raise RuntimeError("No active session to flush")

    def refresh(self, instance: object) -> None:
        """
        Refresh an instance from the database.

        Args:
            instance: SQLAlchemy model instance to refresh

        Raises:
            RuntimeError: If no active session
        """
        if self._session:
            self._session.refresh(instance)
        else:
            raise RuntimeError("No active session for refresh")
