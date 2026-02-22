"""Task status endpoint."""

from fastapi import APIRouter, HTTPException

from app.celery_app import celery_app

router = APIRouter()


@router.get("/{task_id}")
async def get_task_status(task_id: str):
    """Return Celery task status and result or error."""
    result = celery_app.AsyncResult(task_id)
    status = result.status
    out = {"task_id": task_id, "status": status}
    if status == "SUCCESS":
        out["result"] = result.result
    elif status == "FAILURE":
        out["error"] = str(result.result) if result.result else "Task failed"
    return out
