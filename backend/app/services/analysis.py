"""Static analysis. Nothing here executes student code.

* Python: ast parse + pylint + flake8 (pure static tools) on the host.
* JavaScript: `node --check` (parse only) + ESLint when installed.
* C / C++ / Java: compiler diagnostics, run inside the Docker sandbox (compilers on the host could be
  abused via #include of host files, so they are only ever invoked in the sandbox).
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict

from app.services import sandbox
from app.services.sandbox import Diagnostic

PYLINT_DISABLE = "C0114,C0115,C0116,R0903,C0103,W0611"  # docstrings/naming noise for beginners

RULE_SUGGESTIONS = {
    "W0612": "Remove variables you never use — they make code harder to read.",
    "W0613": "A function parameter is never used. Do you need it?",
    "R1705": "You can drop the `else` after a `return`; it makes the code flatter.",
    "C0200": "Use `enumerate()` instead of `range(len(...))` when you need both index and value.",
    "W0622": "You are shadowing a built-in name (like `list`, `sum`, `max`). Pick a different name.",
    "R1714": "Combine repeated `==` comparisons using `in`, e.g. `x in (1, 2, 3)`.",
    "W0104": "A statement has no effect — did you forget to assign or print it?",
    "E0602": "A name is used before it is defined. Check spelling and definition order.",
    "E501": "Keep lines under ~100 characters so they are easier to read.",
    "W291": "Remove trailing whitespace at the end of lines.",
    "E225": "Put spaces around operators like `=`, `+`, `==` for readability.",
    "F841": "A local variable is assigned but never used.",
    "C0301": "Keep lines reasonably short for readability.",
}


def _write_temp(code: str, filename: str) -> str:
    d = tempfile.mkdtemp(prefix="cm-an-")
    path = os.path.join(d, filename)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(code)
    return path


def _python(code: str) -> tuple[list[Diagnostic], list[str], list[str]]:
    diags: list[Diagnostic] = []
    tools: list[str] = []
    notes: list[str] = []
    try:
        ast.parse(code)
        tools.append("python-ast")
    except SyntaxError as exc:
        diags.append(Diagnostic(exc.lineno, exc.offset, "error", f"SyntaxError: {exc.msg}", "syntax"))
        tools.append("python-ast")
        return diags, tools, notes  # linters add only noise on unparsable code

    path = _write_temp(code, "main.py")
    try:
        try:
            r = subprocess.run([sys.executable, "-m", "pylint", "--output-format=json", "--score=n",
                                "--persistent=n", f"--disable={PYLINT_DISABLE}", path],
                               capture_output=True, text=True, timeout=30, check=False)
            for item in json.loads(r.stdout or "[]"):
                sev = {"error": "error", "fatal": "error", "warning": "warning"}.get(item.get("type"), "info")
                diags.append(Diagnostic(item.get("line"), item.get("column"), sev,
                                        f"{item.get('message')} ({item.get('symbol')})", "pylint",
                                        item.get("message-id")))
            tools.append("pylint")
        except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
            notes.append("pylint could not run.")
        try:
            r = subprocess.run([sys.executable, "-m", "flake8", "--max-line-length=100", path],
                               capture_output=True, text=True, timeout=30, check=False)
            for line in r.stdout.splitlines():
                m = re.match(r"^.*?:(\d+):(\d+):\s*(\w+)\s+(.*)$", line)
                if m:
                    code_id = m.group(3)
                    sev = "error" if code_id.startswith(("E9", "F8")) else (
                        "warning" if code_id.startswith(("F", "W")) else "info")
                    diags.append(Diagnostic(int(m.group(1)), int(m.group(2)), sev, m.group(4), "flake8", code_id))
            tools.append("flake8")
        except (subprocess.TimeoutExpired, OSError):
            notes.append("flake8 could not run.")
    finally:
        shutil.rmtree(os.path.dirname(path), ignore_errors=True)
    return diags, tools, notes


def _javascript(code: str) -> tuple[list[Diagnostic], list[str], list[str]]:
    diags: list[Diagnostic] = []
    tools: list[str] = []
    notes: list[str] = []
    node = shutil.which("node")
    if node is None:
        notes.append("Node.js is not installed on the server, so JavaScript syntax checking is unavailable.")
        return diags, tools, notes
    path = _write_temp(code, "main.js")
    try:
        r = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=15, check=False)
        tools.append("node --check")
        if r.returncode != 0:
            m = re.search(r"main\.js:(\d+)", r.stderr)
            msg = next((ln for ln in r.stderr.splitlines() if "Error" in ln), r.stderr.strip()[:300])
            diags.append(Diagnostic(int(m.group(1)) if m else None, None, "error", msg.strip(), "syntax"))
        eslint = shutil.which("eslint")
        if eslint and r.returncode == 0:
            e = subprocess.run([eslint, "--no-config-lookup", "--format", "json", path],
                               capture_output=True, text=True, timeout=30, check=False)
            try:
                for f in json.loads(e.stdout or "[]"):
                    for msg in f.get("messages", []):
                        diags.append(Diagnostic(msg.get("line"), msg.get("column"),
                                                "error" if msg.get("severity") == 2 else "warning",
                                                msg.get("message", ""), "eslint", msg.get("ruleId")))
                tools.append("eslint")
            except json.JSONDecodeError:
                notes.append("ESLint output could not be parsed.")
        elif not eslint:
            notes.append("ESLint is not installed on the server; only syntax was checked.")
    except (subprocess.TimeoutExpired, OSError):
        notes.append("JavaScript syntax check could not run.")
    finally:
        shutil.rmtree(os.path.dirname(path), ignore_errors=True)
    return diags, tools, notes


def _compiled(language: str, code: str) -> tuple[list[Diagnostic], list[str], list[str]]:
    res = sandbox.compile_only(language, code)
    if res is None:
        ok, reason = sandbox.language_status(language)
        return [], [], [f"Compiler diagnostics unavailable: {reason}"]
    note = [] if res.status in ("success", sandbox.COMPILE_FAILED) else [res.message]
    return res.diagnostics, ["compiler (sandboxed)"], note


def analyze(language: str, code: str) -> dict:
    if language not in sandbox.LANGUAGES:
        raise ValueError(f"Unsupported language '{language}'.")
    if language == "python":
        diags, tools, notes = _python(code)
    elif language == "javascript":
        diags, tools, notes = _javascript(code)
    else:
        diags, tools, notes = _compiled(language, code)

    diags.sort(key=lambda d: (d.line or 0, d.column or 0))
    errors = [asdict(d) for d in diags if d.severity == "error"]
    warnings = [asdict(d) for d in diags if d.severity == "warning"]
    infos = [asdict(d) for d in diags if d.severity == "info"]
    suggestions = []
    for d in diags:
        tip = RULE_SUGGESTIONS.get(d.code or "")
        if tip and tip not in suggestions:
            suggestions.append(tip)
    return {
        "language": language,
        "errors": errors,
        "warnings": warnings,
        "info": infos,
        "suggestions": suggestions,
        "tools_used": tools,
        "notes": notes,
        "summary": f"{len(errors)} error(s), {len(warnings)} warning(s), {len(infos)} style note(s)",
    }
