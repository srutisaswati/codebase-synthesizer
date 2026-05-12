from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


class StackDetectionService:
    _CODE_LANGUAGES = {"python", "typescript", "javascript", "java", "go", "rust"}

    def _read_file_text(self, path: str, max_chars: int = 12000) -> str:
        try:
            return Path(path).read_text(encoding="utf-8", errors="ignore")[:max_chars]
        except Exception:
            return ""

    def _safe_load_json(self, path: str) -> dict[str, Any]:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8", errors="ignore"))
        except Exception:
            return {}

    def detect(self, files: list[dict[str, Any]]) -> dict[str, Any]:
        language_scores: dict[str, float] = {
            "python": 0.0,
            "typescript": 0.0,
            "javascript": 0.0,
            "java": 0.0,
            "go": 0.0,
            "rust": 0.0,
        }
        framework_scores: dict[str, float] = {
            "Django": 0.0,
            "FastAPI": 0.0,
            "Flask": 0.0,
            "Express": 0.0,
            "React": 0.0,
            "Vite": 0.0,
            "Next.js": 0.0,
        }
        evidence: list[str] = []

        # Base language evidence from indexed files.
        for entry in files:
            language = (entry.get("language") or "").lower()
            if language in self._CODE_LANGUAGES:
                language_scores[language] += 1.0

        path_set = {str(entry.get("path") or "").lower() for entry in files}
        file_map = {str(entry.get("path") or "").lower(): str(entry.get("abs_path") or "") for entry in files}

        def add_framework(framework: str, score: float, reason: str) -> None:
            framework_scores[framework] += score
            evidence.append(f"{framework}: {reason} (+{score:.1f})")

        def add_language(language: str, score: float, reason: str) -> None:
            if language in language_scores:
                language_scores[language] += score
                evidence.append(f"{language}: {reason} (+{score:.1f})")

        # Config and file-based fingerprints.
        if "manage.py" in path_set:
            add_framework("Django", 6.0, "manage.py present")
            add_language("python", 3.0, "manage.py present")
        for django_key in ("settings.py", "urls.py", "wsgi.py", "asgi.py"):
            if any(p.endswith(f"/{django_key}") or p == django_key for p in path_set):
                add_framework("Django", 2.5, f"{django_key} present")
                add_language("python", 1.0, f"{django_key} present")

        if "vite.config.ts" in path_set or "vite.config.js" in path_set:
            add_framework("Vite", 4.0, "vite config present")
            add_language("typescript", 1.5, "vite config suggests TS/JS frontend")

        if any(p.endswith("next.config.js") or p.endswith("next.config.mjs") or p.endswith("next.config.ts") for p in path_set):
            add_framework("Next.js", 5.0, "next config present")
            add_language("typescript", 1.0, "next config suggests TS/JS")

        if "go.mod" in path_set:
            add_language("go", 5.0, "go.mod present")
        if "cargo.toml" in path_set:
            add_language("rust", 5.0, "Cargo.toml present")
        if "pom.xml" in path_set or "build.gradle" in path_set or "build.gradle.kts" in path_set:
            add_language("java", 5.0, "java build manifest present")

        # Package manifests.
        package_json_path = file_map.get("package.json")
        if package_json_path:
            package = self._safe_load_json(package_json_path)
            deps = {
                **(package.get("dependencies") or {}),
                **(package.get("devDependencies") or {}),
            }
            scripts = package.get("scripts") or {}
            dep_keys = {str(k).lower() for k in deps.keys()}
            script_values = " ".join(str(v).lower() for v in scripts.values())

            if "react" in dep_keys:
                add_framework("React", 5.0, "react dependency in package.json")
            if "next" in dep_keys:
                add_framework("Next.js", 5.0, "next dependency in package.json")
            if "express" in dep_keys:
                add_framework("Express", 5.0, "express dependency in package.json")
                add_language("javascript", 2.0, "express dependency suggests backend JS")
            if "vite" in dep_keys or "vite" in script_values:
                add_framework("Vite", 3.5, "vite dependency or scripts")

        # Content-based fingerprints.
        for entry in files:
            rel_path = str(entry.get("path") or "").lower()
            abs_path = str(entry.get("abs_path") or "")
            if not abs_path:
                continue

            # Read only likely signal files to avoid heavy scans.
            should_scan = (
                rel_path.endswith(".py")
                or rel_path.endswith(".ts")
                or rel_path.endswith(".tsx")
                or rel_path.endswith(".js")
                or rel_path.endswith(".jsx")
                or rel_path.endswith("package.json")
                or rel_path.endswith("requirements.txt")
                or rel_path.endswith("pyproject.toml")
            )
            if not should_scan:
                continue

            text = self._read_file_text(abs_path)
            if not text:
                continue

            lowered = text.lower()

            if "from fastapi import" in lowered or "import fastapi" in lowered:
                add_framework("FastAPI", 4.0, f"{rel_path} imports fastapi")
                add_language("python", 1.5, "FastAPI import suggests python")
            if "fastapi(" in lowered:
                add_framework("FastAPI", 3.5, f"{rel_path} contains FastAPI(")
            if "apirouter(" in lowered:
                add_framework("FastAPI", 2.0, f"{rel_path} contains APIRouter(")
            if "uvicorn" in lowered:
                add_framework("FastAPI", 1.0, f"{rel_path} references uvicorn")

            if "from flask import" in lowered or re.search(r"\bflask\(__name__\)", lowered):
                add_framework("Flask", 4.5, f"{rel_path} contains flask app markers")
                add_language("python", 1.5, "Flask markers suggest python")

            if "django.contrib" in lowered or "installed_apps" in lowered or "django_settings_module" in lowered:
                add_framework("Django", 2.5, f"{rel_path} contains django settings markers")
                add_language("python", 1.0, "Django markers suggest python")
            if "urlpatterns" in lowered:
                add_framework("Django", 1.5, f"{rel_path} contains urlpatterns")

            if "express()" in lowered or "app.listen(" in lowered:
                add_framework("Express", 3.0, f"{rel_path} contains express runtime markers")
                add_language("javascript", 1.0, "Express markers suggest javascript")
            if "from 'react'" in lowered or 'from "react"' in lowered:
                add_framework("React", 2.5, f"{rel_path} imports react")
            if rel_path.endswith("src/app.tsx") or rel_path.endswith("src/main.tsx"):
                add_framework("React", 2.5, f"{rel_path} frontend entrypoint")
                add_language("typescript", 1.0, "tsx entrypoint suggests typescript")

        # Language selection.
        sorted_languages = sorted(language_scores.items(), key=lambda item: item[1], reverse=True)
        best_language, best_language_score = sorted_languages[0]
        second_language_score = sorted_languages[1][1] if len(sorted_languages) > 1 else 0.0

        language_confidence = 0.0
        if best_language_score > 0:
            language_confidence = best_language_score / max(1.0, best_language_score + second_language_score)

        if best_language_score < 2.0:
            best_language = "unknown"
            language_confidence = 0.2

        # Framework selection with mixed-stack handling.
        sorted_frameworks = sorted(framework_scores.items(), key=lambda item: item[1], reverse=True)
        top_framework, top_framework_score = sorted_frameworks[0]
        second_framework, second_framework_score = sorted_frameworks[1]

        if top_framework_score < 3.0:
            detected_framework = "Unknown"
            framework_confidence = 0.25
        else:
            framework_confidence = top_framework_score / max(1.0, top_framework_score + second_framework_score)
            frontend_set = {"React", "Vite", "Next.js"}
            backend_set = {"Django", "FastAPI", "Flask", "Express"}
            if (
                top_framework in frontend_set
                and second_framework in backend_set
                and second_framework_score >= 4.0
            ) or (
                top_framework in backend_set
                and second_framework in frontend_set
                and second_framework_score >= 4.0
            ):
                detected_framework = f"{top_framework} + {second_framework}"
                framework_confidence = min(0.95, (top_framework_score + second_framework_score) / max(1.0, sum(framework_scores.values())))
            else:
                detected_framework = top_framework

        # Architecture inference.
        frontend_signal = 0.0
        backend_signal = 0.0

        if framework_scores["React"] > 0 or framework_scores["Vite"] > 0 or framework_scores["Next.js"] > 0:
            frontend_signal += framework_scores["React"] + framework_scores["Vite"] + framework_scores["Next.js"]
        if framework_scores["Django"] > 0 or framework_scores["FastAPI"] > 0 or framework_scores["Flask"] > 0 or framework_scores["Express"] > 0:
            backend_signal += framework_scores["Django"] + framework_scores["FastAPI"] + framework_scores["Flask"] + framework_scores["Express"]

        if any(p.startswith("frontend/") for p in path_set) or any(p.startswith("src/components/") for p in path_set):
            frontend_signal += 2.0
            evidence.append("architecture: frontend folder/component structure detected (+2.0)")
        if any(p.startswith("backend/") for p in path_set) or any("/api/" in p for p in path_set) or any("/routes" in p for p in path_set):
            backend_signal += 2.0
            evidence.append("architecture: backend folder/routes structure detected (+2.0)")

        if frontend_signal >= 5.0 and backend_signal >= 5.0:
            detected_architecture = "Full-stack application with frontend and backend layers"
            architecture_confidence = min(0.95, (frontend_signal + backend_signal) / max(10.0, frontend_signal + backend_signal))
        elif backend_signal >= 5.0:
            if framework_scores["Django"] >= 6.0:
                detected_architecture = "Layered backend web application (Django-style)"
            else:
                detected_architecture = "Layered backend web application"
            architecture_confidence = min(0.95, backend_signal / max(6.0, backend_signal + frontend_signal))
        elif frontend_signal >= 5.0:
            detected_architecture = "Frontend component-based SPA"
            architecture_confidence = min(0.95, frontend_signal / max(6.0, backend_signal + frontend_signal))
        else:
            detected_architecture = "Unknown architecture"
            architecture_confidence = 0.25

        overall_confidence = round((language_confidence + framework_confidence + architecture_confidence) / 3.0, 3)

        language_labels = {
            "python": "Python",
            "typescript": "TypeScript",
            "javascript": "JavaScript",
            "java": "Java",
            "go": "Go",
            "rust": "Rust",
            "unknown": "Unknown",
        }
        language_label = language_labels.get(best_language, "Unknown")

        return {
            "detected_primary_language": language_label,
            "detected_framework": detected_framework,
            "detected_architecture": detected_architecture,
            "detection_confidence": overall_confidence,
            "detected_stack_details": {
                "language_scores": {k: round(v, 3) for k, v in language_scores.items()},
                "framework_scores": {k: round(v, 3) for k, v in framework_scores.items()},
                "language_confidence": round(language_confidence, 3),
                "framework_confidence": round(framework_confidence, 3),
                "architecture_confidence": round(architecture_confidence, 3),
                "evidence": evidence[:40],
            },
        }


stack_detection_service = StackDetectionService()
