from __future__ import annotations

import logging
import re
from typing import Any

import numpy as np

from app.core.config import settings
from app.core.db import db
from app.embeddings.bge_m3_service import bge_m3_service
from app.indexing.faiss_service import faiss_service


logger = logging.getLogger(__name__)


class RetrievalService:
    # Setup/run question keywords for intentional ranking
    SETUP_KEYWORDS = {
        "run",
        "start",
        "launch",
        "execute",
        "build",
        "install",
        "setup",
        "configure",
        "initialize",
        "how to",
        "getting started",
        "quick start",
        "docker",
        "requirements",
        "dependencies",
        "npm",
        "pip",
        "yarn",
        "make",
    }

    # Files to prioritize for setup/run questions
    SETUP_FILES = {
        "readme.md",
        "readme.txt",
        "package.json",
        "requirements.txt",
        "dockerfile",
        "docker-compose.yml",
        "pyproject.toml",
        "setup.py",
        "makefile",
        ".env.example",
        "env.example",
        "tsconfig.json",
        "vite.config.ts",
        "vite.config.js",
    }

    INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
        "setup": (
            "run",
            "start",
            "install",
            "setup",
            "build",
            "launch",
            "execute",
            "dependencies",
            "requirements",
            "docker",
        ),
        "architecture": ("frontend", "backend", "fullstack", "full stack", "api", "server", "client"),
        "overview": ("brief", "summary", "overview", "what does", "purpose", "technologies", "tech stack"),
        "entrypoint": ("entry point", "main file", "where does app start", "bootstrap", "initialization"),
    }

    INTENT_EXEMPLARS: dict[str, tuple[str, ...]] = {
        "installation": (
            "how to do it on my laptop",
            "i have a django project on my desktop",
            "i want to create a new django project",
            "help me set up",
            "getting started guide",
            "how to begin with this",
            "i need to install this",
            "how do i install and run this project",
        ),
        "configuration": (
            "how to configure",
            "change the settings",
            "modify the config",
            "set up the database",
            "update environment variables",
            "configure the application",
        ),
        "usage": (
            "how to use",
            "example code",
            "show me how to",
            "demonstrate this",
            "walk me through usage",
            "how do i use this feature",
        ),
        "troubleshooting": (
            "not working",
            "getting an error",
            "this fails",
            "debug this",
            "why is this broken",
            "help fix this issue",
        ),
        "general": (
            "what is",
            "tell me about",
            "explain",
            "overview",
            "give me a summary",
            "what does this project do",
        ),
    }

    SEMANTIC_TO_INTERNAL_INTENT: dict[str, str] = {
        "installation": "setup",
        "configuration": "setup",
        "usage": "overview",
        "troubleshooting": "general",
        "general": "general",
    }

    INTENT_CONFIDENCE_THRESHOLD: float = 0.6

    def __init__(self) -> None:
        self._intent_exemplar_embeddings: dict[str, np.ndarray] | None = None

    SETUP_PRIORITY_PATTERNS = (
        "readme.md",
        "package.json",
        "requirements.txt",
        "pyproject.toml",
        "dockerfile",
        "docker-compose.yml",
        "makefile",
        ".env.example",
        "env.example",
        "vite.config.ts",
        "main.py",
        "app.py",
        "manage.py",
        "settings.py",
        "urls.py",
        "wsgi.py",
        "asgi.py",
        "server.js",
    )

    FRONTEND_INDICATORS = (
        "package.json",
        "vite.config.ts",
        "vite.config.js",
        "src/main.tsx",
        "src/main.jsx",
        "index.html",
        ".tsx",
        ".jsx",
        "react",
        "vue",
    )

    BACKEND_INDICATORS = (
        "main.py",
        "app.py",
        "manage.py",
        "settings.py",
        "urls.py",
        "wsgi.py",
        "asgi.py",
        "server.js",
        "requirements.txt",
        "pyproject.toml",
        "api/",
        "routes",
        ".py",
    )

    BRIEF_PRIORITY_PATTERNS = (
        "readme.md",
        "package.json",
        "pyproject.toml",
        "requirements.txt",
        "manage.py",
        "settings.py",
        "urls.py",
        "wsgi.py",
        "asgi.py",
        "main.py",
        "app.py",
        "src/app.tsx",
        "src/main.tsx",
    )

    ENTRY_PRIORITY_PATTERNS = (
        "main.py",
        "app.py",
        "server.py",
        "server.js",
        "manage.py",
        "settings.py",
        "urls.py",
        "wsgi.py",
        "asgi.py",
        "src/main.tsx",
        "src/main.jsx",
        "index.html",
        "main.ts",
        "index.ts",
    )

    def _supplemental_patterns_for_intent(self, intent: str) -> list[str]:
        if intent == "setup":
            return list(self.SETUP_PRIORITY_PATTERNS)
        if intent == "architecture":
            return list(dict.fromkeys([*self.FRONTEND_INDICATORS, *self.BACKEND_INDICATORS]))
        if intent == "overview":
            return list(self.BRIEF_PRIORITY_PATTERNS)
        if intent == "entrypoint":
            return list(self.ENTRY_PRIORITY_PATTERNS)
        return []

    def _is_setup_question(self, question: str) -> bool:
        """Detect if the question is about setup, running, installation, or configuration."""
        q_lower = question.lower()
        return any(keyword in q_lower for keyword in self.SETUP_KEYWORDS)

    def _build_intent_exemplar_embeddings(self) -> None:
        if self._intent_exemplar_embeddings is not None:
            return

        embeddings: dict[str, np.ndarray] = {}
        for intent, exemplars in self.INTENT_EXEMPLARS.items():
            vecs = bge_m3_service.embed_documents(exemplars).detach().cpu().numpy().astype(np.float32)
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            embeddings[intent] = vecs / norms
        self._intent_exemplar_embeddings = embeddings

    def _semantic_intent(self, question: str) -> tuple[str, float]:
        self._build_intent_exemplar_embeddings()
        if self._intent_exemplar_embeddings is None:
            return "general", 0.0

        query_vec = bge_m3_service.embed_query(question).detach().cpu().numpy().astype(np.float32)
        query_norm = float(np.linalg.norm(query_vec))
        if query_norm == 0.0:
            return "general", 0.0

        query_unit = query_vec / query_norm
        best_intent = "general"
        best_score = -1.0

        for intent, exemplar_matrix in self._intent_exemplar_embeddings.items():
            # Dense vectors are normalized for cosine-like dot-product similarity.
            score = float(np.max(exemplar_matrix @ query_unit))
            if score > best_score:
                best_score = score
                best_intent = intent

        return best_intent, best_score

    def _detect_intent(self, question: str) -> str:
        semantic_intent, confidence = self._semantic_intent(question)
        if confidence < self.INTENT_CONFIDENCE_THRESHOLD:
            logger.warning(
                "semantic intent below threshold; defaulting to general",
                extra={
                    "event": "semantic_intent_low_confidence",
                    "details": {
                        "question": question,
                        "predicted_intent": semantic_intent,
                        "confidence": confidence,
                        "threshold": self.INTENT_CONFIDENCE_THRESHOLD,
                    },
                },
            )
            semantic_intent = "general"

        return self.SEMANTIC_TO_INTERNAL_INTENT.get(semantic_intent, "general")

    def _tokenize_question_keywords(self, question: str) -> set[str]:
        return {tok for tok in re.findall(r"[a-zA-Z0-9_\-]+", question.lower()) if len(tok) >= 3}

    def _keyword_overlap_score(self, question_tokens: set[str], content: str, file_path: str) -> float:
        hay = f"{file_path}\n{content}".lower()
        overlap = sum(1 for t in question_tokens if t in hay)
        return min(0.25, overlap * 0.03)

    def _top_level_doc_boost(self, file_path: str) -> float:
        normalized = file_path.strip("/").lower()
        if "/" not in normalized and normalized.startswith("readme"):
            return 0.2
        if normalized in {"package.json", "requirements.txt", "pyproject.toml"}:
            return 0.15
        return 0.0

    def _intent_filename_boost(self, intent: str, file_path: str, content: str) -> float:
        lower = file_path.lower()
        boost = 0.0

        if intent == "setup":
            if any(p in lower for p in self.SETUP_PRIORITY_PATTERNS):
                boost += 0.35
            if "scripts" in content.lower() and "start" in content.lower():
                boost += 0.12

        elif intent == "architecture":
            has_front = any(p in lower for p in self.FRONTEND_INDICATORS)
            has_back = any(p in lower for p in self.BACKEND_INDICATORS)
            if has_front:
                boost += 0.2
            if has_back:
                boost += 0.2

        elif intent == "overview":
            if any(p in lower for p in self.BRIEF_PRIORITY_PATTERNS):
                boost += 0.28

        elif intent == "entrypoint":
            if any(p in lower for p in self.ENTRY_PRIORITY_PATTERNS):
                boost += 0.35

        return boost

    def _rerank_score(self, row: dict[str, Any], question: str, intent: str) -> float:
        base_score = float(row.get("score", 0.0))
        file_path = row.get("file_path", "")
        content = row.get("content", "")
        q_tokens = self._tokenize_question_keywords(question)

        rerank = base_score
        rerank += self._intent_filename_boost(intent, file_path, content)
        rerank += self._top_level_doc_boost(file_path)
        rerank += self._keyword_overlap_score(q_tokens, content, file_path)

        return rerank

    def _clean_excerpt(self, content: str) -> str:
        lines = []
        for line in content.splitlines():
            stripped = line.strip()
            if any(
                stripped.startswith(prefix)
                for prefix in ("FILE:", "LANGUAGE:", "SYMBOL:", "RANGE:", "CHUNK_TYPE:", "Score:", "Content:")
            ):
                continue
            if stripped.startswith("[Chunk #"):
                continue
            lines.append(line)
        cleaned = "\n".join(lines).strip()
        return "\n".join(cleaned.splitlines()[:24])

    def _why_it_matters(self, file_path: str, intent: str) -> str:
        lower = file_path.lower()

        if "readme" in lower:
            return "primary project description and usage guidance"
        if "package.json" in lower:
            return "project scripts, dependencies, and toolchain"
        if lower.endswith("requirements.txt") or "pyproject.toml" in lower:
            return "backend/runtime dependencies and project configuration"
        if "vite.config" in lower:
            return "frontend build and dev-server configuration"
        if lower.endswith("manage.py"):
            return "Django command-line entrypoint"
        if lower.endswith("settings.py"):
            return "Django project settings"
        if lower.endswith("urls.py"):
            return "Django URL routing"
        if lower.endswith("wsgi.py"):
            return "Django WSGI application entrypoint"
        if lower.endswith("asgi.py"):
            return "Django ASGI application entrypoint"
        if any(x in lower for x in ("main.py", "app.py", "server.py", "server.js", "main.tsx", "main.jsx", "index.html")):
            return "likely startup or entry flow for the application"
        if intent == "architecture":
            return "useful evidence for frontend/backend classification"
        if intent == "setup":
            return "useful evidence for installation and run instructions"
        if intent == "overview":
            return "useful evidence for project purpose and structure"
        return "relevant implementation evidence"

    def _boost_setup_file_score(self, row: dict[str, Any], question: str) -> float:
        """Apply boost score multiplier if row is from a setup file and question is setup-related."""
        if not self._is_setup_question(question):
            return row["score"]

        file_lower = row["file_path"].lower()
        for setup_file in self.SETUP_FILES:
            if setup_file in file_lower:
                # Boost setup files for setup questions by 50%
                return row["score"] * 1.5

        return row["score"]

    def retrieve(
        self,
        project_id: int,
        question: str,
        top_k: int | None = None,
        language: str | None = None,
        file_path: str | None = None,
        symbol_name: str | None = None,
    ) -> list[dict[str, Any]]:
        if not faiss_service.exists(project_id):
            return []

        top = top_k or settings.retrieval_top_k
        query = bge_m3_service.embed_query(question)
        q = query.detach().cpu().numpy().astype(np.float32)
        index, _ = faiss_service.load(project_id)
        index_dim = int(getattr(index, "d", -1))
        query_dim = int(q.shape[0] if q.ndim == 1 else q.shape[1])
        print(f"[retrieval-dim-check] project_id={project_id} query_dim={query_dim} index_dim={index_dim}")
        matches = faiss_service.search(project_id=project_id, query_vector=q, top_k=max(top * 3, top))

        chunk_ids = [chunk_id for chunk_id, _score in matches]
        chunk_rows = db.get_chunks_with_file(chunk_ids)
        score_map = {chunk_id: score for chunk_id, score in matches}

        # Intent-aware supplemental retrieval for high-signal files that vector search can miss.
        intent = self._detect_intent(question)
        supplemental_patterns = self._supplemental_patterns_for_intent(intent)
        supplemental_rows = db.get_project_chunks_by_path_patterns(
            project_id=project_id,
            patterns=supplemental_patterns,
            limit=max(top * 3, 18),
        )

        merged_by_id: dict[int, dict[str, Any]] = {}
        for row in chunk_rows:
            merged_by_id[row["id"]] = row
        for row in supplemental_rows:
            merged_by_id.setdefault(row["id"], row)
        merged_rows = list(merged_by_id.values())

        filtered = []
        for row in merged_rows:
            if language and row["language"] != language:
                continue
            if file_path and file_path not in row["file_path"]:
                continue
            if symbol_name and (row.get("symbol_name") or "") != symbol_name:
                continue
            base_score = float(score_map.get(row["id"], 0.04))
            # Apply setup file boosting for relevant questions
            row["score"] = self._boost_setup_file_score({"score": base_score, **row}, question)
            row["rerank_score"] = self._rerank_score(row, question, intent)
            filtered.append(row)

        filtered.sort(key=lambda x: x.get("rerank_score", x["score"]), reverse=True)

        # Diversify evidence: keep strongest chunk per file first.
        deduped: list[dict[str, Any]] = []
        seen_files: set[str] = set()
        for row in filtered:
            path = row.get("file_path", "")
            if path in seen_files:
                continue
            seen_files.add(path)
            deduped.append(row)
            if len(deduped) >= top:
                break

        return deduped

    def build_context(self, rows: list[dict[str, Any]], question: str | None = None) -> str:
        if not rows:
            return "No files found in repository."

        intent = self._detect_intent(question or "")

        setup_files = []
        entry_files = []
        config_files = []
        code_files = []

        setup_patterns = {"readme", "requirements", "dockerfile", "docker-compose", "makefile", "env"}
        entry_patterns = {"main", "index", "app", "server", "bootstrap", "start"}
        config_patterns = {"package.json", "tsconfig", "vite", "webpack", "babel", "pyproject", "setup.py"}

        for row in rows:
            file_path_lower = row["file_path"].lower()

            if any(p in file_path_lower for p in setup_patterns):
                setup_files.append(row)
            elif any(p in file_path_lower for p in entry_patterns):
                entry_files.append(row)
            elif any(p in file_path_lower for p in config_patterns):
                config_files.append(row)
            else:
                code_files.append(row)

        context_parts = ["Repository Evidence Pack:"]

        if setup_files:
            context_parts.append("\n## Setup & Configuration Files")
            for row in setup_files[:3]:
                excerpt = self._clean_excerpt(row["content"])
                context_parts.append(
                    f"File: {row['file_path']}\n"
                    f"Why it matters: {self._why_it_matters(row['file_path'], intent)}\n"
                    f"Relevant excerpt:\n{excerpt}"
                )

        if entry_files:
            context_parts.append("\n## Entry Points & Main Files")
            for row in entry_files[:3]:
                excerpt = self._clean_excerpt(row["content"])
                context_parts.append(
                    f"File: {row['file_path']}\n"
                    f"Why it matters: {self._why_it_matters(row['file_path'], intent)}\n"
                    f"Relevant excerpt:\n{excerpt}"
                )

        if config_files:
            context_parts.append("\n## Project Configuration")
            for row in config_files[:3]:
                excerpt = self._clean_excerpt(row["content"])
                context_parts.append(
                    f"File: {row['file_path']}\n"
                    f"Why it matters: {self._why_it_matters(row['file_path'], intent)}\n"
                    f"Relevant excerpt:\n{excerpt}"
                )

        if code_files:
            context_parts.append("\n## Source Code")
            for row in code_files[:3]:
                excerpt = self._clean_excerpt(row["content"])
                context_parts.append(
                    f"File: {row['file_path']}\n"
                    f"Why it matters: {self._why_it_matters(row['file_path'], intent)}\n"
                    f"Relevant excerpt:\n{excerpt}"
                )

        return "\n".join(context_parts)


retrieval_service = RetrievalService()
