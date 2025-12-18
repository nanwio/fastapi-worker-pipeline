"""
Example: Full FastAPI Integration with worker-pipeline

This example demonstrates how to integrate PipelineHandler with FastAPI,
including:
- Sync and async endpoint patterns
- Background task processing
- Dependency injection
- SQLAlchemy integration (optional)

To run this example:
    pip install fastapi uvicorn
    uvicorn examples.fastapi_integration:app --reload

Then visit:
    http://localhost:8000/docs - Interactive API docs
"""

from dataclasses import dataclass
from typing import Any

from worker_pipeline import DataRequirements, PipelineHandler, ProcessingResult

# Simulated data store (replace with real database in production)
_documents: dict[int, dict[str, Any]] = {
    1: {"id": 1, "title": "Introduction", "content": "This is the intro...", "status": "pending"},
    2: {"id": 2, "title": "Chapter 1", "content": "Once upon a time...", "status": "pending"},
    3: {"id": 3, "title": "Conclusion", "content": "In summary...", "status": "pending"},
}


@dataclass
class ProcessedDocument:
    """Result of document processing."""

    word_count: int
    char_count: int
    summary: str


class DocumentProcessor(PipelineHandler[ProcessedDocument]):
    """
    Document processing handler for FastAPI.

    Demonstrates integration with web framework:
    - Stateless handler (can be instantiated per request)
    - Clear separation of phases
    - Error handling that returns HTTP-friendly responses
    """

    def get_data_requirements(self) -> DataRequirements:
        """Require title and content for processing."""
        return DataRequirements(
            required_fields=["id", "title", "content"],
            optional_fields=["status"],
        )

    def fetch_data(self, item_id: Any, requirements: DataRequirements) -> dict[str, Any] | None:
        """
        GET phase: Fetch document from data store.

        In production, this would query a database.
        """
        return _documents.get(item_id)

    def process(self, data: dict[str, Any]) -> ProcessingResult[ProcessedDocument]:
        """
        PROCESS phase: Analyze document.

        Heavy processing - no I/O here.
        """
        try:
            content = data["content"]
            title = data["title"]

            # Compute metrics
            words = content.split()
            word_count = len(words)
            char_count = len(content)

            # Generate summary (first 50 chars + ellipsis)
            summary = content[:50] + "..." if len(content) > 50 else content

            result = ProcessedDocument(
                word_count=word_count,
                char_count=char_count,
                summary=summary,
            )

            return ProcessingResult.ok(
                result,
                document_title=title,
                processing_version="1.0",
            )

        except Exception as e:
            return ProcessingResult.fail(f"Processing failed: {e}")

    def save(self, item_id: Any, result: ProcessingResult[ProcessedDocument]) -> bool:
        """
        SAVE phase: Update document status.

        In production, this would update the database.
        """
        if item_id in _documents and result.data:
            _documents[item_id]["status"] = "processed"
            _documents[item_id]["word_count"] = result.data.word_count
            _documents[item_id]["char_count"] = result.data.char_count
            return True
        return False


# ============================================================
# FastAPI Application
# ============================================================

# Only import FastAPI if available (for running as standalone)
try:
    from fastapi import BackgroundTasks, FastAPI, HTTPException

    app = FastAPI(
        title="Worker Pipeline Example",
        description="Demonstrates PipelineHandler integration with FastAPI",
        version="1.0.0",
    )

    @app.get("/")
    async def root() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "healthy", "message": "Worker Pipeline API"}

    @app.get("/documents")
    async def list_documents() -> list[dict[str, Any]]:
        """List all documents."""
        return list(_documents.values())

    @app.get("/documents/{doc_id}")
    async def get_document(doc_id: int) -> dict[str, Any]:
        """Get a specific document."""
        if doc_id not in _documents:
            raise HTTPException(status_code=404, detail="Document not found")
        return _documents[doc_id]

    @app.post("/documents/{doc_id}/process")
    async def process_document_sync(doc_id: int) -> dict[str, Any]:
        """
        Process a document synchronously.

        The request will wait until processing completes.
        Use this for quick operations.
        """
        handler = DocumentProcessor()
        result = handler.execute(doc_id)

        if result["status"] == "error":
            raise HTTPException(status_code=400, detail=result.get("error"))

        return result

    @app.post("/documents/{doc_id}/process-async")
    async def process_document_async(
        doc_id: int,
        background_tasks: BackgroundTasks,
    ) -> dict[str, Any]:
        """
        Process a document asynchronously.

        Returns immediately with queued status.
        Use this for long-running operations.
        """
        # Verify document exists first
        if doc_id not in _documents:
            raise HTTPException(status_code=404, detail="Document not found")

        # Queue for background processing
        handler = DocumentProcessor()
        background_tasks.add_task(handler.execute, doc_id)

        return {
            "status": "queued",
            "document_id": doc_id,
            "message": "Document queued for processing",
        }

    @app.post("/documents/process-batch")
    async def process_documents_batch(
        doc_ids: list[int],
        background_tasks: BackgroundTasks,
    ) -> dict[str, Any]:
        """
        Process multiple documents in background.

        Useful for bulk operations.
        """
        handler = DocumentProcessor()

        # Validate all documents exist
        missing = [doc_id for doc_id in doc_ids if doc_id not in _documents]
        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Documents not found: {missing}",
            )

        # Queue all for processing
        for doc_id in doc_ids:
            background_tasks.add_task(handler.execute, doc_id)

        return {
            "status": "queued",
            "document_ids": doc_ids,
            "count": len(doc_ids),
            "message": f"Queued {len(doc_ids)} documents for processing",
        }

except ImportError:
    # FastAPI not installed - provide CLI fallback
    app = None


def main() -> None:
    """Run as standalone script (without FastAPI)."""
    print("=" * 60)
    print("FastAPI Integration Example (CLI Mode)")
    print("=" * 60)
    print("\nNote: Install FastAPI to run the web server:")
    print("  pip install fastapi uvicorn")
    print("  uvicorn examples.fastapi_integration:app --reload")
    print("\n" + "-" * 60)
    print("Running pipeline directly...\n")

    handler = DocumentProcessor()

    for doc_id in [1, 2, 3, 999]:
        print(f"Processing document {doc_id}...")
        result = handler.execute(doc_id)
        print(f"  Result: {result}")
        print()

    print("=" * 60)
    print("Done!")


if __name__ == "__main__":
    main()
