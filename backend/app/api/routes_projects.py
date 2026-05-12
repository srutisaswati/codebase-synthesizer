from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.db import db
from app.core.models import (
    FileExplanationResponse,
    IndexResponse,
    ProjectCreateRequest,
    ProjectFilesResponse,
    ProjectListResponse,
    ProjectResponse,
)
from app.indexing.indexing_service import indexing_service
from app.ingestion.repository_service import RepositoryService
from app.docsgen.summary_service import summary_service

router = APIRouter(prefix="/projects", tags=["projects"])
repo_service = RepositoryService()


@router.post("", response_model=ProjectResponse)
def create_project(payload: ProjectCreateRequest):
    try:
        project = repo_service.create_project(
            name=payload.name,
            description=payload.description,
            repo_path=payload.repo_path,
            user_selected_language=payload.user_selected_language,
            user_selected_framework=payload.user_selected_framework,
            user_selected_architecture=payload.user_selected_architecture,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return project


@router.post("/{project_id}/upload-zip")
async def upload_zip(project_id: int, file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip uploads are supported")
    content = await file.read()
    try:
        result = repo_service.extract_zip_to_project(project_id=project_id, zip_file_bytes=content)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"project_id": project_id, **result}


@router.post("/{project_id}/index", response_model=IndexResponse)
def index_project(project_id: int):
    try:
        result = indexing_service.index_project(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        db.update_project(project_id, status="failed")
        raise HTTPException(status_code=500, detail=f"indexing failed: {exc}") from exc
    return result


@router.get("", response_model=ProjectListResponse)
def list_projects():
    projects = db.list_projects()
    return {"projects": projects}


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: int):
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    return project


@router.get("/{project_id}/files", response_model=ProjectFilesResponse)
def list_project_files(project_id: int):
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    files = summary_service.list_files(project_id)
    return {"project_id": project_id, "files": files}


@router.get("/{project_id}/files/{file_id}/explanation", response_model=FileExplanationResponse)
def get_file_explanation(project_id: int, file_id: int):
    try:
        return summary_service.get_file_explanation(project_id, file_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
