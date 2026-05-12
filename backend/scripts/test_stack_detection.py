from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from app.indexing.stack_detection_service import stack_detection_service

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".json": "json",
    ".md": "markdown",
}


def write(root: Path, rel_path: str, content: str) -> None:
    target = root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def build_file_index(root: Path) -> list[dict]:
    files: list[dict] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        language = LANGUAGE_MAP.get(path.suffix.lower())
        if not language:
            continue
        files.append(
            {
                "path": str(path.relative_to(root)).replace("\\", "/"),
                "abs_path": str(path),
                "language": language,
                "size_bytes": path.stat().st_size,
            }
        )
    return files


def run_case(case_name: str, setup_fn, check_fn) -> None:
    temp_dir = Path(tempfile.mkdtemp(prefix=f"stack-detect-{case_name}-"))
    try:
        setup_fn(temp_dir)
        index = build_file_index(temp_dir)
        detected = stack_detection_service.detect(index)
        check_fn(detected)
        print(f"PASS: {case_name}")
        print(
            f"  language={detected['detected_primary_language']} framework={detected['detected_framework']} "
            f"architecture={detected['detected_architecture']} confidence={detected['detection_confidence']}"
        )
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def case_django_selected_react(root: Path) -> None:
    write(root, "manage.py", "import os\nif __name__ == '__main__':\n    pass\n")
    write(root, "project/settings.py", "INSTALLED_APPS = ['django.contrib.admin']\n")
    write(root, "project/urls.py", "urlpatterns = []\n")
    write(root, "project/wsgi.py", "import os\n")
    write(root, "project/asgi.py", "import os\n")
    write(root, "requirements.txt", "Django==5.0\n")


def check_django(detected: dict) -> None:
    assert detected["detected_primary_language"] == "Python", detected
    assert "Django" in detected["detected_framework"], detected
    assert "backend" in detected["detected_architecture"].lower(), detected


def case_react_selected_django(root: Path) -> None:
    write(
        root,
        "package.json",
        '{"dependencies":{"react":"^19.0.0"},"devDependencies":{"vite":"^6.0.0"},"scripts":{"dev":"vite"}}',
    )
    write(root, "vite.config.ts", "import { defineConfig } from 'vite'\nexport default defineConfig({})\n")
    write(root, "src/main.tsx", "import React from 'react'\nimport App from './App'\n")
    write(root, "src/App.tsx", "export default function App(){return <div>Hello</div>}\n")


def check_react(detected: dict) -> None:
    assert detected["detected_primary_language"] in {"TypeScript", "Javascript"}, detected
    assert "React" in detected["detected_framework"] or "Vite" in detected["detected_framework"], detected
    assert "frontend" in detected["detected_architecture"].lower(), detected


def case_fullstack(root: Path) -> None:
    write(root, "backend/main.py", "from fastapi import FastAPI\napp = FastAPI()\n")
    write(root, "backend/api/routes.py", "from fastapi import APIRouter\nrouter = APIRouter()\n")
    write(
        root,
        "frontend/package.json",
        '{"dependencies":{"react":"^19.0.0"},"devDependencies":{"vite":"^6.0.0"}}',
    )
    write(root, "frontend/src/App.tsx", "export default function App(){return <main/>}\n")
    write(root, "frontend/src/main.tsx", "import React from 'react'\n")


def check_fullstack(detected: dict) -> None:
    assert "full-stack" in detected["detected_architecture"].lower(), detected
    assert "+" in detected["detected_framework"] or "React" in detected["detected_framework"], detected


def case_ambiguous(root: Path) -> None:
    write(root, "README.md", "tiny repo with no clear app framework\n")


def check_ambiguous(detected: dict) -> None:
    assert detected["detected_framework"] == "Unknown", detected
    assert detected["detection_confidence"] <= 0.4, detected


def main() -> None:
    run_case("django-overrides-react-selection", case_django_selected_react, check_django)
    run_case("react-overrides-django-selection", case_react_selected_django, check_react)
    run_case("fullstack", case_fullstack, check_fullstack)
    run_case("ambiguous", case_ambiguous, check_ambiguous)
    print("All stack detection checks passed.")


if __name__ == "__main__":
    main()
