from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

from app.core.db import db
from app.docsgen.summary_service import summary_service
from app.embeddings.bge_m3_service import bge_m3_service
from app.indexing.faiss_service import faiss_service
from app.indexing.stack_detection_service import stack_detection_service
from app.ingestion.repository_service import RepositoryService
from app.parsing.chunking_service import ChunkingService
from app.parsing.tree_sitter_service import TreeSitterService

logger = logging.getLogger(__name__)


class IndexingService:
    def __init__(self) -> None:
        self.repo_service = RepositoryService()
        self.tree_service = TreeSitterService()
        self.chunk_service = ChunkingService()

    def index_project(self, project_id: int) -> dict:
        project = db.get_project(project_id)
        if not project:
            raise ValueError("project not found")

        db.update_project(project_id, status="indexing")
        db.clear_project_ingestion(project_id)
        faiss_service.delete(project_id)

        files = self.repo_service.scan_files(project_id)
        detection = stack_detection_service.detect(files)
        db.update_project(
            project_id,
            detected_primary_language=detection["detected_primary_language"],
            detected_framework=detection["detected_framework"],
            detected_architecture=detection["detected_architecture"],
            detection_confidence=detection["detection_confidence"],
            detected_stack_details=detection["detected_stack_details"],
        )

        all_chunk_ids: list[int] = []
        all_chunk_texts: list[str] = []
        symbol_count = 0

        for f in files:
            path = Path(f["abs_path"])
            rel_path = f["path"]
            language = f["language"]

            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                symbols = self.tree_service.parse_symbols(rel_path, language, text)
                symbol_count += len(symbols)
                parse_status = "parsed"
                parse_error = None
            except Exception as exc:
                text = path.read_text(encoding="utf-8", errors="ignore")
                symbols = []
                parse_status = "failed"
                parse_error = str(exc)

            file_id = db.upsert_source_file(
                project_id=project_id,
                path=rel_path,
                language=language,
                size_bytes=f["size_bytes"],
                parse_status=parse_status,
                parse_error=parse_error,
            )

            chunks = self.chunk_service.chunk_file(
                file_path=rel_path,
                language=language,
                text=text,
                symbols=symbols,
            )

            for chunk in chunks:
                chunk_payload = {
                    **chunk,
                    "project_id": project_id,
                    "file_id": file_id,
                }
                chunk_id = db.insert_chunk(chunk_payload)
                all_chunk_ids.append(chunk_id)
                all_chunk_texts.append(chunk["content"])

        if all_chunk_texts:
            embeddings = bge_m3_service.embed_documents(all_chunk_texts)
            vectors = embeddings.detach().cpu().numpy().astype(np.float32)
            faiss_service.save(project_id=project_id, vectors=vectors, chunk_ids=all_chunk_ids)
            for vector_id, chunk_id in enumerate(all_chunk_ids):
                db.update_chunk_vector_id(chunk_id=chunk_id, vector_id=vector_id)

        db.update_project_totals(project_id)
        db.update_project(project_id, status="indexed")
        refreshed = db.get_project(project_id)

        summary_service.generate_summaries(
            project_id=project_id,
            project=refreshed,
            files=files,
            symbol_count=symbol_count,
            sample_chunks=all_chunk_texts,
        )

        return {
            "project_id": project_id,
            "status": refreshed["status"],
            "files_indexed": refreshed["total_files"],
            "chunks_indexed": refreshed["total_chunks"],
            "symbols_extracted": symbol_count,
        }


indexing_service = IndexingService()
