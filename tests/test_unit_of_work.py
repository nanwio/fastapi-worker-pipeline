"""Tests for Unit of Work patterns."""

import pytest

from worker_pipeline import BaseUnitOfWork, UnitOfWorkProtocol


class TestUnitOfWorkProtocol:
    """Tests for UnitOfWorkProtocol."""

    def test_protocol_is_runtime_checkable(self) -> None:
        """Test that protocol can be used with isinstance."""

        class ValidUoW:
            def __enter__(self) -> "ValidUoW":
                return self

            def __exit__(self, exc_type, exc_val, exc_tb) -> bool:  # type: ignore
                return False

            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                pass

        uow = ValidUoW()
        assert isinstance(uow, UnitOfWorkProtocol)

    def test_base_unit_of_work_matches_protocol(self) -> None:
        """Test that BaseUnitOfWork satisfies the protocol."""

        class ConcreteUoW(BaseUnitOfWork):
            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                pass

        uow = ConcreteUoW()
        assert isinstance(uow, UnitOfWorkProtocol)


class TestBaseUnitOfWork:
    """Tests for BaseUnitOfWork."""

    def test_context_manager_returns_self(self) -> None:
        """Test that __enter__ returns self."""

        class ConcreteUoW(BaseUnitOfWork):
            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                pass

        uow = ConcreteUoW()
        with uow as ctx:
            assert ctx is uow

    def test_rollback_on_exception(self) -> None:
        """Test that rollback is called on exception."""

        class TrackingUoW(BaseUnitOfWork):
            def __init__(self) -> None:
                self.rollback_called = False

            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                self.rollback_called = True

        uow = TrackingUoW()

        with pytest.raises(ValueError):
            with uow:
                raise ValueError("Test error")

        assert uow.rollback_called is True

    def test_no_rollback_on_success(self) -> None:
        """Test that rollback is not called on normal exit."""

        class TrackingUoW(BaseUnitOfWork):
            def __init__(self) -> None:
                self.rollback_called = False

            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                self.rollback_called = True

        uow = TrackingUoW()

        with uow:
            pass  # Normal exit

        assert uow.rollback_called is False

    def test_exception_not_suppressed(self) -> None:
        """Test that exceptions are propagated."""

        class ConcreteUoW(BaseUnitOfWork):
            def commit(self) -> None:
                pass

            def rollback(self) -> None:
                pass

        uow = ConcreteUoW()

        with pytest.raises(RuntimeError, match="Test exception"):
            with uow:
                raise RuntimeError("Test exception")

    def test_commit_not_implemented(self) -> None:
        """Test that base commit raises NotImplementedError."""
        uow = BaseUnitOfWork()

        with pytest.raises(NotImplementedError):
            uow.commit()

    def test_rollback_not_implemented(self) -> None:
        """Test that base rollback raises NotImplementedError."""
        uow = BaseUnitOfWork()

        with pytest.raises(NotImplementedError):
            uow.rollback()


class TestSQLAlchemyUnitOfWork:
    """Tests for SQLAlchemy integration (if available)."""

    @pytest.fixture
    def mock_session_factory(self) -> "MagicMock":
        """Create a mock session factory."""
        from unittest.mock import MagicMock

        session = MagicMock()
        factory = MagicMock(return_value=session)
        return factory

    def test_session_created_on_enter(self, mock_session_factory: "MagicMock") -> None:
        """Test that session is created when entering context."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with uow:
            mock_session_factory.assert_called_once()

    def test_session_accessible_inside_context(self, mock_session_factory: "MagicMock") -> None:
        """Test that session is accessible inside context."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with uow:
            session = uow.session
            assert session is mock_session_factory.return_value

    def test_session_not_accessible_outside_context(self, mock_session_factory: "MagicMock") -> None:
        """Test that session access raises error outside context."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with pytest.raises(RuntimeError, match="not initialized"):
            _ = uow.session

    def test_commit_calls_session_commit(self, mock_session_factory: "MagicMock") -> None:
        """Test that commit delegates to session."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with uow:
            uow.commit()

        mock_session_factory.return_value.commit.assert_called_once()

    def test_rollback_calls_session_rollback(self, mock_session_factory: "MagicMock") -> None:
        """Test that rollback delegates to session."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with pytest.raises(ValueError):
            with uow:
                raise ValueError("Test")

        mock_session_factory.return_value.rollback.assert_called_once()

    def test_session_closed_on_exit(self, mock_session_factory: "MagicMock") -> None:
        """Test that session is closed when exiting context."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with uow:
            pass

        mock_session_factory.return_value.close.assert_called_once()

    def test_flush_delegates_to_session(self, mock_session_factory: "MagicMock") -> None:
        """Test that flush delegates to session."""
        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)

        with uow:
            uow.flush()

        mock_session_factory.return_value.flush.assert_called_once()

    def test_refresh_delegates_to_session(self, mock_session_factory: "MagicMock") -> None:
        """Test that refresh delegates to session."""
        from unittest.mock import MagicMock

        from worker_pipeline.contrib.sqlalchemy import SQLAlchemyUnitOfWork

        uow = SQLAlchemyUnitOfWork(mock_session_factory)
        mock_instance = MagicMock()

        with uow:
            uow.refresh(mock_instance)

        mock_session_factory.return_value.refresh.assert_called_once_with(mock_instance)


# Import MagicMock at module level for type hints
try:
    from unittest.mock import MagicMock
except ImportError:
    pass
