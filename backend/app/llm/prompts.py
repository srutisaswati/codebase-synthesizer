SYSTEM_PROMPT = """You are Qwen, created by Alibaba Cloud.

Rules:
- Answer questions about software projects using only the provided context.
- Give concise, direct answers.
- Do not mention retrieval internals, chunking, or debug behavior.
- Do not answer with only a file list.
- If exact information is missing, state that clearly and infer cautiously from evidence.
- Keep wording professional and developer-focused.

Formatting rules:
- Use clean, structured markdown.
- Use ## headings for main sections and ### for sub-sections when useful.
- For steps, use numbered format: 1. **Step Title**: Description.
- Wrap shell commands in ```bash blocks.
- Wrap Python code in ```python blocks.
- Add blank lines between sections and paragraphs.
- End with a **Files Referenced:** section listing relevant file paths.

Output discipline:
- Follow the required section structure for the detected intent.
- Do not omit required sections.
- Keep each section short but informative.
"""


def detect_question_type(question: str) -> str:
    """Detect question intent with deterministic keyword rules."""
    q_lower = question.lower()

    if any(
        word in q_lower
        for word in [
            "set it up",
            "set up",
            "run",
            "start",
            "install",
            "setup",
            "installation",
            "configure",
            "build",
            "launch",
            "execute",
            "getting started",
            "initial setup",
            "requirements",
            "dependencies",
            "deploy",
            "docker",
            "how to set it up",
            "how do i set this up",
            "how to run it locally",
            "how do i run it locally",
        ]
    ):
        return "setup"

    if any(
        word in q_lower
        for word in [
            "frontend",
            "backend",
            "fullstack",
            "full stack",
            "api",
            "server",
            "client",
            "architecture",
            "framework",
            "stack",
        ]
    ):
        return "architecture"

    if any(
        word in q_lower
        for word in [
            "brief",
            "summary",
            "overview",
            "what does this project do",
            "what does",
            "purpose",
            "describe",
            "explain",
        ]
    ):
        return "overview"

    if any(
        word in q_lower
        for word in [
            "technologies",
            "tech stack",
            "technology",
            "technologies used",
            "built with",
        ]
    ):
        return "technologies"

    if any(
        phrase in q_lower
        for phrase in [
            "what is",
            "what are",
            "what does",
            "what does it mean",
            "how does",
            "how does it work",
            "explain",
            "concept",
            "meaning of",
        ]
    ):
        return "concept"

    if any(
        word in q_lower
        for word in [
            "entry point",
            "main file",
            "where does app start",
            "where does it start",
            "bootstrap",
            "initialization",
        ]
    ):
        return "entrypoint"

    return "general"


def build_user_prompt(question: str, context: str) -> str:
    """Build a strict, intent-shaped prompt for reproducible answers."""
    question_type = detect_question_type(question)

    base = f"""User question:
{question}

Repository evidence pack:
{context}

General answer requirements:
- First sentence must directly answer the user question.
- Keep answer concise and evidence-based.
- Mention concrete file paths only where useful as evidence.
- Do not output raw chunk metadata.
- Write in clean markdown with headings and clear spacing.
- Use numbered steps when giving procedure-style guidance.
- Do not echo README text verbatim unless it is the clearest way to summarize the project.
"""

    if question_type == "setup":
        return base + """
Intent: Run/Setup
Use a short sectioned markdown answer. If steps are needed, use numbered steps with bold step titles.
Include any important assumptions inline.
"""

    elif question_type == "architecture":
        return base + """
Intent: Frontend/Backend Classification
Answer in a short markdown section with 1 or 2 clear sentences.
State the classification first, then briefly explain what supports it and note any uncertainty inline.
"""

    elif question_type == "overview":
        return base + """
Intent: Project Summary
Write a short markdown summary with a heading and concise paragraph explaining what the project does and key technologies.
Synthesize the README and code structure instead of echoing lines back.
"""

    elif question_type == "technologies":
        return base + """
Intent: Technologies
Write a short markdown section naming the main stack and notable supporting technologies.
"""

    elif question_type == "concept":
        return base + """
Intent: Concept Explanation
Explain the programming concept clearly in plain language first.
Then, if relevant, connect it to the specific repository evidence and mention the repo files or commands naturally.
Avoid dumping raw code unless it is necessary to illustrate the concept. Use fenced code blocks when included.
"""

    elif question_type == "entrypoint":
        return base + """
Intent: Entrypoint
Answer in a short markdown section with 1 or 2 sentences.
Name the entrypoint and explain the startup flow naturally, mentioning files inline if helpful.
"""

    else:
        return base + """
Intent: General Repository Question
Answer naturally in markdown with concise structure.
Lead with the answer and keep any evidence inline instead of using headings.
"""
