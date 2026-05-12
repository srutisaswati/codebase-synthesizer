import logging

from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.db import db
from app.core.models import ChatRequest, ChatResponse
from app.llm.prompts import detect_question_type
from app.llm.qwen_service import QwenOOMError, qwen_service
from app.retrieval.retrieval_service import retrieval_service

router = APIRouter(prefix="/projects", tags=["chat"])
logger = logging.getLogger(__name__)


def _estimate_tokens(text: str) -> int:
    # Fast approximation suitable for budgeting before tokenization.
    return max(1, len(text) // 4)


def _chat_limits() -> dict[str, int]:
    if settings.llm_low_memory:
        return {
            "top_k": settings.llm_low_memory_retrieval_top_k,
            "max_chunks": settings.llm_low_memory_context_max_chunks,
            "max_chars": settings.llm_low_memory_context_max_chars,
            "prompt_budget": settings.llm_low_memory_prompt_token_budget,
            "max_new_tokens": settings.llm_low_memory_max_new_tokens,
        }
    return {
        "top_k": settings.chat_retrieval_top_k,
        "max_chunks": settings.chat_context_max_chunks,
        "max_chars": settings.chat_context_max_chars,
        "prompt_budget": settings.chat_prompt_token_budget,
        "max_new_tokens": settings.chat_max_new_tokens,
    }


def _build_budgeted_context(question: str, rows: list[dict], limits: dict[str, int]) -> tuple[str, list[dict], int, int]:
    selected = rows[: max(1, limits["max_chunks"])]
    context = retrieval_service.build_context(selected, question=question)
    if len(context) > limits["max_chars"]:
        context = context[: limits["max_chars"]]
    est_tokens = _estimate_tokens(context)

    # Keep trimming chunks until we fit prompt budget.
    while selected and est_tokens > limits["prompt_budget"] and len(selected) > 1:
        selected = selected[:-1]
        context = retrieval_service.build_context(selected, question=question)
        if len(context) > limits["max_chars"]:
            context = context[: limits["max_chars"]]
        est_tokens = _estimate_tokens(context)

    return context, selected, len(context), est_tokens


def _citation_intent_boost(file_path: str, intent: str) -> float:
    lower = file_path.lower()

    if intent == "setup":
        if any(p in lower for p in ["readme", "package.json", "requirements.txt", "pyproject.toml", "dockerfile", "docker-compose", "makefile", "vite.config", "main.py", "app.py", "manage.py", "settings.py", "urls.py", "wsgi.py", "asgi.py", "server.js"]):
            return 0.35
    elif intent == "architecture":
        if any(p in lower for p in ["package.json", "vite.config", "index.html", "main.py", "app.py", "manage.py", "settings.py", "urls.py", "wsgi.py", "asgi.py", "server.js", "api/", "routes"]):
            return 0.3
    elif intent == "entrypoint":
        if any(p in lower for p in ["main.py", "app.py", "server.py", "server.js", "manage.py", "settings.py", "urls.py", "wsgi.py", "asgi.py", "main.tsx", "index.html"]):
            return 0.35
    elif intent == "overview":
        if any(p in lower for p in ["readme", "package.json", "requirements.txt", "pyproject.toml", "manage.py", "settings.py", "urls.py", "wsgi.py", "asgi.py", "main.py", "src/app.tsx", "src/main.tsx"]):
            return 0.28

    return 0.0


def _build_citations(rows: list[dict], answer: str, question: str) -> list[dict]:
    intent = detect_question_type(question)
    answer_lower = answer.lower()

    ranked = []
    for row in rows:
        file_path = row["file_path"]
        score = float(row.get("rerank_score", row.get("score", 0.0)))

        # Prefer citations that are actually reflected in the generated answer.
        if file_path.lower() in answer_lower:
            score += 0.25
        score += _citation_intent_boost(file_path, intent)

        ranked.append((score, row))

    ranked.sort(key=lambda x: x[0], reverse=True)

    seen_files = set()
    citations = []
    for _score, row in ranked:
        file_path = row["file_path"]
        if file_path in seen_files:
            continue
        seen_files.add(file_path)
        citations.append(
            {
                "chunk_id": row["id"],
                "file_path": file_path,
                "start_line": row["start_line"],
                "end_line": row["end_line"],
                "symbol_name": row.get("symbol_name"),
                "score": float(row.get("rerank_score", row.get("score", 0.0))),
            }
        )
        if len(citations) >= 5:
            break

    return citations


@router.post("/{project_id}/chat", response_model=ChatResponse)
def chat(project_id: int, payload: ChatRequest):
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="project not found")
    if project["status"] != "indexed":
        raise HTTPException(status_code=400, detail="project is not indexed")

    limits = _chat_limits()
    requested_top_k = payload.top_k if payload.top_k is not None else limits["top_k"]
    rows = retrieval_service.retrieve(
        project_id=project_id,
        question=payload.question,
        top_k=requested_top_k,
        language=payload.language,
        file_path=payload.file_path,
        symbol_name=payload.symbol_name,
    )
    if not rows:
        return {"project_id": project_id, "answer": "No relevant context found.", "citations": []}

    context, budgeted_rows, context_chars, est_prompt_tokens = _build_budgeted_context(payload.question, rows, limits)
    logger.info(
        "chat request diagnostics",
        extra={
            "event": "chat_request_diagnostics",
            "project_id": project_id,
            "details": {
                "model": qwen_service._effective_model_id(),
                "retrieval_chunk_count": len(rows),
                "budgeted_chunk_count": len(budgeted_rows),
                "context_chars": context_chars,
                "prompt_token_estimate": est_prompt_tokens,
                "generation_token_cap": limits["max_new_tokens"],
                "low_memory": settings.llm_low_memory,
            },
        },
    )

    try:
        answer = qwen_service.answer_with_context(
            payload.question,
            context,
            project_id=project_id,
            max_new_tokens=limits["max_new_tokens"],
        )
    except QwenOOMError as exc:
        retry_limits = {
            **limits,
            "max_chunks": 1,
            "max_chars": min(1800, limits["max_chars"]),
            "prompt_budget": min(320, limits["prompt_budget"]),
            "max_new_tokens": min(64, limits["max_new_tokens"]),
        }
        retry_context, retry_rows, retry_chars, retry_prompt_est = _build_budgeted_context(
            payload.question,
            rows,
            retry_limits,
        )
        logger.warning(
            "retrying chat after oom with reduced context",
            extra={
                "event": "chat_retry_after_oom",
                "project_id": project_id,
                "details": {
                    "retry_chunk_count": len(retry_rows),
                    "retry_context_chars": retry_chars,
                    "retry_prompt_token_estimate": retry_prompt_est,
                    "retry_generation_token_cap": retry_limits["max_new_tokens"],
                },
            },
        )
        try:
            answer = qwen_service.answer_with_context(
                payload.question,
                retry_context,
                project_id=project_id,
                max_new_tokens=retry_limits["max_new_tokens"],
            )
            budgeted_rows = retry_rows
        except QwenOOMError as retry_exc:
            logger.error(
                "chat failed after oom retry",
                extra={
                    "event": "chat_oom_final",
                    "project_id": project_id,
                    "details": {
                        "model": qwen_service._effective_model_id(),
                        "low_memory": settings.llm_low_memory,
                    },
                },
            )
            raise HTTPException(
                status_code=503,
                detail=(
                    "LLM ran out of memory. Retry with a shorter question, enable LLM_LOW_MEMORY=true, "
                    "or switch to a smaller model such as Qwen2.5-Coder-3B-Instruct or Qwen2.5-Coder-1.5B-Instruct."
                ),
            ) from retry_exc

    logger.info(
        "chat completion diagnostics",
        extra={
            "event": "chat_completion_diagnostics",
            "project_id": project_id,
            "details": {
                "model": qwen_service._effective_model_id(),
                "model_reused": not qwen_service.last_load_was_fresh,
                "retrieval_chunk_count": len(rows),
                "prompt_token_estimate": est_prompt_tokens,
                "generation_token_cap": limits["max_new_tokens"],
                "low_memory": settings.llm_low_memory,
            },
        },
    )

    citations = _build_citations(budgeted_rows, answer, payload.question)

    return {"project_id": project_id, "answer": answer, "citations": citations}
