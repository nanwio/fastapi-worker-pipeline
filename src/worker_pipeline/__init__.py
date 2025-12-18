"""
FastAPI Worker Pipeline

Template Method pattern for building data processing pipelines.
Implements the Get-Process-Save pattern for clean, testable workers.

Example:
    from worker_pipeline import PipelineHandler, ProcessingResult, DataRequirements

    class MyHandler(PipelineHandler[dict]):
        def fetch_data(self, item_id, requirements):
            return {"id": item_id, "data": "..."}

        def process(self, data):
            return ProcessingResult.ok({"processed": data})

        def save(self, item_id, result):
            return True

    handler = MyHandler()
    result = handler.execute(item_id=123)
"""

from .handler import AsyncPipelineHandler, PipelineHandler
from .requirements import DataRequirements
from .results import ProcessingResult
from .unit_of_work import BaseUnitOfWork, UnitOfWorkProtocol

__version__ = "0.1.0"

__all__ = [
    # Core handler
    "PipelineHandler",
    "AsyncPipelineHandler",
    # Result container
    "ProcessingResult",
    # Requirements
    "DataRequirements",
    # Unit of Work
    "UnitOfWorkProtocol",
    "BaseUnitOfWork",
]
