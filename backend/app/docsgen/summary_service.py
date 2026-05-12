from __future__ import annotations

from collections import Counter
from pathlib import Path

from app.core.db import db
from app.llm.qwen_service import qwen_service


class SummaryService:
    def _qwen_summary(self, prompt: str, fallback: str) -> str:
        try:
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are a codebase summarization assistant. "
                        "Generate concise technical summaries grounded in provided context."
                    ),
                },
                {"role": "user", "content": prompt},
            ]
            return qwen_service.generate(messages, max_new_tokens=220)
        except Exception:
            return fallback

    def generate_summaries(
        self,
        project_id: int,
        project: dict,
        files: list[dict],
        symbol_count: int,
        sample_chunks: list[str],
    ) -> None:
        lang_counter = Counter([f["language"] for f in files])
        context = "\n\n".join(sample_chunks[:6])

        project_fallback = (
            f"Project {project['name']} has {len(files)} source files indexed with "
            f"{project.get('total_chunks', 0)} chunks and {symbol_count} extracted symbols."
        )
        detected_language = project.get("detected_primary_language") or "Unknown"
        detected_framework = project.get("detected_framework") or "Unknown"
        detected_architecture = project.get("detected_architecture") or "Unknown architecture"
        architecture_fallback = (
            f"The repository appears to follow {detected_architecture}. "
            f"Detected stack: language {detected_language}, framework {detected_framework}. "
            f"Dominant indexed languages: {', '.join([f'{k}:{v}' for k, v in lang_counter.items()]) or 'none'}."
        )
        dependency_fallback = (
            "Dependency overview placeholder. Extend this by parsing lockfiles and import graphs "
            "for language-specific dependency intelligence."
        )

        project_summary = self._qwen_summary(
            prompt=(
                "Write a concise project overview based on this repository context.\n"
                f"Project name: {project['name']}\n"
                f"Files indexed: {len(files)}\n"
                f"Symbols extracted: {symbol_count}\n"
                f"Detected language: {detected_language}\n"
                f"Detected framework: {detected_framework}\n"
                f"Detected architecture: {detected_architecture}\n"
                f"Context:\n{context}"
            ),
            fallback=project_fallback,
        )
        architecture_summary = self._qwen_summary(
            prompt=(
                "Write a concise architecture summary based on modules, files, and patterns in context.\n"
                f"Languages: {dict(lang_counter)}\n"
                f"Detected architecture: {detected_architecture}\n"
                f"Detected framework: {detected_framework}\n"
                f"Context:\n{context}"
            ),
            fallback=architecture_fallback,
        )
        dependency_summary = self._qwen_summary(
            prompt=(
                "Write a concise dependency overview from imports/usages visible in context. "
                "If limited evidence, explicitly note uncertainty.\n"
                f"Context:\n{context}"
            ),
            fallback=dependency_fallback,
        )

        db.insert_summary(
            project_id=project_id,
            summary_type="project",
            title="Project Overview",
            summary=project_summary,
            metadata={"languages": dict(lang_counter)},
        )

        db.insert_summary(
            project_id=project_id,
            summary_type="architecture",
            title="Architecture Overview",
            summary=architecture_summary,
            metadata={"top_languages": dict(lang_counter)},
        )

        db.insert_summary(
            project_id=project_id,
            summary_type="dependency",
            title="Dependency Overview",
            summary=dependency_summary,
            metadata={},
        )

    def list_summaries(self, project_id: int) -> list[dict]:
        return db.list_summaries(project_id)

    def list_files(self, project_id: int) -> list[dict]:
        return db.list_source_files(project_id)

    def _truncate_context(self, chunks: list[dict], max_chars: int = 8000) -> str:
        parts: list[str] = []
        total = 0
        for chunk in chunks:
            header = (
                f"FILE: {chunk.get('file_path') or ''}\n"
                f"LANGUAGE: {chunk.get('language') or ''}\n"
                f"SYMBOL: {chunk.get('symbol_name') or '-'} ({chunk.get('symbol_type') or ''})\n"
                f"RANGE: {chunk.get('start_line', 0)}-{chunk.get('end_line', 0)}\n"
                f"CHUNK_TYPE: {chunk.get('chunk_type') or ''}\n\n"
            )
            body = chunk.get('content') or ''
            block = f"{header}{body}".strip()
            next_total = total + len(block) + 2
            if next_total > max_chars:
                break
            parts.append(block)
            total = next_total
        return "\n\n".join(parts)

    def get_file_explanation(self, project_id: int, file_id: int) -> dict:
        project = db.get_project(project_id)
        if not project:
            raise ValueError("project not found")

        file_record = db.get_source_file(project_id, file_id)
        if not file_record:
            raise ValueError("file not found")

        cached = db.get_file_summary(project_id, file_id)
        if cached:
            return {
                "project_id": project_id,
                "file_id": file_id,
                "path": file_record["path"],
                "language": file_record["language"],
                "title": cached["title"],
                "explanation": cached["summary"],
                "available": bool(cached["summary"].strip()),
                "cached": True,
            }

        chunks = db.get_file_chunks(project_id, file_id)
        if not chunks:
            return {
                "project_id": project_id,
                "file_id": file_id,
                "path": file_record["path"],
                "language": file_record["language"],
                "title": Path(file_record["path"]).name,
                "explanation": "No explanation available yet for this file.",
                "available": False,
                "cached": False,
            }

        context = self._truncate_context(chunks)
        fallback = (
            f"This file is {file_record['path']} and is written in {file_record['language']}. "
            "No explanation available yet for this file."
        )
        explanation = self._qwen_summary(
            prompt=(
                "Write a concise file explanation grounded only in the indexed repository context.\n"
                "Cover the file's role or purpose, what it contains, and why it matters in the project.\n"
                "If the evidence is limited, explicitly say that a full explanation is not available yet.\n"
                f"File: {file_record['path']}\n"
                f"Language: {file_record['language']}\n"
                f"Context:\n{context}"
            ),
            fallback=fallback,
        )
        available = bool(explanation.strip()) and explanation.strip() != fallback.strip()

        title = Path(file_record["path"]).name
        if available:
            db.upsert_file_summary(
                project_id=project_id,
                file_id=file_id,
                title=title,
                summary=explanation,
                metadata={
                    "path": file_record["path"],
                    "language": file_record["language"],
                    "source": "file_explorer",
                },
            )

        return {
            "project_id": project_id,
            "file_id": file_id,
            "path": file_record["path"],
            "language": file_record["language"],
            "title": title,
            "explanation": explanation,
            "available": available,
            "cached": False,
        }


summary_service = SummaryService()
