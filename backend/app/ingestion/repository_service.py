import io
import logging
import os
import zipfile
from pathlib import Path

from app.core.config import settings
from app.core.db import db

logger = logging.getLogger(__name__)

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
}

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".jar",
    ".exe",
    ".so",
    ".dylib",
    ".dll",
    ".bin",
    ".mp4",
    ".mp3",
    ".mov",
    ".avi",
    ".woff",
    ".woff2",
}

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".md": "markdown",
    ".json": "json",
}


class RepositoryService:
    def create_project(
        self,
        name: str,
        description: str,
        repo_path: str | None = None,
        user_selected_language: str | None = None,
        user_selected_framework: str | None = None,
        user_selected_architecture: str | None = None,
    ) -> dict:
        if repo_path:
            resolved = Path(repo_path).resolve()
            repo_root = Path(settings.repo_root).resolve()
            if repo_root not in resolved.parents and resolved != repo_root:
                raise ValueError("repo_path must be under REPO_ROOT")
            if not resolved.exists() or not resolved.is_dir():
                raise ValueError("repo_path must exist and be a directory")
            project_repo = str(resolved)
        else:
            temp_repo = Path(settings.repo_root) / "pending"
            temp_repo.mkdir(parents=True, exist_ok=True)
            project_repo = str(temp_repo)

        project = db.create_project(
            name=name,
            description=description,
            repo_path=project_repo,
            user_selected_language=user_selected_language,
            user_selected_framework=user_selected_framework,
            user_selected_architecture=user_selected_architecture,
        )

        if not repo_path:
            final_repo = Path(settings.repo_root) / str(project["id"])
            final_repo.mkdir(parents=True, exist_ok=True)
            db.update_project(project["id"], repo_path=str(final_repo))
            project = db.get_project(project["id"])

        return project

    def extract_zip_to_project(self, project_id: int, zip_file_bytes: bytes) -> dict:
        project = db.get_project(project_id)
        if not project:
            raise ValueError("project not found")

        target_root = Path(project["repo_path"]).resolve()
        target_root.mkdir(parents=True, exist_ok=True)

        accepted = 0
        skipped = 0

        with zipfile.ZipFile(io.BytesIO(zip_file_bytes)) as zf:
            for info in zf.infolist():
                member = Path(info.filename)
                if member.is_absolute() or ".." in member.parts:
                    skipped += 1
                    continue
                if any(part in EXCLUDED_DIRS for part in member.parts):
                    skipped += 1
                    continue
                if info.is_dir():
                    continue
                if info.file_size > settings.max_file_size_bytes:
                    skipped += 1
                    continue
                if member.suffix.lower() in BINARY_EXTENSIONS:
                    skipped += 1
                    continue

                output = (target_root / member).resolve()
                if target_root not in output.parents and output != target_root:
                    skipped += 1
                    continue
                output.parent.mkdir(parents=True, exist_ok=True)

                with zf.open(info, "r") as src, open(output, "wb") as dst:
                    dst.write(src.read())
                accepted += 1

        logger.info(
            "zip extracted",
            extra={"event": "zip_extract", "project_id": project_id, "details": {"accepted": accepted, "skipped": skipped}},
        )
        return {"accepted": accepted, "skipped": skipped, "repo_path": str(target_root)}

    def scan_files(self, project_id: int) -> list[dict]:
        project = db.get_project(project_id)
        if not project:
            raise ValueError("project not found")

        root = Path(project["repo_path"]).resolve()
        results: list[dict] = []

        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
            base_path = Path(base)

            for filename in files:
                path = base_path / filename
                rel_path = str(path.relative_to(root))

                if path.suffix.lower() in BINARY_EXTENSIONS:
                    continue

                language = LANGUAGE_MAP.get(path.suffix.lower())
                if not language:
                    continue

                try:
                    size = path.stat().st_size
                except OSError:
                    continue

                if size > settings.max_file_size_bytes:
                    continue

                results.append(
                    {
                        "path": rel_path,
                        "abs_path": str(path),
                        "language": language,
                        "size_bytes": size,
                    }
                )

        return results
