from fastapi import APIRouter, HTTPException

from app.core.db import db
from app.core.models import DocsResponse
from app.docsgen.summary_service import summary_service

router = APIRouter(prefix="/projects", tags=["docs"])


@router.get("/{project_id}/docs", response_model=DocsResponse)
def get_docs(project_id: int):
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    summaries = summary_service.list_summaries(project_id)
    return {"project_id": project_id, "summaries": summaries}
