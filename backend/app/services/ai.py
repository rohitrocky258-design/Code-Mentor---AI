"""Groq integration: progressive hints, explanations, debugging.

All requests are server-side. Structured output is obtained by forcing a tool call whose
input schema we define, then validating it with Pydantic.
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

CHAT_INSTRUCTIONS = """MODE: OPEN QUESTION.
Answer the student's question. If they are working on a practice problem, do NOT hand them its complete solution —
teach the idea and tell them they can use "Get Hint" or "Show Solution" for more."""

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


def _call_tool(system: str, messages: list[dict], tool: dict) -> dict[str, Any]:
    if not settings.ai_configured:
        raise AppError(503, "AI_NOT_CONFIGURED",
                       "Set GROQ_API_KEY in backend/.env and restart the server.")
    payload = {
        "model": settings.GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_completion_tokens": settings.GROQ_MAX_TOKENS,
        "tools": [{"type": "function", "function": {
            "name": tool["name"], "description": tool["description"],
            "parameters": tool["input_schema"],
        }}],
        "tool_choice": {"type": "function", "function": {"name": tool["name"]}},
        "parallel_tool_calls": False,
    }
    if settings.GROQ_MODEL in {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}:
        payload["reasoning_effort"] = "low"
    try:
        resp = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}"},
            json=payload, timeout=settings.GROQ_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
    except httpx.TimeoutException as exc:
        raise AppError(504, "AI_TIMEOUT", "The AI mentor took too long to respond. Please retry.") from exc
    except httpx.RequestError as exc:
        raise AppError(503, "AI_UNREACHABLE", "Could not reach Groq. Check the internet connection.") from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        log.warning("Groq API returned HTTP %s", status)
        errors = {
            400: (502, "AI_BAD_REQUEST", "Groq rejected the request. Check the model and server logs."),
            401: (502, "AI_AUTH_FAILED", "Groq rejected the API key. Check GROQ_API_KEY."),
            403: (502, "AI_PERMISSION_DENIED", "The API key does not have access to the configured model."),
            404: (502, "AI_MODEL_NOT_FOUND", "The configured model was not found. Check GROQ_MODEL."),
            429: (429, "AI_RATE_LIMITED", "Groq is rate-limiting requests. Try again later."),
        }
        raise AppError(*errors.get(status, (503, "AI_PROVIDER_ERROR", "Groq is temporarily unavailable."))) from exc

    try:
        message = resp.json()["choices"][0]["message"]
        for call in message.get("tool_calls") or []:
            function = call["function"]
            if function["name"] == tool["name"]:
                data = json.loads(function["arguments"])
                if isinstance(data, dict) and data:
                    return data
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "Groq returned an invalid response. Please retry.") from exc
    raise AppError(502, "AI_EMPTY_RESPONSE", "The AI mentor returned an empty response. Please retry.")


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
    data = _call_tool(system, messages, MENTOR_TOOL)
    try:
        reply = MentorReply.model_validate(data)
    except ValidationError as exc:
        raise AppError(502, "AI_INVALID_RESPONSE", "The AI mentor returned an invalid response. Please retry.") from exc

    if mode in ("hint", "next_hint") and reply.contains_full_solution:
        # One stricter retry so "Next Hint" never leaks a full answer.
        strict = system + "\n\nIMPORTANT: Your previous draft contained a full solution. That is NOT allowed in this mode."
        data = _call_tool(strict, messages, MENTOR_TOOL)
        reply = MentorReply.model_validate(data)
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
