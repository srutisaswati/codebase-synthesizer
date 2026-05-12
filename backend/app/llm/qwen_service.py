from __future__ import annotations

import gc
import logging
import re
import threading

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.core.config import settings
from app.llm.prompts import SYSTEM_PROMPT, build_user_prompt, detect_question_type

logger = logging.getLogger(__name__)

# Hard safety caps to avoid runaway memory usage from misconfigured env values.
HARD_MAX_INPUT_TOKENS = 2048
HARD_MAX_NEW_TOKENS = 384

MODEL_ID = "Qwen/Qwen2.5-Coder-3B-Instruct"
_MODEL = None
_TOKENIZER = None
_MODEL_DEVICE = torch.device("cpu")
_LOAD_LOCK = threading.Lock()


def get_model(low_memory: bool) -> tuple[AutoModelForCausalLM, AutoTokenizer, torch.device, bool, str]:
    global _MODEL, _TOKENIZER, _MODEL_DEVICE

    model_id = settings.qwen_model_id
    if low_memory and settings.qwen_low_memory_model_id.strip():
        model_id = settings.qwen_low_memory_model_id.strip()

    if _MODEL is not None and _TOKENIZER is not None:
        return _MODEL, _TOKENIZER, _MODEL_DEVICE, False, model_id

    with _LOAD_LOCK:
        if _MODEL is not None and _TOKENIZER is not None:
            return _MODEL, _TOKENIZER, _MODEL_DEVICE, False, model_id

        use_cuda = torch.cuda.is_available()
        torch_dtype = "auto" if use_cuda else torch.float32
        device_map = "auto" if use_cuda else "cpu"

        logger.info(
            "loading generation model",
            extra={
                "event": "qwen_load_start",
                "details": {
                    "model_id": model_id,
                    "low_memory": low_memory,
                    "cuda_available": use_cuda,
                },
            },
        )

        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch_dtype,
            device_map=device_map,
            low_cpu_mem_usage=True,
        )
        model.eval()

        _MODEL = model
        _TOKENIZER = tokenizer
        if hasattr(model, "device"):
            _MODEL_DEVICE = model.device
        else:
            _MODEL_DEVICE = torch.device("cuda:0" if use_cuda else "cpu")

        logger.info(
            "generation model loaded",
            extra={
                "event": "qwen_load_success",
                "details": {
                    "model_id": model_id,
                    "low_memory": low_memory,
                    "device": str(_MODEL_DEVICE),
                },
            },
        )
        return _MODEL, _TOKENIZER, _MODEL_DEVICE, True, model_id


class QwenOOMError(RuntimeError):
    pass


class QwenService:
    def __init__(self) -> None:
        self.tokenizer = _TOKENIZER
        self.model = _MODEL
        self.generation_device = torch.device("cpu")
        self.last_load_was_fresh = False

    def _effective_model_id(self) -> str:
        if settings.llm_low_memory and settings.qwen_low_memory_model_id.strip():
            return settings.qwen_low_memory_model_id.strip()
        if settings.qwen_model_id:
            return settings.qwen_model_id
        return MODEL_ID

    def _load(self) -> bool:
        try:
            model, tokenizer, device, loaded_fresh, _model_id = get_model(settings.llm_low_memory)
            self.model = model
            self.tokenizer = tokenizer
            self.generation_device = device
            self.last_load_was_fresh = loaded_fresh
            return loaded_fresh
        except torch.OutOfMemoryError as exc:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            raise QwenOOMError("Model out of memory, try a shorter question or context") from exc

    def _sanitize_limits(self, max_new_tokens: int | None = None) -> tuple[int, int]:
        max_input_tokens = max(256, min(settings.qwen_max_input_tokens, HARD_MAX_INPUT_TOKENS))
        safe_max_new_tokens = max_new_tokens if max_new_tokens is not None else settings.qwen_max_new_tokens
        safe_max_new_tokens = max(16, min(safe_max_new_tokens, HARD_MAX_NEW_TOKENS))

        if settings.llm_low_memory:
            max_input_tokens = min(max_input_tokens, settings.llm_low_memory_prompt_token_budget)
            safe_max_new_tokens = min(safe_max_new_tokens, settings.llm_low_memory_max_new_tokens)

        if torch.cuda.is_available():
            free_bytes, _ = torch.cuda.mem_get_info()
            if free_bytes < 1536 * 1024 * 1024:
                max_input_tokens = min(max_input_tokens, 1024)
                safe_max_new_tokens = min(safe_max_new_tokens, 64)
            if free_bytes < 800 * 1024 * 1024:
                max_input_tokens = min(max_input_tokens, 768)
                safe_max_new_tokens = min(safe_max_new_tokens, 48)
            if free_bytes < 600 * 1024 * 1024:
                max_input_tokens = min(max_input_tokens, 512)
                safe_max_new_tokens = min(safe_max_new_tokens, 32)
            if free_bytes < 400 * 1024 * 1024:
                max_input_tokens = min(max_input_tokens, 256)
                safe_max_new_tokens = min(safe_max_new_tokens, 16)

        return max_input_tokens, safe_max_new_tokens

    def _cleanup_after_generate(self) -> None:
        gc.collect()
        if not torch.cuda.is_available():
            return

        # Flush only when reserved-but-unused cache gets large to limit fragmentation.
        reserved = torch.cuda.memory_reserved()
        allocated = torch.cuda.memory_allocated()
        if reserved - allocated > 512 * 1024 * 1024:
            torch.cuda.empty_cache()

    def estimate_prompt_tokens(self, messages: list[dict]) -> int:
        try:
            self._load()
            if self.tokenizer is None:
                return 0
            text = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            return max(1, len(text) // 4)
        except Exception:
            return 0

    def preload(self) -> None:
        self._load()

    def generate(self, messages: list[dict], max_new_tokens: int | None = None, project_id: int | None = None) -> str:
        loaded_now = self._load()
        max_input_tokens, safe_max_new_tokens = self._sanitize_limits(max_new_tokens)

        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

        model_inputs = self.tokenizer(
            [text],
            return_tensors="pt",
            truncation=True,
            max_length=max_input_tokens,
        ).to(self.generation_device)

        prompt_tokens = int(model_inputs.input_ids.shape[1])
        logger.info(
            "generation request",
            extra={
                "event": "qwen_generate",
                "project_id": project_id,
                "details": {
                    "model_id": self._effective_model_id(),
                    "model_reused": not loaded_now,
                    "prompt_tokens": prompt_tokens,
                    "max_new_tokens": safe_max_new_tokens,
                    "low_memory": settings.llm_low_memory,
                },
            },
        )
        try:
            with torch.inference_mode():
                generated_ids = self.model.generate(
                    **model_inputs,
                    max_new_tokens=safe_max_new_tokens,
                    do_sample=False,
                    temperature=1.0,
                    top_p=1.0,
                    use_cache=True,
                )
        except torch.OutOfMemoryError as exc:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.error(
                "qwen generation oom",
                extra={
                    "event": "qwen_oom",
                    "project_id": project_id,
                    "details": {
                        "prompt_chars": len(text),
                        "prompt_tokens": prompt_tokens,
                        "max_new_tokens": safe_max_new_tokens,
                        "cuda_available": torch.cuda.is_available(),
                    },
                },
            )
            raise QwenOOMError("Model out of memory, try a shorter question or context") from exc
        except RuntimeError as exc:
            if "out of memory" not in str(exc).lower():
                raise
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            logger.error(
                "qwen generation oom",
                extra={
                    "event": "qwen_oom",
                    "project_id": project_id,
                    "details": {
                        "prompt_chars": len(text),
                        "prompt_tokens": prompt_tokens,
                        "max_new_tokens": safe_max_new_tokens,
                        "cuda_available": torch.cuda.is_available(),
                    },
                },
            )
            raise QwenOOMError("Model out of memory, try a shorter question or context") from exc

        sliced_output_ids = [
            output_ids[len(input_ids) :]
            for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]
        response = self.tokenizer.batch_decode(sliced_output_ids, skip_special_tokens=True)[0].strip()

        del sliced_output_ids
        del generated_ids
        del model_inputs
        del text

        return response

    def _sanitize_answer(self, answer: str) -> str:
        """Clean answer: remove metadata, fix broken formatting, handle incomplete answers."""
        lines = answer.split("\n")
        sanitized = []

        for line in lines:
            # Skip lines that are file markers from context formatting
            if line.strip().startswith("[FILE:") and line.strip().endswith("]"):
                continue
            if line.strip().startswith("File:"):
                continue
            if line.strip().startswith("Why it matters:"):
                continue
            if line.strip().startswith("Relevant excerpt:"):
                continue
            if line.strip().startswith("===") and line.strip().endswith("==="):
                continue
            if line.strip().startswith("## "):  # Section headers from context
                continue
            # Skip raw metadata headers
            if any(
                line.strip().startswith(prefix)
                for prefix in [
                    "[Chunk #",
                    "FILE:",
                    "LANGUAGE:",
                    "SYMBOL:",
                    "RANGE:",
                    "CHUNK_TYPE:",
                    "Score:",
                    "Content:",
                ]
            ):
                continue
            # Skip internal debug markers
            if any(marker in line for marker in ["(.tsx", "(fallback)", "- (fallback)"]):
                continue
            sanitized.append(line)

        # Join and clean
        result = "\n".join(sanitized).strip()

        # Remove excessive blank lines
        while "\n\n\n" in result:
            result = result.replace("\n\n\n", "\n\n")

        # Fix broken leading punctuation (: , ;)
        result = result.lstrip(":,;. ")

        # If result starts with "The repository" or similar vague openings after long context, trim it
        if result.startswith("The repository contains"):
            # This is often a filler phrase from naive models, try to get the substance
            lines = result.split("\n")
            if len(lines) > 1:
                # Skip the filler first line if there's more useful content
                rest = "\n".join(lines[1:]).strip()
                if len(rest) > 20:
                    result = rest

        # Ensure we don't return empty or near-empty answers
        if not result or len(result) < 10:
            result = "(Unable to generate a meaningful answer from the available context.)"

        return result

    def _dedupe_lines(self, text: str) -> str:
        seen = set()
        out = []
        for line in text.splitlines():
            key = line.strip().lower()
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            out.append(line)
        return "\n".join(out).strip()

    def _remove_weak_opening(self, text: str) -> str:
        weak_prefixes = (
            "this appears to be",
            "it appears to be",
            "based on the retrieved",
            "the retrieved context includes",
            "i found these relevant files",
        )
        stripped = text.lstrip()
        lower = stripped.lower()
        for prefix in weak_prefixes:
            if lower.startswith(prefix):
                parts = re.split(r"[.\n]", stripped, maxsplit=1)
                if len(parts) > 1:
                    return parts[1].strip()
        return text

    def _is_file_list_only(self, text: str) -> bool:
        cleaned = text.strip()
        if not cleaned:
            return True
        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
        if len(lines) == 1 and lines[0].count(",") >= 2 and any(ext in lines[0].lower() for ext in [".md", ".py", ".ts", ".tsx", ".json", ".js", ".html"]):
            return True
        if cleaned.lower().startswith("i found") and any(ext in cleaned.lower() for ext in [".md", ".py", ".ts", ".tsx", ".json", ".js", ".html"]):
            return True
        return False

    def _extract_file_paths(self, context: str) -> list[str]:
        paths: list[str] = []
        for line in context.splitlines():
            stripped = line.strip()
            if stripped.startswith("File:"):
                path = stripped.removeprefix("File:").strip()
                if path:
                    paths.append(path)
            elif stripped.startswith("[FILE:") and stripped.endswith("]"):
                path = stripped.removeprefix("[FILE:").removesuffix("]").strip()
                if path:
                    paths.append(path)
        deduped = []
        seen = set()
        for p in paths:
            key = p.lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(p)
        return deduped

    def _looks_low_quality(self, answer: str) -> bool:
        normalized = answer.strip().lower()
        if len(normalized) < 40:
            return True
        low_quality_markers = [
            "technical jargon not explained",
            "assumptions not stated",
            "unable to generate",
            "retrieved context includes",
            "i found these relevant files",
            "why it matters:",
            "relevant excerpt:",
            "direct classification:",
            "direct answer:",
            "one-sentence summary:",
            "steps to run:",
            "confirmed:",
            "likely:",
            "still unclear:",
            "main purpose or features:",
            "important technical signals:",
            "missing context:",
            "uncertainty:",
            "evidence:",
            "why:",
            "entrypoint file(s):",
            "how startup flows:",
            "supporting evidence:",
            "missing info:",
        ]
        if any(marker in normalized for marker in low_quality_markers):
            return True
        if self._is_file_list_only(answer):
            return True
        return False

    def _strip_template_labels(self, answer: str) -> str:
        label_prefixes = (
            "direct classification:",
            "direct answer:",
            "concept explanation:",
            "plain language:",
            "one-sentence summary:",
            "steps to run:",
            "confirmed:",
            "likely:",
            "still unclear:",
            "main purpose or features:",
            "important technical signals:",
            "missing context:",
            "uncertainty:",
            "evidence:",
            "why:",
            "entrypoint file(s):",
            "how startup flows:",
            "supporting evidence:",
            "missing info:",
        )
        skip_heading_patterns = (
            r"^\d+\.\s*direct answer$",
            r"^\d+\.\s*direct classification$",
            r"^\d+\.\s*concept explanation$",
            r"^\d+\.\s*steps to run$",
            r"^\d+\.\s*confirmed$",
            r"^\d+\.\s*likely$",
            r"^\d+\.\s*still unclear$",
            r"^\d+\.\s*one-sentence summary$",
            r"^\d+\.\s*main purpose or features$",
            r"^\d+\.\s*important technical signals$",
            r"^\d+\.\s*missing context$",
            r"^\d+\.\s*uncertainty$",
            r"^\d+\.\s*evidence$",
            r"^\d+\.\s*why$",
            r"^\d+\.\s*entrypoint file\(s\)$",
            r"^\d+\.\s*how startup flows$",
            r"^\d+\.\s*supported? evidence$",
            r"^\d+\.\s*missing info$",
        )

        cleaned_lines = []
        for raw_line in answer.splitlines():
            line = raw_line.strip()
            if not line:
                cleaned_lines.append("")
                continue
            lowered = line.lower()
            if any(re.match(pattern, lowered) for pattern in skip_heading_patterns):
                continue
            stripped_line = line
            for prefix in label_prefixes:
                if lowered.startswith(prefix):
                    stripped_line = line[len(prefix):].strip()
                    break
            if stripped_line:
                cleaned_lines.append(stripped_line)

        text = "\n".join(cleaned_lines).strip()
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")
        return text

    def _extract_tech_signals(self, file_paths: list[str], context: str) -> list[str]:
        signals: list[str] = []
        lower_files = [p.lower() for p in file_paths]
        lower_context = context.lower()
        framework_profiles = self._framework_profiles(file_paths, context)

        if framework_profiles["django"]["score"] >= 5:
            signals.append("Django backend framework")
        if framework_profiles["fastapi"]["score"] >= 4:
            signals.append("FastAPI backend framework")
        if framework_profiles["flask"]["score"] >= 3:
            signals.append("Flask backend framework")
        if framework_profiles["express"]["score"] >= 4:
            signals.append("Express/Node backend framework")
        if framework_profiles["react_vite"]["score"] >= 4:
            signals.append("React/Vite frontend stack")

        if any("package.json" in p for p in lower_files):
            signals.append("Node.js-style package management (package.json)")
        if any("vite.config" in p for p in lower_files):
            signals.append("Vite build/dev tooling")
        if any(p.endswith((".tsx", ".jsx")) for p in lower_files) or "react" in lower_context:
            signals.append("React-style frontend structure")
        if any(p.endswith("requirements.txt") or "pyproject.toml" in p for p in lower_files):
            signals.append("Python dependency management")
        if any(p.endswith(("main.py", "app.py", "server.py", "server.js")) for p in lower_files):
            signals.append("Backend/service entrypoint patterns")

        return signals[:4]

    def _framework_profiles(self, file_paths: list[str], context: str) -> dict[str, dict[str, Any]]:
        lower_paths = [path.lower() for path in file_paths]
        lower_context = context.lower()

        def has_path(*needles: str) -> bool:
            return any(any(needle in path for needle in needles) for path in lower_paths)

        def has_text(*needles: str) -> bool:
            return any(needle in lower_context for needle in needles)

        profiles: dict[str, dict[str, Any]] = {}

        django_signals = []
        django_score = 0
        if has_path("manage.py"):
            django_signals.append("manage.py")
            django_score += 3
        if has_path("settings.py"):
            django_signals.append("settings.py")
            django_score += 2
        if has_path("urls.py"):
            django_signals.append("urls.py")
            django_score += 2
        if has_path("wsgi.py"):
            django_signals.append("wsgi.py")
            django_score += 2
        if has_path("asgi.py"):
            django_signals.append("asgi.py")
            django_score += 2
        if has_text("installed_apps"):
            django_signals.append("INSTALLED_APPS")
            django_score += 2
        if has_text("django_settings_module"):
            django_signals.append("DJANGO_SETTINGS_MODULE")
            django_score += 2
        if has_text("django.contrib"):
            django_signals.append("django.contrib")
            django_score += 1
        if has_text("urlpatterns"):
            django_signals.append("urlpatterns")
            django_score += 1
        profiles["django"] = {"score": django_score, "signals": django_signals}

        fastapi_signals = []
        fastapi_score = 0
        if has_text("from fastapi"):
            fastapi_signals.append("from fastapi")
            fastapi_score += 2
        if has_text("fastapi("):
            fastapi_signals.append("FastAPI(")
            fastapi_score += 2
        if has_text("apirouter"):
            fastapi_signals.append("APIRouter")
            fastapi_score += 1
        if has_text("uvicorn"):
            fastapi_signals.append("uvicorn")
            fastapi_score += 1
        profiles["fastapi"] = {"score": fastapi_score, "signals": fastapi_signals}

        flask_signals = []
        flask_score = 0
        if has_text("from flask"):
            flask_signals.append("from flask")
            flask_score += 2
        if has_text("flask(__name__)"):
            flask_signals.append("Flask(__name__)")
            flask_score += 3
        if has_text("app.route"):
            flask_signals.append("app.route")
            flask_score += 1
        if has_text("create_app") or has_text("make_app"):
            flask_signals.append("create_app/make_app")
            flask_score += 1
        profiles["flask"] = {"score": flask_score, "signals": flask_signals}

        express_signals = []
        express_score = 0
        if has_text("express"):
            express_signals.append("express")
            express_score += 1
        if has_text("app.listen"):
            express_signals.append("app.listen")
            express_score += 2
        if has_text("router"):
            express_signals.append("router")
            express_score += 1
        if any("package.json" in path for path in lower_paths) and has_text("express"):
            express_signals.append("package.json express dependency")
            express_score += 2
        profiles["express"] = {"score": express_score, "signals": express_signals}

        react_vite_signals = []
        react_vite_score = 0
        if has_path("vite.config"):
            react_vite_signals.append("vite.config.*")
            react_vite_score += 2
        if has_path("src/main.tsx") or has_path("src/main.jsx"):
            react_vite_signals.append("src/main.tsx")
            react_vite_score += 2
        if has_path("src/app.tsx") or has_path("app.tsx"):
            react_vite_signals.append("src/App.tsx")
            react_vite_score += 2
        if has_text("reactdom.createroot") or has_text("import react") or has_text("from 'react'") or has_text('from "react"'):
            react_vite_signals.append("React imports")
            react_vite_score += 1
        if has_path("index.html"):
            react_vite_signals.append("index.html")
            react_vite_score += 1
        profiles["react_vite"] = {"score": react_vite_score, "signals": react_vite_signals}

        return profiles

    def _classify_evidence(self, file_paths: list[str], context: str) -> dict[str, list[str]]:
        lower_paths = [path.lower() for path in file_paths]
        lower_context = context.lower()
        frameworks = self._framework_profiles(file_paths, context)

        frontend_facts = []
        backend_facts = []
        tech_facts = []
        uncertain_facts = []

        if frameworks["django"]["score"] >= 5:
            backend_facts.append("Django backend framework is present")
        if frameworks["fastapi"]["score"] >= 4:
            backend_facts.append("FastAPI backend framework is present")
        if frameworks["flask"]["score"] >= 3:
            backend_facts.append("Flask backend framework is present")
        if frameworks["express"]["score"] >= 4:
            backend_facts.append("Express/Node backend framework is present")

        if frameworks["react_vite"]["score"] >= 4:
            frontend_facts.append("React/Vite frontend stack is present")

        if any("vite.config" in path for path in lower_paths):
            frontend_facts.append("Vite build tooling is present")
        if any(path.endswith((".tsx", ".jsx")) for path in lower_paths):
            frontend_facts.append("React-style UI source files are present")
        if any("src/main.tsx" in path or path.endswith("/main.tsx") for path in lower_paths):
            frontend_facts.append("A frontend entry file is present")
        if any("package.json" in path for path in lower_paths):
            frontend_facts.append("Node package metadata is present")

        has_python_entry = any(path.endswith(("main.py", "app.py", "server.py", "manage.py")) for path in lower_paths)
        has_backend_structure = any(
            token in lower_context for token in ["fastapi", "flask", "django", "router", "api/", "routes/", "controllers/", "urlpatterns", "django.contrib"]
        )
        has_backend_deps = any(path.endswith(("requirements.txt", "pyproject.toml")) for path in lower_paths)
        if has_python_entry:
            backend_facts.append("A Python entry file is present")
        if has_backend_structure:
            backend_facts.append("The code mentions API/router-style backend structure")
        if has_backend_deps:
            backend_facts.append("Python dependency files are present")

        if any("ai" in path or "service" in path for path in lower_paths):
            tech_facts.append("There is a service layer that likely wraps external or AI-related behavior")
        if any(path.endswith((".ts", ".tsx")) for path in lower_paths):
            tech_facts.append("The frontend codebase uses TypeScript")
        if frameworks["django"]["score"] >= 5:
            tech_facts.append("Django is the dominant backend framework")
            tech_facts.append("WSGI/ASGI support is present")
        if frameworks["fastapi"]["score"] >= 4:
            tech_facts.append("FastAPI is the dominant backend framework")
        if frameworks["flask"]["score"] >= 3:
            tech_facts.append("Flask is the dominant backend framework")
        if frameworks["express"]["score"] >= 4:
            tech_facts.append("Express/Node backend structure is present")
        if frameworks["react_vite"]["score"] >= 4:
            tech_facts.append("React + Vite is the frontend stack")
        if any("main.py" in path for path in lower_paths) and frameworks["django"]["score"] < 5:
            tech_facts.append("There may be a Python script or backend entry point")

        if not frontend_facts and not backend_facts:
            uncertain_facts.append("The available files are too sparse to pin down the stack with high confidence")

        return {
            "frontend_facts": frontend_facts,
            "backend_facts": backend_facts,
            "tech_facts": tech_facts,
            "uncertain_facts": uncertain_facts,
        }

    def _evidence_confidence(self, file_paths: list[str], context: str, question_type: str) -> str:
        evidence = self._classify_evidence(file_paths, context)
        frameworks = self._framework_profiles(file_paths, context)
        frontend_score = len(evidence["frontend_facts"])
        backend_score = len(evidence["backend_facts"])
        django_score = frameworks["django"]["score"]
        react_score = frameworks["react_vite"]["score"]
        fastapi_score = frameworks["fastapi"]["score"]
        flask_score = frameworks["flask"]["score"]
        express_score = frameworks["express"]["score"]

        if django_score >= 5 and react_score >= 4:
            return "full-stack"
        if django_score >= 5:
            return "backend-primary"
        if fastapi_score >= 4 or flask_score >= 3 or express_score >= 4:
            return "backend-primary"

        if question_type == "architecture":
            if frontend_score >= 2 and backend_score >= 2:
                return "full-stack"
            if frontend_score >= 2 and backend_score == 0:
                return "frontend-primary"
            if frontend_score >= 1 and backend_score <= 1:
                return "frontend-primary-weak-backend"
            if backend_score >= 2 and frontend_score == 0:
                return "backend-primary"
            return "uncertain"

        if question_type in {"overview", "setup", "entrypoint"}:
            if django_score >= 5 and react_score >= 4:
                return "full-stack"
            if django_score >= 5:
                return "backend-strong"
            if frontend_score >= 2 and backend_score == 0:
                return "frontend-strong"
            if frontend_score >= 2 and backend_score >= 1:
                return "mixed-frontend-python"
            if backend_score >= 2 and frontend_score == 0:
                return "backend-strong"
            return "uncertain"

        return "uncertain"

    def _build_evidence_summary(self, question: str, context: str) -> dict[str, list[str] | str]:
        file_paths = self._extract_file_paths(context)
        question_type = detect_question_type(question)
        evidence = self._classify_evidence(file_paths, context)
        confidence = self._evidence_confidence(file_paths, context, question_type)
        frameworks = self._framework_profiles(file_paths, context)

        confirmed = []
        inferred = []
        missing = []

        confirmed.extend(evidence["frontend_facts"][:3])
        if evidence["backend_facts"]:
            confirmed.extend(evidence["backend_facts"][:2])
        confirmed.extend(evidence["tech_facts"][:2])

        django_signals = frameworks["django"]["signals"]
        fastapi_signals = frameworks["fastapi"]["signals"]
        flask_signals = frameworks["flask"]["signals"]
        express_signals = frameworks["express"]["signals"]
        react_signals = frameworks["react_vite"]["signals"]

        if django_signals:
            confirmed.append(f"Django fingerprints are present: {', '.join(django_signals[:4])}")
        if fastapi_signals:
            confirmed.append(f"FastAPI fingerprints are present: {', '.join(fastapi_signals[:3])}")
        if flask_signals:
            confirmed.append(f"Flask fingerprints are present: {', '.join(flask_signals[:3])}")
        if express_signals:
            confirmed.append(f"Express fingerprints are present: {', '.join(express_signals[:3])}")
        if react_signals:
            confirmed.append(f"React/Vite fingerprints are present: {', '.join(react_signals[:3])}")

        if question_type == "setup":
            if frameworks["django"]["score"] >= 5:
                inferred.append("The project should run as a Django app using the standard `python manage.py runserver` flow")
                if not any(path.endswith(("requirements.txt", "pyproject.toml", "Pipfile")) for path in file_paths):
                    missing.append("I do not see a dependency manifest in the indexed files, so the exact install command is not fully confirmed")
            elif any("package.json" in path for path in file_paths):
                inferred.append("This is likely a Vite/Node frontend run with npm scripts")
            if any(path.endswith("main.py") for path in file_paths):
                inferred.append("There may also be a Python script or helper entry point")
            if not any("package.json" in path for path in file_paths):
                missing.append("I do not see the package manifest, so the exact npm script names are not confirmed")

        elif question_type == "architecture":
            if frameworks["django"]["score"] >= 5 and frameworks["react_vite"]["score"] >= 4:
                inferred.append("The repository appears to be full-stack, with Django on the backend and React/Vite on the frontend")
            elif frameworks["django"]["score"] >= 5:
                inferred.append("The repository looks like a Django backend web application")
            elif confidence == "frontend-primary-weak-backend":
                inferred.append("The repository looks primarily frontend, with a Python file that may be a helper script rather than a full backend")
            elif confidence == "frontend-primary":
                inferred.append("The repository looks primarily frontend")
            elif confidence == "backend-primary":
                inferred.append("The repository looks primarily backend")
            elif confidence == "full-stack":
                inferred.append("Both frontend and backend structure are visible")
            else:
                inferred.append("The visible files are not enough to classify the architecture cleanly")

            if confidence != "full-stack" and frameworks["django"]["score"] < 5:
                missing.append("I do not see strong backend framework evidence such as FastAPI, Flask, Django, or route/controller folders")

        elif question_type == "overview":
            if frameworks["django"]["score"] >= 5 and frameworks["react_vite"]["score"] >= 4:
                inferred.append("The project appears to be a Django backend with a React/Vite frontend")
            elif frameworks["django"]["score"] >= 5:
                inferred.append("The project appears to be a Django backend web application")
            elif evidence["frontend_facts"]:
                inferred.append("The project appears to be a React/Vite frontend")
            if any("service layer" in fact.lower() for fact in evidence["tech_facts"]):
                inferred.append("There is likely an AI-related or external service integration layer")
            if frameworks["django"]["score"] >= 5:
                inferred.append("Django entry points and project configuration files are present")
            elif any(path.endswith("main.py") for path in file_paths):
                inferred.append("A Python file is present, so there may also be a small backend script or entry point")
            if not evidence["frontend_facts"] and frameworks["django"]["score"] < 5:
                missing.append("I do not see enough frontend-specific evidence to describe the app with high confidence")

        elif question_type == "entrypoint":
            if frameworks["django"]["score"] >= 5:
                confirmed.append("manage.py is the Django command-line entry point")
                confirmed.append("settings.py, urls.py, wsgi.py, and asgi.py are core Django project files")
                inferred.append("The standard local startup command is `python manage.py runserver`")
            if any(path.endswith("src/main.tsx") for path in file_paths):
                confirmed.append("src/main.tsx looks like the frontend bootstrap file")
            if any(path.endswith("main.py") for path in file_paths):
                inferred.append("main.py may be a Python entry point or helper script")
            if any("vite.config" in path for path in file_paths):
                inferred.append("Vite configuration points to a standard frontend startup flow")

        return {
            "confidence": confidence,
            "confirmed": confirmed,
            "inferred": inferred,
            "missing": missing,
            "file_paths": file_paths,
        }

    def _answer_from_evidence(self, question: str, context: str) -> str:
        question_type = detect_question_type(question)
        summary = self._build_evidence_summary(question, context)
        confirmed = summary["confirmed"]
        inferred = summary["inferred"]
        missing = summary["missing"]
        file_paths = summary["file_paths"]
        frameworks = self._framework_profiles(file_paths, context)
        django_score = frameworks["django"]["score"]
        react_score = frameworks["react_vite"]["score"]
        readme_signals = self._extract_readme_signals(context)

        def first_or(default: str, items: list[str]) -> str:
            return items[0] if items else default

        def join_sentences(parts: list[str]) -> str:
            filtered = [part.strip().rstrip(".") for part in parts if part and part.strip()]
            if not filtered:
                return ""
            return ". ".join(filtered) + "."

        def join_phrases(items: list[str]) -> str:
            unique_items = []
            seen_items = set()
            for item in items:
                cleaned = item.strip().rstrip(".")
                key = cleaned.lower()
                if not cleaned or key in seen_items:
                    continue
                seen_items.add(key)
                unique_items.append(cleaned)
            return ", ".join(unique_items)

    
        def evidence_sentence(default: str, items: list[str]) -> str:
            text = join_phrases(items)
            return text if text else default

    
        def merge_overview_details() -> str:
            project_bits = []
            if readme_signals:
                project_bits.append(readme_signals)
            if django_score >= 5:
                project_bits.append("The codebase follows standard Django project patterns with configuration, routing, and server entry points")
            if react_score >= 4:
                project_bits.append("There also appears to be a React/Vite frontend")
            return join_sentences(project_bits)

    
        def run_sentence() -> str:
            if django_score >= 5:
                sentence = "This is a Django project. The standard local flow is to install Python dependencies, apply migrations if needed, and start the development server with `python manage.py runserver`."
                if any(path.lower().endswith(("requirements.txt", "pyproject.toml", "pipfile")) for path in file_paths):
                    sentence += " If a requirements.txt or pyproject.toml exists, use it to install packages."
                else:
                    sentence += " If a requirements.txt or pyproject.toml file is missing, the exact install command is not fully confirmed."
                return sentence
            if any("package.json" in path.lower() for path in file_paths):
                return "This looks like a Vite frontend. The usual local flow is to install dependencies with `npm install` and start the dev server with `npm run dev`."
            if any(path.lower().endswith(("requirements.txt", "pyproject.toml")) for path in file_paths):
                return "This looks like a Python project. Create a virtual environment, install the dependencies from the Python manifest, and run the entry point shown in the repository files."
            return "I can see enough to suggest the project has a clear run flow, but the exact startup command is not fully confirmed in the indexed files."

        def architecture_sentence() -> str:
            if django_score >= 5 and react_score >= 4:
                return "This repository looks full-stack, with a Django backend and a React/Vite frontend. I can confirm that from the presence of Django project files and frontend build tooling."
            if django_score >= 5:
                return "This repository looks backend-first and Django-based. I can confirm that from the presence of manage.py, settings.py, urls.py, wsgi.py, and asgi.py, and I do not see strong frontend evidence in the indexed files."
            if react_score >= 4:
                return "This repository looks primarily frontend. The indexed files point to React and Vite, with no strong backend framework evidence."
            return "I cannot classify the architecture with high confidence from the indexed files alone."

        def entrypoint_sentence() -> str:
            if django_score >= 5:
                return "The Django entry point is `manage.py`, and the project configuration is spread across `settings.py`, `urls.py`, `wsgi.py`, and `asgi.py`. Django starts from `manage.py` and uses the project settings plus URL, WSGI, and ASGI configuration."
            if any(path.lower().endswith("src/main.tsx") for path in file_paths):
                return "The frontend entry point is likely `src/main.tsx`, with Vite handling the startup flow."
            if any(path.lower().endswith("main.py") for path in file_paths):
                return "The visible entry files suggest a Python entry point in `main.py`, though the exact startup flow is not fully confirmed."
            return "The entry point is not fully confirmed from the indexed files."

        if question_type == "setup":
            return run_sentence()

        if question_type == "architecture":
            return architecture_sentence()

        if question_type == "overview":
            overview = merge_overview_details()
            if overview:
                return overview
            if django_score >= 5:
                return "This appears to be a Django-based web application."
            if any(path.lower().endswith("main.py") for path in file_paths):
                return "This appears to be a Python-backed project with some frontend or script components."
            return "This appears to be a codebase with a partially visible stack."

        if question_type == "technologies":
            return self._technologies_sentence(django_score, react_score, file_paths, confirmed, inferred)

        if question_type == "concept":
            return self._concept_sentence(question, file_paths, context)

        if question_type == "entrypoint":
            return entrypoint_sentence()

        if django_score >= 5:
            return architecture_sentence()
        if any("package.json" in path.lower() for path in file_paths):
            return "This looks like a frontend project, but the exact stack is not fully confirmed."
        return first_or("The available files point to a small codebase with a clear frontend focus.", confirmed or inferred)

    def _extract_readme_signals(self, context: str) -> str:
        current_file = ""
        readme_lines: list[str] = []
        for line in context.splitlines():
            stripped = line.strip()
            if stripped.startswith("File:"):
                current_file = stripped.removeprefix("File:").strip().lower()
                continue
            if not current_file or "readme" not in current_file:
                continue
            if not stripped:
                continue
            if any(stripped.startswith(prefix) for prefix in ("[FILE:", "LANGUAGE:", "SYMBOL:", "RANGE:", "CHUNK_TYPE:", "Score:", "Content:", "Why it matters:", "Relevant excerpt:")):
                continue
            if stripped.startswith("#"):
                stripped = stripped.lstrip("#").strip()
            if stripped.startswith(("-", "*")):
                stripped = stripped.lstrip("-* ").strip()
            if stripped:
                readme_lines.append(stripped)

        if not readme_lines:
            return ""

        first_line = readme_lines[0]
        normalized = first_line.strip().rstrip(".")
        normalized = re.sub(r"(?i)\bqueueless\b", "QueueLess", normalized)
        normalized = re.sub(r"(?i)web-based queue management system built using django", "Django-based queue management system", normalized)
        normalized = re.sub(r"(?i)helps reduce waiting time in places like", "helps reduce waiting time in", normalized)
        normalized = re.sub(r"(?i)admin panel to manage", "an admin panel for management", normalized)

        if len(normalized.split()) < 6 and len(readme_lines) >= 2:
            features = ", ".join(dict.fromkeys(line.rstrip(".") for line in readme_lines[:3]))
            return f"Based on the README, the project emphasizes {features.lower()}"

        if normalized[0].islower():
            normalized = normalized[0].upper() + normalized[1:]

        if normalized.lower().startswith("queueless is"):
            return f"Based on the README, {normalized}"

        return f"Based on the README, it describes {normalized.lower()}"

    def _technologies_sentence(self, django_score: int, react_score: int, file_paths: list[str], confirmed: list[str], inferred: list[str]) -> str:
        parts: list[str] = []
        if django_score >= 5:
            parts.append("Django")
            parts.append("Python")
            parts.append("WSGI/ASGI support")
        if react_score >= 4:
            parts.append("React")
            parts.append("Vite")
            parts.append("TypeScript")
        elif any(path.lower().endswith((".tsx", ".ts", ".jsx", ".js")) for path in file_paths):
            parts.append("frontend TypeScript/JavaScript files")
        if any("service layer" in fact.lower() for fact in confirmed + inferred):
            parts.append("service-layer logic")

        if not parts:
            return "The project uses a mix of code and configuration files, but the dominant stack is not fully clear from the indexed files."

        unique_parts = []
        seen = set()
        for part in parts:
            if part.lower() in seen:
                continue
            seen.add(part.lower())
            unique_parts.append(part)

        if django_score >= 5:
            if react_score >= 4:
                return f"This looks like a full-stack project with Django on the backend and React/Vite on the frontend. It uses Python, TypeScript, and standard WSGI/ASGI Django project structure."
            return f"This looks like a Django-based backend web application. It uses Python, Django project structure, and WSGI/ASGI support."

        return f"The project appears to use {', '.join(unique_parts)}."

    def _concept_sentence(self, question: str, file_paths: list[str], context: str) -> str:
        q_lower = question.lower()
        concept_map = [
            ("migration", "Django migrations are versioned database schema changes. They let you evolve models over time and keep the database in sync with code changes. You create them with `python manage.py makemigrations` and apply them with `python manage.py migrate`."),
            ("wsgi", "WSGI is a standard Python interface between web servers and Python web apps. In Django, it is the synchronous entry point used to serve the application in production-style deployments."),
            ("asgi", "ASGI is the newer asynchronous interface for Python web apps. In Django, it supports async features and is used as the async application entry point."),
            ("django", "Django is a Python web framework for building database-backed web applications quickly. It provides project structure, routing, templates, and ORM-based data access."),
        ]

        concept_text = ""
        for needle, text in concept_map:
            if needle in q_lower:
                concept_text = text
                break

        if not concept_text:
            if q_lower.startswith("what is") or q_lower.startswith("what are") or q_lower.startswith("how does") or q_lower.startswith("explain"):
                concept_text = "This is a general programming concept, so the safest answer is to explain it in plain language first and then map it back to the repository if the relevant files are present."
            else:
                concept_text = "This looks like a general programming concept question, so I’ll explain the idea first and then connect it to the repository if there is supporting evidence."

        repo_context = []
        if "migration" in q_lower:
            migration_files = [path for path in file_paths if "migrations/" in path.lower() or path.lower().endswith("migrations/__init__.py")]
            if migration_files:
                repo_context.append(f"In this repo, the migrations live under {migration_files[0].rsplit('/', 1)[0]} and include the initial schema for the app.")
            if any(path.lower().endswith("models.py") for path in file_paths):
                repo_context.append("The migrations are tied to the app models, so model changes will typically produce new migration files.")
        elif "wsgi" in q_lower:
            if any(path.lower().endswith("wsgi.py") for path in file_paths):
                repo_context.append("This repo includes a Django wsgi.py file, which exposes the WSGI application object for deployment.")
        elif "asgi" in q_lower:
            if any(path.lower().endswith("asgi.py") for path in file_paths):
                repo_context.append("This repo includes a Django asgi.py file, which exposes the ASGI application object for async-capable deployment.")

        if repo_context:
            return f"{concept_text} {' '.join(repo_context)}"
        return concept_text

    def _has_minimum_structure(self, answer: str, intent: str) -> bool:
        if intent == "general":
            return len(answer) > 60
        lines = [ln for ln in answer.splitlines() if ln.strip()]
        if len(lines) < 3:
            return False
        if intent in {"setup", "architecture", "overview", "entrypoint"}:
            return sum(1 for ln in lines if ":" in ln[:40] or ln.startswith("- ") or ln[:2].isdigit()) >= 2
        return True

    def _fallback_answer(self, question: str, context: str) -> str:
        return self._answer_from_evidence(question, context)

    def format_answer(self, answer: str, context: str) -> str:
        text = (answer or "").strip()
        if not text:
            return text

        # Ensure a top-level heading for consistent markdown structure.
        if not re.search(r"(?m)^##\s+", text):
            text = f"## Answer\n\n{text}"

        # Normalize step formatting: 1. **Step Title**: Description
        def _step_repl(match: re.Match[str]) -> str:
            idx = match.group(1)
            title = re.sub(r"\s+", " ", match.group(2).strip()).rstrip(".:")
            desc = match.group(3).strip()
            return f"{idx}. **{title}**: {desc}"

        text = re.sub(
            r"(?m)^(\d+)\.\s*(?!\*\*)([^:\n]{2,80})\s*[:\-]\s*(.+)$",
            _step_repl,
            text,
        )

        # Add blank lines around headings for readability.
        text = re.sub(r"\n{0,1}(##\s+[^\n]+)", r"\n\n\1", text)
        text = re.sub(r"\n{0,1}(###\s+[^\n]+)", r"\n\n\1", text)

        # Wrap obvious standalone shell command lines in fenced bash blocks.
        if "```" not in text:
            lines = text.splitlines()
            wrapped: list[str] = []
            in_block = False
            for line in lines:
                stripped = line.strip()
                is_cmd = bool(
                    re.match(r"^(?:\$\s*)?(pip|python|uvicorn|npm|yarn|git|cd|curl|ls|mkdir|cp|mv)\b.*$", stripped)
                )
                if is_cmd:
                    if not in_block:
                        wrapped.append("```bash")
                        in_block = True
                    wrapped.append(stripped.lstrip("$ "))
                else:
                    if in_block:
                        wrapped.append("```")
                        in_block = False
                    wrapped.append(line)
            if in_block:
                wrapped.append("```")
            text = "\n".join(wrapped)

        # Remove stray markdown artifact-only lines.
        cleaned_lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped in {"**", "###", "####", "##"}:
                continue
            cleaned_lines.append(line)
        text = "\n".join(cleaned_lines).strip()

        # Append clean file references section if absent.
        if "**Files Referenced:**" not in text:
            file_paths = self._extract_file_paths(context)
            if file_paths:
                refs = "\n".join([f"- `{p}`" for p in file_paths[:5]])
                text = f"{text}\n\n**Files Referenced:**\n{refs}"

        # Final spacing normalization.
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text

    def answer_with_context(
        self,
        question: str,
        context: str,
        project_id: int | None = None,
        max_new_tokens: int | None = None,
    ) -> str:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
             {"role": "user", "content": build_user_prompt(question, context)},
        ]
        
        user_prompt = messages[1]["content"]
        logger.debug(f"Question type from prompt: {user_prompt[:200] if len(user_prompt) > 200 else user_prompt}")
        
        try:
            answer = self.generate(messages, max_new_tokens=max_new_tokens, project_id=project_id)
            logger.debug(f"LLM generated ({len(answer)} chars): {answer[:300]}")
            sanitized = self._sanitize_answer(answer)
            sanitized = self._dedupe_lines(sanitized)
            sanitized = self._remove_weak_opening(sanitized)
            sanitized = self._strip_template_labels(sanitized)
            sanitized = re.sub(r"\n{3,}", "\n\n", sanitized).strip()
            intent = detect_question_type(question)
            if self._looks_low_quality(sanitized):
                fallback = self._fallback_answer(question, context)
                return self.format_answer(fallback, context)
            if not self._has_minimum_structure(sanitized, intent):
                fallback = self._fallback_answer(question, context)
                return self.format_answer(fallback, context)
            if intent == "overview" and len(sanitized) < 80:
                fallback = self._fallback_answer(question, context)
                return self.format_answer(fallback, context)
            return self.format_answer(sanitized, context)
        finally:
            # Chat path cleanup to reduce long-lived GPU memory fragmentation.
            self._cleanup_after_generate()


qwen_service = QwenService()
