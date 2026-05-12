from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectCreateRequest(BaseModel):
    name: str
    description: str = ""
    repo_path: str | None = None
    user_selected_language: str | None = None
    user_selected_framework: str | None = None
    user_selected_architecture: str | None = None


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str
    repo_path: str
    status: str
    total_files: int
    total_chunks: int
    user_selected_language: str | None = None
    user_selected_framework: str | None = None
    user_selected_architecture: str | None = None
    detected_primary_language: str | None = None
    detected_framework: str | None = None
    detected_architecture: str | None = None
    detection_confidence: float | None = None
    detected_stack_details: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class ProjectListResponse(BaseModel):
    projects: list[ProjectResponse]


class IndexResponse(BaseModel):
    project_id: int
    status: str
    files_indexed: int
    chunks_indexed: int
    symbols_extracted: int


class SourceFileRecord(BaseModel):
    id: int
    project_id: int
    path: str
    language: str
    size_bytes: int
    parse_status: str
    parse_error: str | None = None


class ProjectFilesResponse(BaseModel):
    project_id: int
    files: list[SourceFileRecord]


class FileExplanationResponse(BaseModel):
    project_id: int
    file_id: int
    path: str
    language: str
    title: str
    explanation: str
    available: bool = True
    cached: bool = False


class ChatRequest(BaseModel):
    question: str
    language: str | None = None
    file_path: str | None = None
    symbol_name: str | None = None
    top_k: int | None = Field(default=None, ge=1, le=50)


class Citation(BaseModel):
    chunk_id: int
    file_path: str
    start_line: int
    end_line: int
    symbol_name: str | None = None
    score: float


class ChatResponse(BaseModel):
    project_id: int
    answer: str
    citations: list[Citation]


class SummaryRecord(BaseModel):
    id: int
    project_id: int
    file_id: int | None
    chunk_id: int | None
    type: str
    title: str
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocsResponse(BaseModel):
    project_id: int
    summaries: list[SummaryRecord]


class SymbolRecord(BaseModel):
    symbol_name: str | None
    symbol_type: str
    start_line: int
    end_line: int
    code: str
    parent_symbol: str | None = None


class ChunkRecord(BaseModel):
    project_id: int
    file_id: int
    language: str
    symbol_name: str | None
    symbol_type: str
    chunk_type: str
    start_line: int
    end_line: int
    token_count: int
    content: str
    content_hash: str
    vector_id: int | None = None


class ServiceResult(BaseModel):
    ok: bool
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    ts: datetime = Field(default_factory=datetime.utcnow)
