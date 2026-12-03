"""Secure execution of untrusted student code inside throwaway Docker containers.

Security model
--------------
* Student code NEVER runs on the host. If Docker (or the language image) is not
  available we return status="unavailable" — there is no unsafe fallback.
* Containers run with: no network, non-root uid, memory/CPU/pids limits, read-only
  root filesystem, small tmpfs, all capabilities dropped, no-new-privileges,
  file-size/open-file ulimits, and a hard timeout. They are always removed.
* Language ids, images and docker arguments come only from server configuration;
  user input can only influence the source file contents and stdin.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

from app.core.config import settings

log = logging.getLogger("codementor.sandbox")


@dataclass(frozen=True)
class LanguageSpec:
    id: str
    label: str
    filename: str
    image_setting: str
    run: tuple[str, ...]
    compile: tuple[str, ...] | None = None
    monaco: str = ""

    @property
    def image(self) -> str:
        return getattr(settings, self.image_setting)


LANGUAGES: dict[str, LanguageSpec] = {
    "python": LanguageSpec("python", "Python 3", "main.py", "DOCKER_SANDBOX_IMAGE",
                           run=("python3", "-I", "-B", "/sandbox/main.py"), monaco="python"),
    "javascript": LanguageSpec("javascript", "JavaScript (Node.js)", "main.js", "DOCKER_IMAGE_JAVASCRIPT",
                               run=("node", "/sandbox/main.js"), monaco="javascript"),
    "c": LanguageSpec("c", "C (GCC)", "main.c", "DOCKER_IMAGE_C",
                      compile=("gcc", "-O2", "-Wall", "-Wextra", "-std=c17", "-o", "/build/main",
                               "/sandbox/main.c", "-lm"),
                      run=("/build/main",), monaco="c"),
    "cpp": LanguageSpec("cpp", "C++17 (G++)", "main.cpp", "DOCKER_IMAGE_CPP",
                        compile=("g++", "-O2", "-Wall", "-Wextra", "-std=c++17", "-o", "/build/main",
                                 "/sandbox/main.cpp"),
                        run=("/build/main",), monaco="cpp"),
    "java": LanguageSpec("java", "Java 21", "Main.java", "DOCKER_IMAGE_JAVA",
                         compile=("javac", "-encoding", "UTF-8", "-d", "/build", "/sandbox/Main.java"),
                         run=("java", "-Xss64m", "-Xmx160m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1",
                              "-cp", "/build", "Main"), monaco="java"),
}

TIMEOUT_EXIT = 124
COMPILE_FAILED = "compile_error"


@dataclass
class Diagnostic:
    line: int | None
    column: int | None
    severity: str  # error | warning | info
    message: str
    source: str  # compiler | runtime | pylint | flake8 | syntax | eslint
    code: str | None = None


@dataclass
class ExecutionResult:
    status: str  # success | runtime_error | compile_error | timeout | memory_limit_exceeded | unavailable | internal_error
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    execution_time_ms: int = 0
    compile_output: str = ""
    diagnostics: list[Diagnostic] = field(default_factory=list)
    output_truncated: bool = False
    message: str = ""
    executed: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- availability

_cache: dict[str, tuple[float, object]] = {}
_cache_lock = threading.Lock()
_CACHE_TTL = 30.0

SETUP_INSTRUCTIONS = (
    "Code execution needs Docker. 1) Install Docker Desktop / Docker Engine and start it. "
    "2) Pull the language images, e.g. `docker pull python:3.12-slim` (see backend/README.md for all). "
    "3) Restart the backend. Everything else in CodeMentor AI keeps working without Docker."
)


def _cached(key: str, fn):
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < _CACHE_TTL:
            return hit[1]
    value = fn()
    with _cache_lock:
        _cache[key] = (now, value)
    return value


def clear_availability_cache() -> None:
    with _cache_lock:
        _cache.clear()


def docker_status() -> tuple[bool, str]:
    def probe():
        if shutil.which("docker") is None:
            return False, "Docker CLI not found on the server."
        try:
            r = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"],
                               capture_output=True, text=True, timeout=8, check=False)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return False, f"Docker daemon not responding ({exc.__class__.__name__})."
        if r.returncode != 0:
            return False, "Docker daemon is not running or not accessible."
        return True, f"Docker {r.stdout.strip()}"
    return _cached("docker", probe)


def image_available(image: str) -> bool:
    def probe():
        try:
            r = subprocess.run(["docker", "image", "inspect", image], capture_output=True, timeout=8, check=False)
            return r.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            return False
    return _cached(f"image:{image}", probe)


def language_status(language: str) -> tuple[bool, str]:
    spec = LANGUAGES.get(language)
    if spec is None:
        return False, f"Unsupported language '{language}'."
    ok, reason = docker_status()
    if not ok:
        return False, reason
    if not image_available(spec.image):
        return False, f"Runtime image '{spec.image}' is not installed. Run: docker pull {spec.image}"
    return True, "ready"


def runtimes() -> list[dict]:
    out = []
    for spec in LANGUAGES.values():
        ok, reason = language_status(spec.id)
        out.append({"language": spec.id, "label": spec.label, "available": ok, "reason": reason,
                    "image": spec.image, "compiled": spec.compile is not None, "monaco": spec.monaco})
    return out


# ---------------------------------------------------------------- diagnostics parsing

_GCC_RE = re.compile(r"^/sandbox/[\w.]+:(\d+):(\d+):\s*(fatal error|error|warning|note):\s*(.*)$", re.M)
_JAVAC_RE = re.compile(r"^/sandbox/[\w.]+:(\d+):\s*(error|warning):\s*(.*)$", re.M)
_PY_LINE_RE = re.compile(r'File "/sandbox/main\.py", line (\d+)')
_NODE_LINE_RE = re.compile(r"/sandbox/main\.js:(\d+)(?::(\d+))?")
_JAVA_RT_RE = re.compile(r"at Main\.\w+\(Main\.java:(\d+)\)")


def clean_paths(text: str) -> str:
    return text.replace("/sandbox/", "").replace("/build/", "")


def parse_compiler_output(language: str, text: str) -> list[Diagnostic]:
    diags: list[Diagnostic] = []
    if language in ("c", "cpp"):
        for m in _GCC_RE.finditer(text):
            sev = m.group(3)
            if sev == "note":
                continue
            diags.append(Diagnostic(int(m.group(1)), int(m.group(2)),
                                    "error" if "error" in sev else "warning", m.group(4).strip(), "compiler"))
    elif language == "java":
        for m in _JAVAC_RE.finditer(text):
            diags.append(Diagnostic(int(m.group(1)), None, m.group(2), m.group(3).strip(), "compiler"))
    return diags


def parse_runtime_error(language: str, stderr: str) -> list[Diagnostic]:
    if not stderr.strip():
        return []
    lines = [ln for ln in stderr.strip().splitlines() if ln.strip()]
    line_no = None
    message = lines[-1] if lines else stderr.strip()
    if language == "python":
        found = _PY_LINE_RE.findall(stderr)
        line_no = int(found[-1]) if found else None
    elif language == "javascript":
        m = _NODE_LINE_RE.search(stderr)
        line_no = int(m.group(1)) if m else None
        err = next((ln for ln in lines if re.match(r"^\w*Error\b|^\w+Error:", ln.strip())), None)
        message = err.strip() if err else message
    elif language == "java":
        m = _JAVA_RT_RE.search(stderr)
        line_no = int(m.group(1)) if m else None
        exc = next((ln for ln in lines if "Exception" in ln or "Error" in ln), None)
        message = exc.strip() if exc else message
    return [Diagnostic(line_no, None, "error", clean_paths(message)[:500], "runtime")]


# ---------------------------------------------------------------- docker execution

def _container_user() -> str:
    uid = os.getuid() if hasattr(os, "getuid") else 65534
    return "65534:65534" if uid == 0 else f"{uid}:{uid}"


def _docker_args(name: str, image: str, src_dir: str, build_dir: str, build_rw: bool, memory_mb: int) -> list[str]:
    return [
        "docker", "run", "--name", name, "-i",
        "--network", "none",
        "--user", _container_user(),
        "--memory", f"{memory_mb}m", "--memory-swap", f"{memory_mb}m",
        "--cpus", str(settings.SANDBOX_CPUS),
        "--pids-limit", str(settings.SANDBOX_PIDS_LIMIT),
        "--read-only",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=32m,mode=1777",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--ulimit", "nofile=64:64",
        "--ulimit", "fsize=20000000:20000000",
        "-e", "HOME=/tmp", "-e", "TMPDIR=/tmp",
        "-v", f"{src_dir}:/sandbox:ro",
        "-v", f"{build_dir}:/build:{'rw' if build_rw else 'ro'}",
        "-w", "/tmp",
        image,
    ]


def _read_capped(stream, sink: list, limit: int, overflow: threading.Event) -> None:
    total = 0
    while True:
        chunk = stream.read(4096)
        if not chunk:
            break
        if total < limit:
            sink.append(chunk[: limit - total])
        total += len(chunk)
        if total > limit:
            overflow.set()


def _run_container(image: str, cmd: tuple[str, ...], src_dir: str, build_dir: str, *, stdin: str,
                   time_limit: int, build_rw: bool = False, memory_mb: int | None = None) -> dict:
    name = f"cm-{uuid.uuid4().hex[:16]}"
    memory_mb = memory_mb or settings.SANDBOX_MEMORY_MB
    inner = ("timeout", "-k", "1s", f"{time_limit}s", *cmd)
    args = _docker_args(name, image, src_dir, build_dir, build_rw, memory_mb) + list(inner)
    out_chunks: list[bytes] = []
    err_chunks: list[bytes] = []
    overflow = threading.Event()
    killed_for_output = False
    host_timeout = False
    start = time.monotonic()
    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        t_out = threading.Thread(target=_read_capped, args=(proc.stdout, out_chunks, settings.MAX_OUTPUT_BYTES, overflow))
        t_err = threading.Thread(target=_read_capped, args=(proc.stderr, err_chunks, settings.MAX_OUTPUT_BYTES, overflow))
        t_out.start()
        t_err.start()
        try:
            if stdin:
                proc.stdin.write(stdin.encode("utf-8"))
            proc.stdin.close()
        except BrokenPipeError:
            pass
        deadline = start + time_limit + 15  # container start-up overhead allowance
        while proc.poll() is None:
            if overflow.is_set() and not killed_for_output:
                killed_for_output = True
                subprocess.run(["docker", "kill", name], capture_output=True, timeout=10, check=False)
            if time.monotonic() > deadline:
                host_timeout = True
                subprocess.run(["docker", "kill", name], capture_output=True, timeout=10, check=False)
                break
            time.sleep(0.02)
        proc.wait(timeout=15)
        t_out.join(timeout=5)
        t_err.join(timeout=5)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        oom = False
        try:
            r = subprocess.run(["docker", "inspect", "-f", "{{.State.OOMKilled}}", name],
                               capture_output=True, text=True, timeout=10, check=False)
            oom = r.stdout.strip() == "true"
        except subprocess.TimeoutExpired:
            pass
        return {
            "exit_code": proc.returncode,
            "stdout": b"".join(out_chunks).decode("utf-8", errors="replace"),
            "stderr": b"".join(err_chunks).decode("utf-8", errors="replace"),
            "elapsed_ms": elapsed_ms,
            "oom": oom,
            "timed_out": host_timeout or proc.returncode == TIMEOUT_EXIT,
            "truncated": overflow.is_set(),
        }
    finally:
        if proc.poll() is None:
            proc.kill()
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=20, check=False)


class Workspace:
    """Temporary host directories mounted into the container (source read-only)."""

    def __init__(self, spec: LanguageSpec, code: str):
        base = settings.SANDBOX_WORKDIR or None
        if base:
            os.makedirs(base, exist_ok=True)
        self.root = tempfile.mkdtemp(prefix="cm-ws-", dir=base)
        self.src = os.path.join(self.root, "src")
        self.build = os.path.join(self.root, "build")
        os.mkdir(self.src)
        os.mkdir(self.build)
        os.chmod(self.root, 0o755)
        os.chmod(self.src, 0o755)
        os.chmod(self.build, 0o777)
        path = os.path.join(self.src, spec.filename)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(code)
        os.chmod(path, 0o644)

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cleanup()


def _validate(language: str, code: str, stdin: str) -> LanguageSpec:
    spec = LANGUAGES.get(language)
    if spec is None:
        raise ValueError(f"Unsupported language '{language}'.")
    if len(code.encode("utf-8")) > settings.MAX_CODE_BYTES:
        raise ValueError(f"Code exceeds {settings.MAX_CODE_BYTES} bytes.")
    if len(stdin.encode("utf-8")) > settings.MAX_STDIN_BYTES:
        raise ValueError(f"Input exceeds {settings.MAX_STDIN_BYTES} bytes.")
    return spec


def unavailable_result(language: str) -> ExecutionResult | None:
    ok, reason = language_status(language)
    if ok:
        return None
    return ExecutionResult(status="unavailable", message=f"{reason} {SETUP_INSTRUCTIONS}")


def _compile(spec: LanguageSpec, ws: Workspace) -> ExecutionResult | None:
    """Returns an ExecutionResult on compile failure, None on success."""
    if spec.compile is None:
        return None
    r = _run_container(spec.image, spec.compile, ws.src, ws.build, stdin="",
                       time_limit=settings.COMPILE_TIMEOUT_SECONDS, build_rw=True,
                       memory_mb=max(settings.SANDBOX_MEMORY_MB, 512))
    output = clean_paths(r["stdout"] + r["stderr"])
    if r["timed_out"]:
        return ExecutionResult(status="timeout", compile_output=output, executed=True,
                               message="Compilation took too long.", execution_time_ms=r["elapsed_ms"])
    if r["exit_code"] != 0:
        return ExecutionResult(status=COMPILE_FAILED, compile_output=output, stderr=output, executed=True,
                               exit_code=r["exit_code"], execution_time_ms=r["elapsed_ms"],
                               diagnostics=parse_compiler_output(spec.id, r["stdout"] + r["stderr"]),
                               message="Compilation failed.")
    ws.compile_output = output  # type: ignore[attr-defined]
    ws.compile_diags = parse_compiler_output(spec.id, r["stdout"] + r["stderr"])  # type: ignore[attr-defined]
    return None


def _execute(spec: LanguageSpec, ws: Workspace, stdin: str) -> ExecutionResult:
    r = _run_container(spec.image, spec.run, ws.src, ws.build, stdin=stdin,
                       time_limit=settings.EXECUTION_TIMEOUT_SECONDS)
    stderr = clean_paths(r["stderr"])
    res = ExecutionResult(status="success", stdout=r["stdout"], stderr=stderr, exit_code=r["exit_code"],
                          execution_time_ms=r["elapsed_ms"], output_truncated=r["truncated"], executed=True,
                          compile_output=getattr(ws, "compile_output", ""),
                          diagnostics=list(getattr(ws, "compile_diags", [])))
    if r["oom"]:
        res.status, res.message = "memory_limit_exceeded", f"Program exceeded the {settings.SANDBOX_MEMORY_MB} MB memory limit."
    elif r["timed_out"]:
        res.status, res.message = "timeout", f"Program exceeded the {settings.EXECUTION_TIMEOUT_SECONDS}s time limit."
    elif r["truncated"]:
        res.status, res.message = "runtime_error", "Output limit exceeded — the program printed too much (infinite loop?)."
    elif r["exit_code"] != 0:
        res.status = "runtime_error"
        res.message = f"Program exited with code {r['exit_code']}."
        res.diagnostics += parse_runtime_error(spec.id, r["stderr"])
    return res


def run_code(language: str, code: str, stdin: str = "") -> ExecutionResult:
    spec = _validate(language, code, stdin)
    unavailable = unavailable_result(language)
    if unavailable:
        return unavailable
    try:
        with Workspace(spec, code) as ws:
            failed = _compile(spec, ws)
            if failed:
                return failed
            return _execute(spec, ws, stdin)
    except (OSError, subprocess.SubprocessError) as exc:
        log.exception("Sandbox failure")
        return ExecutionResult(status="internal_error", message=f"Sandbox error: {exc.__class__.__name__}")


def compile_only(language: str, code: str) -> ExecutionResult | None:
    """Compile inside the sandbox for diagnostics. Returns None if runtime unavailable/not compiled."""
    spec = _validate(language, code, "")
    if spec.compile is None or not language_status(language)[0]:
        return None
    with Workspace(spec, code) as ws:
        failed = _compile(spec, ws)
        if failed:
            return failed
        return ExecutionResult(status="success", compile_output=getattr(ws, "compile_output", ""),
                               diagnostics=list(getattr(ws, "compile_diags", [])), executed=True)


def normalize_output(text: str) -> str:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def run_tests(language: str, code: str, tests: list[dict]) -> dict:
    """tests: [{id, input, expected_output, is_hidden}] -> aggregated result."""
    spec = _validate(language, code, "")
    unavailable = unavailable_result(language)
    if unavailable:
        return {"status": "unavailable", "message": unavailable.message, "results": [], "passed": 0,
                "failed": 0, "total": len(tests), "executed": False, "compile_output": "", "diagnostics": []}
    try:
        with Workspace(spec, code) as ws:
            failed = _compile(spec, ws)
            if failed:
                return {"status": failed.status, "message": failed.message, "results": [], "passed": 0,
                        "failed": len(tests), "total": len(tests), "executed": True,
                        "compile_output": failed.compile_output,
                        "diagnostics": [asdict(d) for d in failed.diagnostics]}

            def one(tc: dict) -> dict:
                r = _execute(spec, ws, tc["input"])
                passed = r.status == "success" and normalize_output(r.stdout) == normalize_output(tc["expected_output"])
                hidden = tc.get("is_hidden", False)
                return {
                    "test_id": tc["id"], "passed": passed, "hidden": hidden, "status": r.status,
                    "input": None if hidden else tc["input"],
                    "expected_output": None if hidden else tc["expected_output"],
                    "actual_output": None if hidden else r.stdout[:4000],
                    "stderr": None if hidden else r.stderr[:2000],
                    "execution_time_ms": r.execution_time_ms, "message": r.message,
                    "diagnostics": [asdict(d) for d in r.diagnostics if d.source == "runtime"],
                }

            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(one, tests))
            passed = sum(1 for r in results if r["passed"])
            if passed == len(tests):
                status = "accepted"
            elif any(r["status"] == "timeout" for r in results):
                status = "timeout"
            elif any(r["status"] in ("runtime_error", "memory_limit_exceeded") for r in results):
                status = "runtime_error"
            else:
                status = "wrong_answer"
            diags = []
            for r in results:
                diags.extend(r["diagnostics"])
            return {"status": status, "message": "", "results": results, "passed": passed,
                    "failed": len(tests) - passed, "total": len(tests), "executed": True,
                    "compile_output": getattr(ws, "compile_output", ""),
                    "diagnostics": [asdict(d) for d in getattr(ws, "compile_diags", [])] + diags[:5]}
    except (OSError, subprocess.SubprocessError) as exc:
        log.exception("Sandbox failure")
        return {"status": "internal_error", "message": f"Sandbox error: {exc.__class__.__name__}", "results": [],
                "passed": 0, "failed": len(tests), "total": len(tests), "executed": False,
                "compile_output": "", "diagnostics": []}
