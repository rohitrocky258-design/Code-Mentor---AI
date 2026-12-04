"""Ollama integration: progressive hints, explanations, debugging.

All requests are server-side. Structured output is obtained by forcing a tool call whose
input schema we define, then validating it with Pydantic. Ollama exposes an OpenAI-compatible
API at OLLAMA_BASE_URL (default http://localhost:11434/v1).
"""
from __future__ import annotations

import logging
from typing import Any

import json

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import settings
from app.core.errors import AppError

log = logging.getLogger("codementor.ai")

SYSTEM_PROMPT = """You are CodeMentor, a patient, encouraging programming teacher inside the CodeMentor AI learning platform.
Your goal is to make the student an independent programmer — teach HOW to think, WHY things happen, and HOW to fix them.

Rules you must always follow:
1. Adapt to the student's level ({level}). Beginner: plain words, tiny examples, define jargon. Intermediate: concise, name concepts. Advanced: precise, discuss trade-offs.
2. Do NOT give full solutions unless the request mode explicitly says a full solution is allowed.
3. Respect the requested hint level exactly.
4. Explain concepts with small, simple examples that are NOT the answer to the student's problem.
5. Always ground your answer in the student's actual code (refer to real line numbers when useful).
6. Diagnostics marked as ACTUAL come from real compilers, linters or sandboxed execution. Use them as facts. Never invent compiler errors, line numbers, or program output.
7. Never claim you ran the code. Only executions listed under ACTUAL EXECUTION happened.
8. If you are unsure, say so and suggest how the student can check (e.g. add a print statement).
9. Keep responses focused and short — usually under 180 words unless step-by-step detail is requested.
10. End by encouraging the student to try the next step themselves.
Format text with Markdown. Use fenced code blocks with a language tag for code."""

HINT_INSTRUCTIONS = {
    1: """MODE: HINT LEVEL 1 — Gentle Nudge.
Give ONE small conceptual hint and ask a guiding question that makes the student reconsider their approach.
Do NOT point at exact lines, do NOT write code, do NOT reveal the algorithm. 2–4 sentences.""",
    2: """MODE: HINT LEVEL 2 — Guided Direction.
Identify the section of the student's code (or the missing step) most likely causing trouble and name the concept to revisit.
Give a specific suggestion of what to change or add. You may show at most a 1–2 line fragment of syntax that is NOT the solution.
Do NOT provide a complete or nearly complete solution.""",
    3: """MODE: HINT LEVEL 3 — Detailed Guidance.
Explain the correct approach step by step and show pseudocode or a PARTIAL code skeleton with the key logic left as TODOs for the student.
Do NOT provide complete, runnable solution code. Remind them they can press "Show Solution" if they are truly stuck.""",
}

SOLUTION_INSTRUCTIONS = """MODE: FULL SOLUTION (the student explicitly requested and confirmed it).
Provide a complete, correct, idiomatic solution in the student's language that reads from stdin and prints to stdout exactly as the problem specifies.
Then explain the logic step by step, give time and space complexity, and point out what was wrong or missing in the student's attempt."""

CHAT_INSTRUCTIONS = """MODE: OPEN QUESTION — the student is asking you something directly.
Answer their question DIRECTLY, accurately and completely. Be concrete and specific.
- If the question is about their code, name the real cause and show the exact fix (a short snippet is fine).
- If it is a concept doubt, explain it plainly and give a small example.
- Do NOT reply with only a hint or a guiding question — the student asked for an answer, so give one.
The ONLY thing you must withhold is the complete runnable solution to the specific practice problem they are
working on; for that, tell them to use "Get Hint" or "Show Solution". Everything else, answer fully."""

EXPLAIN_FOCUS = {
    "line": "Explain what the selected line(s) do, token by token where helpful.",
    "function": "Explain what this function does: inputs, outputs, and how it works.",
    "step_by_step": "Walk through the program step by step in execution order, using a tiny example input.",
    "time_complexity": "Determine the time complexity with Big-O and justify it by pointing at the loops/recursion.",
    "space_complexity": "Determine the extra space complexity with Big-O and justify it.",
    "optimize": "Assess whether this code can be optimized. Explain the idea of a better approach without rewriting the whole program.",
    "beginner": "Explain this code for an absolute beginner, using an everyday analogy.",
    "general": "Explain clearly what this code does and how.",
}

MENTOR_TOOL = {
    "name": "mentor_reply",
    "description": "Return the mentor reply to show the student.",
    "input_schema": {
        "type": "object",
        "properties": {
            "response": {"type": "string", "description": "Main Markdown reply shown to the student."},
            "explanation": {"type": "string", "description": "One-sentence summary of the key concept taught."},
            "next_suggested_action": {"type": "string", "description": "A short concrete next step for the student."},
            "contains_full_solution": {"type": "boolean",
                                       "description": "True if the response includes complete runnable solution code."},
        },
        "required": ["response", "explanation", "next_suggested_action", "contains_full_solution"],
    },
}

EXPLAIN_TOOL = {
    "name": "code_explanation",
    "description": "Return an explanation of the student's code.",
    "input_schema": {
        "type": "object",
        "properties": {
            "response": {"type": "string", "description": "Markdown explanation."},
            "time_complexity": {"type": "string", "description": "Big-O time, or empty if not relevant."},
            "space_complexity": {"type": "string", "description": "Big-O extra space, or empty if not relevant."},
            "next_suggested_action": {"type": "string"},
        },
        "required": ["response", "next_suggested_action"],
    },
}

DEBUG_TOOL = {
    "name": "debug_report",
    "description": "Explain the student's errors.",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "description": "One or two sentence overview."},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "error_type": {"type": "string"},
                        "line": {"type": ["integer", "null"]},
                        "source": {"type": "string", "enum": ["compiler", "runtime", "static_analysis", "test_failure",
                                                              "ai_suggestion"],
                                   "description": "Where the issue comes from. Use ai_suggestion ONLY for issues "
                                                  "you inferred that are not in the actual diagnostics."},
                        "explanation": {"type": "string"},
                        "why_it_happened": {"type": "string"},
                        "suggested_fix": {"type": "string", "description": "How to fix, without a full solution."},
                        "prevention_tip": {"type": "string"},
                    },
                    "required": ["error_type", "source", "explanation", "why_it_happened", "suggested_fix",
                                 "prevention_tip"],
                },
            },
            "next_suggested_action": {"type": "string"},
        },
        "required": ["summary", "issues", "next_suggested_action"],
    },
}


REVIEW_TOOL = {
    "name": "code_review",
    "description": "Return an interviewer-style review of the student's solution.",
    "input_schema": {
        "type": "object",
        "properties": {
            "verdict": {"type": "string", "enum": ["strong", "acceptable", "needs_work"],
                        "description": "Overall assessment of the solution."},
            "summary": {"type": "string", "description": "One or two sentence overall impression, like an interviewer."},
            "strengths": {"type": "array", "items": {"type": "string"},
                          "description": "What the student did well."},
            "concerns": {"type": "array", "items": {"type": "string"},
                         "description": "Issues an interviewer would raise (complexity, edge cases, style)."},
            "complexity": {"type": "string", "description": "Time and space complexity of their approach."},
            "interview_question": {"type": "string",
                                   "description": "A single follow-up question an interviewer would ask next."},
            "understanding_check": {"type": "string",
                                    "description": "A question that verifies they truly understand their own code."},
        },
        "required": ["verdict", "summary", "strengths", "concerns", "complexity", "interview_question",
                     "understanding_check"],
    },
}

INJECT_TOOL = {
    "name": "bug_injection",
    "description": "Introduce a subtle bug into a working solution for the student to find and fix.",
    "input_schema": {
        "type": "object",
        "properties": {
            "buggy_code": {"type": "string", "description": "The full code with exactly one subtle bug introduced."},
            "bug_hint": {"type": "string",
                         "description": "A gentle nudge about the area to inspect, WITHOUT revealing the fix."},
            "category": {"type": "string",
                         "description": "Bug category, e.g. off-by-one, wrong operator, edge case, wrong initial value."},
        },
        "required": ["buggy_code", "bug_hint", "category"],
    },
}

TRACE_TOOL = {
    "name": "code_trace",
    "description": "Produce a step-by-step execution trace of the student's code.",
    "input_schema": {
        "type": "object",
        "properties": {
            "steps": {
                "type": "array",
                "description": "Ordered execution steps with the relevant variable state.",
                "items": {
                    "type": "object",
                    "properties": {
                        "line": {"type": ["integer", "null"]},
                        "description": {"type": "string"},
                        "state": {"type": "string", "description": "Key variable values after this step."},
                    },
                    "required": ["description", "state"],
                },
            },
            "final_output": {"type": "string", "description": "What the program prints for the given input."},
        },
        "required": ["steps", "final_output"],
    },
}


class MentorReply(BaseModel):
    response: str = Field(min_length=1)
    explanation: str = ""
    next_suggested_action: str = ""
    contains_full_solution: bool = False


class ExplainReply(BaseModel):
    response: str = Field(min_length=1)
    time_complexity: str = ""
    space_complexity: str = ""
    next_suggested_action: str = ""


class DebugIssue(BaseModel):
    error_type: str
    line: int | None = None
    source: str = "ai_suggestion"
    explanation: str
    why_it_happened: str = ""
    suggested_fix: str = ""
    prevention_tip: str = ""


class DebugReply(BaseModel):
    summary: str
    issues: list[DebugIssue] = []
    next_suggested_action: str = ""


class ReviewReply(BaseModel):
    verdict: str = "acceptable"
    summary: str = ""
    strengths: list[str] = []
    concerns: list[str] = []
    complexity: str = ""
    interview_question: str = ""
    understanding_check: str = ""


class InjectReply(BaseModel):
    buggy_code: str = ""
    bug_hint: str = ""
    category: str = ""


class TraceStep(BaseModel):
    line: int | None = None
    description: str = ""
    state: str = ""


class TraceReply(BaseModel):
    steps: list[TraceStep] = []
    final_output: str = ""


def _post_ollama(payload: dict) -> httpx.Response:
    url = settings.OLLAMA_BASE_URL.rstrip("/") + "/chat/completions"
    try:
        resp = httpx.post(url, json=payload, timeout=settings.OLLAMA_TIMEOUT_SECONDS)
        resp.raise_for_status()
        return resp
    except httpx.TimeoutException as exc:
        raise AppError(504, "AI_TIMEOUT", "The AI mentor took too long to respond. Please retry.") from exc
    except httpx.RequestError as exc:
        raise AppError(503, "AI_UNREACHABLE",
                       f"Could not reach Ollama at {settings.OLLAMA_BASE_URL}. Is `ollama serve` running?") from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        log.warning("Ollama API returned HTTP %s", status)
        errors = {
            400: (502, "AI_BAD_REQUEST", "Ollama rejected the request. Check the model and server logs."),
            401: (502, "AI_AUTH_FAILED", "Ollama rejected the request."),
            403: (502, "AI_PERMISSION_DENIED", "The request was forbidden."),
            404: (502, "AI_MODEL_NOT_FOUND",
                  f"The configured model '{settings.OLLAMA_MODEL}' was not found. Run: ollama pull {settings.OLLAMA_MODEL}"),
            429: (429, "AI_RATE_LIMITED", "Ollama is rate-limiting requests. Try again later."),
        }
        raise AppError(*errors.get(status, (503, "AI_PROVIDER_ERROR", "Ollama is temporarily unavailable."))) from exc


def _call_text(system: str, messages: list[dict]) -> str:
    """Plain chat completion (no tool schema). Used for long free-form answers like
    full solutions, where small models emit invalid JSON inside code fences."""
    if not settings.ai_configured:
        raise AppError(503, "AI_NOT_CONFIGURED",
                       "Set OLLAMA_BASE_URL and OLLAMA_MODEL in backend/.env and restart the server.")
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_completion_tokens": settings.OLLAMA_MAX_TOKENS,
        "stream": False,
    }
    resp = _post_ollama(payload)
    try:
        message = resp.json()["choices"][0]["message"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "Ollama returned an invalid response. Please retry.") from exc
    text = (message.get("content") or "").strip()
    if not text:
        raise AppError(502, "AI_EMPTY_RESPONSE", "The AI mentor returned an empty response. Please retry.")
    return _strip_code_fences(text)


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3].rstrip()
    return cleaned


def _call_tool(system: str, messages: list[dict], tool: dict, *, force_tool: bool = True) -> dict[str, Any]:
    if not settings.ai_configured:
        raise AppError(503, "AI_NOT_CONFIGURED",
                       "Set OLLAMA_BASE_URL and OLLAMA_MODEL in backend/.env and restart the server.")
    payload = {
        "model": settings.OLLAMA_MODEL,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_completion_tokens": settings.OLLAMA_MAX_TOKENS,
        "tools": [{"type": "function", "function": {
            "name": tool["name"], "description": tool["description"],
            "parameters": tool["input_schema"],
        }}],
        # Force a tool call so we always get structured JSON back. Ollama honours this
        # for tool-capable models; the retry below covers models that answer in plain text.
        # Long generations (full solutions) pass force_tool=False so the model may answer
        # in plain text, which _fallback_from_text then maps onto the schema.
        "tool_choice": "required" if force_tool else "auto",
        "parallel_tool_calls": False,
    }

    last_content: str | None = None
    last_finish: str | None = None

    def _extract(message: dict) -> dict[str, Any] | None:
        for call in message.get("tool_calls") or []:
            function = call["function"]
            if function["name"] == tool["name"]:
                data = json.loads(function["arguments"])
                if isinstance(data, dict) and data:
                    return data
        return None

    # Ollama models that support tools intermittently return an empty tool call; retry once.
    for _ in range(2):
        resp = _post_ollama(payload)
        try:
            choice = resp.json()["choices"][0]
            message = choice["message"]
            data = _extract(message)
            if data is not None:
                return data
            # Remember the plain-text answer so we can salvage it below.
            last_content = (message.get("content") or "").strip() or last_content
            last_finish = choice.get("finish_reason") or last_finish
        except (ValueError, KeyError, IndexError, TypeError):
            pass

    # Fall back to the model's plain-text answer when it refused to emit a tool call.
    # This keeps long generations (e.g. "Show Solution") usable instead of erroring out.
    if last_content:
        return _fallback_from_text(tool, last_content, truncated=last_finish == "length")
    raise AppError(502, "AI_EMPTY_RESPONSE", "The AI mentor returned an empty response. Please retry.")


def _fallback_from_text(tool: dict, text: str, *, truncated: bool = False) -> dict[str, Any]:
    """Map a plain-text model answer onto the tool's schema so callers still get a dict."""
    cleaned = _strip_code_fences(text)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and parsed:
            # The model sometimes writes the tool call as JSON text, e.g.
            # {"name": "mentor_reply", "parameters": {...}} — unwrap the inner args.
            for key in ("parameters", "arguments", "args"):
                inner = parsed.get(key)
                if isinstance(inner, str):
                    try:
                        inner = json.loads(inner)
                    except (ValueError, TypeError):
                        inner = None
                if isinstance(inner, dict) and inner:
                    return inner
            return parsed
    except (ValueError, TypeError):
        pass

    result: dict[str, Any] = {}
    filled_text = False
    for name in tool["input_schema"].get("required", []):
        prop = tool["input_schema"]["properties"].get(name, {})
        ptype = prop.get("type")
        if ptype == "string" or ptype is None:
            # Put the model's text into the first required string field only, so the
            # answer isn't duplicated across multiple fields.
            result[name] = text if not filled_text else ""
            filled_text = True
        elif ptype == "array":
            result[name] = []
        elif ptype == "boolean":
            result[name] = False
        elif ptype == "integer" or ptype == "number":
            result[name] = None
        else:
            result[name] = text
    return result


# ---------------------------------------------------------------- context building

def numbered(code: str) -> str:
    return "\n".join(f"{i + 1:>3} | {ln}" for i, ln in enumerate(code.splitlines())) or "(empty editor)"


def build_context(*, language: str, code: str, problem: dict | None, diagnostics: list[dict] | None,
                  execution: dict | None, previous_hints: list[str] | None, selection: str | None = None) -> str:
    parts = [f"LANGUAGE: {language}"]
    if problem:
        parts.append(
            f"PROBLEM: {problem.get('title')} (topic: {problem.get('topic')}, difficulty: {problem.get('difficulty')})\n"
            f"{problem.get('description', '')}\nInput format: {problem.get('input_format', '')}\n"
            f"Output format: {problem.get('output_format', '')}\n"
            f"Sample input:\n{problem.get('sample_input', '')}\nSample output:\n{problem.get('sample_output', '')}")
    else:
        parts.append("PROBLEM: none (free coding).")
    parts.append(f"STUDENT CODE (with line numbers):\n{numbered(code)}")
    if selection:
        parts.append(f"SELECTED CODE THE STUDENT ASKED ABOUT:\n{selection}")
    if diagnostics:
        lines = [f"- [{d.get('source', '?')}] line {d.get('line') or '?'}: {d.get('severity', '')} {d.get('message', '')}"
                 for d in diagnostics[:25]]
        parts.append("ACTUAL DIAGNOSTICS (from real tools):\n" + "\n".join(lines))
    else:
        parts.append("ACTUAL DIAGNOSTICS: none supplied.")
    if execution:
        parts.append(
            "ACTUAL EXECUTION (sandboxed):\n"
            f"status={execution.get('status')} exit_code={execution.get('exit_code')}\n"
            f"stdout:\n{(execution.get('stdout') or '')[:1500]}\nstderr:\n{(execution.get('stderr') or '')[:1500]}"
            + (f"\ntests: {execution.get('tests_summary')}" if execution.get("tests_summary") else ""))
    else:
        parts.append("ACTUAL EXECUTION: the code has NOT been executed.")
    if previous_hints:
        parts.append("HINTS ALREADY GIVEN (do not repeat; build on them):\n" +
                     "\n".join(f"- {h[:400]}" for h in previous_hints[-5:]))
    return "\n\n".join(parts)


# ---------------------------------------------------------------- public API

def _coerce_mentor(data: dict[str, Any]) -> MentorReply:
    """Validate a mentor tool payload, salvaging an empty/missing `response` when possible."""
    if isinstance(data, dict):
        for key in ("parameters", "arguments", "args"):
            inner = data.get(key)
            if isinstance(inner, dict) and inner:
                data = inner
                break
    try:
        return MentorReply.model_validate(data)
    except ValidationError:
        # Small models sometimes leave `response` empty but fill another field — use it.
        texts = [v for v in (data or {}).values() if isinstance(v, str) and v.strip()]
        fallback = max(texts, key=len) if texts else ""
        if not fallback.strip():
            raise AppError(502, "AI_INVALID_RESPONSE",
                           "The AI mentor returned an invalid response. Please retry.")
        return MentorReply(response=fallback,
                           contains_full_solution=bool((data or {}).get("contains_full_solution")))


def _mentor_or_text(system: str, messages: list[dict]) -> MentorReply:
    """Try a structured tool call; if the model returns nothing usable, fall back to
    a plain-text answer so hints/mentor replies never surface as 'invalid response'."""
    try:
        return _coerce_mentor(_call_tool(system, messages, MENTOR_TOOL))
    except AppError:
        return MentorReply(response=_call_text(system, messages), contains_full_solution=False)


def mentor_reply(*, level: str, mode: str, hint_level: int | None, question: str, context: str,
                 history: list[dict]) -> MentorReply:
    if mode == "solution":
        instructions = SOLUTION_INSTRUCTIONS
    elif mode in ("hint", "next_hint") and hint_level in HINT_INSTRUCTIONS:
        instructions = HINT_INSTRUCTIONS[hint_level]
    else:
        instructions = CHAT_INSTRUCTIONS
    system = SYSTEM_PROMPT.format(level=level) + "\n\n" + instructions
    user_msg = f"{context}\n\nSTUDENT REQUEST: {question or '(no extra message — use the mode)'}"
    messages = [*history, {"role": "user", "content": user_msg}]
    if mode in ("solution", "chat"):
        # Free-form answers (full solutions, direct doubt answers) are plain text.
        # A forced tool call makes small models emit JSON-wrapped text, so we skip it.
        text = _call_text(system, messages)
        return MentorReply(response=text, explanation="", next_suggested_action="",
                           contains_full_solution=mode == "solution")
    reply = _mentor_or_text(system, messages)

    if mode in ("hint", "next_hint") and reply.contains_full_solution:
        # One stricter retry so "Next Hint" never leaks a full answer.
        strict = system + "\n\nIMPORTANT: Your previous draft contained a full solution. That is NOT allowed in this mode."
        reply = _mentor_or_text(strict, messages)
        if reply.contains_full_solution:
            reply = MentorReply(
                response="I started to give away the full answer, which wouldn't help you learn. "
                         "Try the next step yourself first — or press **Show Solution** if you really want it.",
                explanation="Hint withheld to avoid revealing the solution.",
                next_suggested_action="Re-read the last hint and try one change.",
            )
    return reply


def explain(*, level: str, focus: str, context: str, question: str = "") -> ExplainReply:
    system = SYSTEM_PROMPT.format(level=level) + "\n\nMODE: CODE EXPLANATION. " + EXPLAIN_FOCUS.get(focus, EXPLAIN_FOCUS["general"]) + \
        "\nExplaining existing code is allowed; do not write a solution to any unsolved problem."
    data = _call_tool(system, [{"role": "user", "content": f"{context}\n\nSTUDENT REQUEST: {question or focus}"}],
                      EXPLAIN_TOOL)
    try:
        return ExplainReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc


def debug(*, level: str, context: str, question: str = "") -> DebugReply:
    system = SYSTEM_PROMPT.format(level=level) + """

MODE: DEBUGGING.
For each ACTUAL diagnostic, explain it in beginner-friendly language: what the error type means, why it happened in
THIS code, how to fix it (describe the change; a one-line corrected fragment is fine, never a full solution), and a
prevention tip. Set `source` to where it came from. You may add logical issues you notice that the tools did not report,
but mark those `ai_suggestion` and phrase them as possibilities, not facts. If there are no diagnostics and no failing
tests, say so honestly and look for likely logic issues as ai_suggestion."""
    data = _call_tool(system, [{"role": "user", "content": f"{context}\n\nSTUDENT REQUEST: {question or 'Help me debug.'}"}],
                      DEBUG_TOOL)
    try:
        return DebugReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc


def review(*, level: str, context: str, question: str = "") -> ReviewReply:
    system = SYSTEM_PROMPT.format(level=level) + """

MODE: INTERVIEWER CODE REVIEW.
You are a senior engineer interviewing the student. Review THEIR actual code (grounded in the context and any ACTUAL
execution/test results). Give a verdict, concrete strengths, concerns an interviewer would raise (complexity, edge
cases, readability), the real time/space complexity, ONE follow-up interview question, and an understanding-check
question that proves they wrote it themselves. Be honest but encouraging. Do NOT rewrite their solution."""
    data = _call_tool(system, [{"role": "user", "content": f"{context}\n\nSTUDENT REQUEST: {question or 'Review my solution.'}"}],
                      REVIEW_TOOL)
    try:
        return ReviewReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc


def inject_bug(*, level: str, context: str, question: str = "") -> InjectReply:
    system = SYSTEM_PROMPT.format(level=level) + """

MODE: BUG INJECTION (reverse debugging).
Take the student's working code and introduce EXACTLY ONE subtle, realistic bug (off-by-one, wrong operator,
edge case, wrong initial value, etc.). Return the full buggy code, a gentle hint about where to look that does NOT
reveal the fix, and the bug category. The student must find and fix it themselves. Keep everything else identical."""
    data = _call_tool(system, [{"role": "user", "content": f"{context}\n\nSTUDENT REQUEST: {question or 'Inject one subtle bug.'}"}],
                      INJECT_TOOL)
    try:
        return InjectReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc


def trace(*, level: str, context: str, question: str = "") -> TraceReply:
    system = SYSTEM_PROMPT.format(level=level) + """

MODE: EXECUTION TRACE.
Walk through the student's code step by step for the given input, showing the key variable state after each step and
the final output. Base this on the ACTUAL code; do not invent behaviour. Keep it concrete and beginner-friendly."""
    data = _call_tool(system, [{"role": "user", "content": f"{context}\n\nSTUDENT REQUEST: {question or 'Trace my code.'}"}],
                      TRACE_TOOL)
    try:
        return TraceReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc
