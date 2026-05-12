from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

from app.llm.prompts import build_user_prompt, detect_question_type
from app.retrieval.retrieval_service import retrieval_service

PROJECT_ID = 3
URL = "http://localhost:8000/projects/3/chat"

QUESTIONS = [
    "how to run the code",
    "is the code base only of frontend or backend as well",
    "give me a brief of the project",
    "where is the entry point",
    "what technologies does this project use",
]


def call_chat(question: str) -> dict:
    payload = json.dumps({"question": question}).encode("utf-8")
    req = urllib.request.Request(
        URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.loads(resp.read().decode("utf-8"))


def prompt_shape(prompt: str) -> dict:
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
    intent_line = next((ln for ln in lines if ln.startswith("Intent:")), "Intent: unknown")
    section_lines = [ln for ln in lines if re.match(r"^\d+\.\s", ln)]
    return {
        "intent_line": intent_line,
        "sections": section_lines[:6],
    }


def main() -> None:
    report = []
    for q in QUESTIONS:
        rows = retrieval_service.retrieve(project_id=PROJECT_ID, question=q, top_k=8)
        context = retrieval_service.build_context(rows, question=q)
        prompt = build_user_prompt(q, context)
        response = call_chat(q)

        report.append(
            {
                "question": q,
                "detected_intent": detect_question_type(q),
                "top_retrieved_files": [
                    {
                        "file_path": r["file_path"],
                        "score": round(float(r.get("score", 0.0)), 4),
                        "rerank_score": round(float(r.get("rerank_score", r.get("score", 0.0))), 4),
                    }
                    for r in rows[:6]
                ],
                "prompt_shape": prompt_shape(prompt),
                "answer": response.get("answer", ""),
                "citations": response.get("citations", []),
            }
        )

    out = Path("/tmp/answer_quality_eval.json")
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(str(out))


if __name__ == "__main__":
    main()
