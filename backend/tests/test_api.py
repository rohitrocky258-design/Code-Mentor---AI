import os

import pytest

from app.core.config import settings
from app.services import ai, sandbox

API = "/api/v1"


def docker_python_ready() -> bool:
    sandbox.clear_availability_cache()
    return sandbox.language_status("python")[0]


needs_docker = pytest.mark.skipif(not docker_python_ready(), reason="Docker sandbox / python image not available")


# ---------------------------------------------------------------- health & auth

def test_health(client):
    r = client.get(f"{API}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["version"] == settings.APP_VERSION
    assert body["ai_configured"] is False


def test_register_validation(client):
    r = client.post(f"{API}/auth/register", json={"full_name": "A B", "email": "x@example.com",
                                                  "password": "secret123", "confirm_password": "other123"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    r = client.post(f"{API}/auth/register", json={"full_name": "A B", "email": "x@example.com",
                                                  "password": "password", "confirm_password": "password"})
    assert r.status_code == 422


def test_register_login_me_logout(client):
    payload = {"full_name": "Ada Lovelace", "email": "Ada@Example.com", "password": "engine123",
               "confirm_password": "engine123"}
    assert client.post(f"{API}/auth/register", json=payload).status_code == 201
    assert client.post(f"{API}/auth/register", json=payload).json()["error"]["code"] == "EMAIL_TAKEN"
    bad = client.post(f"{API}/auth/login", json={"email": "ada@example.com", "password": "nope"})
    assert bad.status_code == 401
    tok = client.post(f"{API}/auth/login", json={"email": "ada@example.com", "password": "engine123"}).json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}
    me = client.get(f"{API}/auth/me", headers=h).json()
    assert me["email"] == "ada@example.com" and "hashed_password" not in me
    assert client.post(f"{API}/auth/logout", headers=h).status_code == 204
    assert client.get(f"{API}/auth/me", headers=h).json()["error"]["code"] == "TOKEN_REVOKED"


def test_password_is_hashed(client):
    from app.core.database import SessionLocal
    from app.models import User
    client.post(f"{API}/auth/register", json={"full_name": "Hash Check", "email": "hash@example.com",
                                              "password": "plaintext1", "confirm_password": "plaintext1"})
    with SessionLocal() as db:
        u = db.query(User).filter_by(email="hash@example.com").one()
        assert u.hashed_password != "plaintext1" and u.hashed_password.startswith("$2")


def test_protected_routes_require_auth(client):
    for path in ("/dashboard", "/submissions", "/profile", "/learning-path", "/recommendations"):
        assert client.get(API + path).status_code == 401


def test_profile_update(client, auth):
    r = client.put(f"{API}/profile", headers=auth, json={"preferred_language": "java", "learning_level": "advanced",
                                                          "theme": "light"})
    assert r.status_code == 200 and r.json()["preferred_language"] == "java"
    assert client.put(f"{API}/profile", headers=auth, json={"preferred_language": "cobol"}).status_code == 422


# ---------------------------------------------------------------- problems

def test_problems_library(client, auth):
    items = client.get(f"{API}/problems", headers=auth).json()
    assert len(items) >= 15
    assert {"easy", "medium", "hard"} <= {p["difficulty"] for p in items}
    easy = client.get(f"{API}/problems", params={"difficulty": "easy", "topic": "strings"}).json()
    assert easy and all(p["difficulty"] == "easy" and p["topic"] == "strings" for p in easy)
    found = client.get(f"{API}/problems", params={"search": "palindrome"}).json()
    assert any("Palindrome" in p["title"] for p in found)
    detail = client.get(f"{API}/problems/{items[0]['id']}").json()
    assert detail["sample_tests"] and all(not t["is_hidden"] for t in detail["sample_tests"])
    assert detail["hidden_test_count"] > 0
    assert client.get(f"{API}/problems/99999").status_code == 404


def test_create_problem_admin_only(client, auth):
    body = {"slug": "new-prob", "title": "New Problem", "description": "Print hello world please.",
            "topic": "input-output", "difficulty": "easy", "test_cases": [{"input": "", "expected_output": "hi"}]}
    assert client.post(f"{API}/problems", headers=auth, json=body).status_code == 403
    r = client.post(f"{API}/auth/register", json={"full_name": "Admin", "email": "admin@example.com",
                                                  "password": "admin1234", "confirm_password": "admin1234"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.post(f"{API}/problems", headers=h, json=body).status_code == 201


# ---------------------------------------------------------------- analysis

def test_analyze_python(client, auth):
    r = client.post(f"{API}/analyze", headers=auth, json={"language": "python", "code": "def f(:\n  pass"})
    assert r.status_code == 200
    errs = r.json()["errors"]
    assert errs and errs[0]["source"] == "syntax" and errs[0]["line"] == 1
    r = client.post(f"{API}/analyze", headers=auth,
                    json={"language": "python", "code": "def f(x):\n    y = 1\n    return x\nprint(f(2))\n"})
    body = r.json()
    assert "pylint" in body["tools_used"]
    assert any("unused" in w["message"].lower() for w in body["warnings"] + body["info"])


def test_analyze_javascript_syntax(client, auth):
    r = client.post(f"{API}/analyze", headers=auth, json={"language": "javascript", "code": "let x = ;\n"})
    assert r.json()["errors"][0]["source"] == "syntax"


def test_analyze_rejects_unknown_language(client, auth):
    assert client.post(f"{API}/analyze", headers=auth, json={"language": "ruby", "code": "x"}).status_code == 422


# ---------------------------------------------------------------- AI mentor

def test_mentor_not_configured(client, auth):
    r = client.post(f"{API}/mentor", headers=auth, json={"action": "hint", "code": "print(1)", "problem_id": 1})
    assert r.status_code == 503 and r.json()["error"]["code"] == "AI_NOT_CONFIGURED"


def test_solution_requires_confirmation(client, auth):
    r = client.post(f"{API}/mentor", headers=auth, json={"action": "solution", "code": "", "problem_id": 1})
    assert r.json()["error"]["code"] == "CONFIRMATION_REQUIRED"


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []

    def fake_call(system, messages, tool, **kwargs):
        calls.append({"system": system, "messages": messages, "tool": tool["name"]})
        if tool["name"] == "debug_report":
            return {"summary": "One error.", "next_suggested_action": "Fix it",
                    "issues": [{"error_type": "NameError", "line": 1, "source": "runtime", "explanation": "x",
                                "why_it_happened": "y", "suggested_fix": "z", "prevention_tip": "p"}]}
        if tool["name"] == "code_explanation":
            return {"response": "It prints.", "time_complexity": "O(1)", "space_complexity": "O(1)",
                    "next_suggested_action": "Try"}
        return {"response": f"reply {len(calls)}", "explanation": "e", "next_suggested_action": "n",
                "contains_full_solution": False}

    def fake_text(system, messages, **kwargs):
        calls.append({"system": system, "messages": messages, "tool": "mentor_reply"})
        return "FULL SOLUTION CODE"

    monkeypatch.setattr(settings, "OLLAMA_BASE_URL", "sk-test")
    monkeypatch.setattr(ai, "_call_tool", fake_call)
    monkeypatch.setattr(ai, "_call_text", fake_text)
    return calls


def test_progressive_hints(client, auth, fake_ai):
    base = {"code": "n = int(input())", "language": "python", "problem_id": 1}
    r1 = client.post(f"{API}/mentor", headers=auth, json={**base, "action": "hint"}).json()
    assert r1["hint_level"] == 1 and "LEVEL 1" in fake_ai[-1]["system"]
    sid = r1["session_id"]
    levels = [client.post(f"{API}/mentor", headers=auth, json={**base, "action": "next_hint", "session_id": sid}
                          ).json()["hint_level"] for _ in range(3)]
    assert levels == [2, 3, 3]  # capped: Next Hint never escalates into a solution
    assert "HINTS ALREADY GIVEN" in fake_ai[-1]["messages"][-1]["content"]
    sol = client.post(f"{API}/mentor", headers=auth,
                      json={**base, "action": "solution", "session_id": sid, "confirm_solution": True}).json()
    assert sol["hint_level"] == 4 and "FULL SOLUTION" in fake_ai[-1]["system"]
    detail = client.get(f"{API}/mentor/sessions/{sid}", headers=auth).json()
    assert len(detail["messages"]) == 10
    assert client.delete(f"{API}/mentor/sessions/{sid}/messages", headers=auth).status_code == 204
    again = client.post(f"{API}/mentor", headers=auth, json={**base, "action": "next_hint", "session_id": sid}).json()
    assert again["hint_level"] == 1


def test_hint_leak_guard(client, auth, monkeypatch):
    monkeypatch.setattr(settings, "OLLAMA_BASE_URL", "sk-test")
    monkeypatch.setattr(ai, "_call_tool", lambda *a, **k: {"response": "full code", "explanation": "",
                                                      "next_suggested_action": "", "contains_full_solution": True})
    r = client.post(f"{API}/mentor", headers=auth, json={"action": "hint", "code": "", "problem_id": 1}).json()
    assert "full code" not in r["response"]


def test_sessions_isolated(client, auth, fake_ai):
    sid = client.post(f"{API}/mentor", headers=auth, json={"action": "chat", "question": "hi"}).json()["session_id"]
    other = client.post(f"{API}/auth/register", json={"full_name": "Eve", "email": "eve@example.com",
                                                      "password": "eveeve123", "confirm_password": "eveeve123"})
    h2 = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get(f"{API}/mentor/sessions/{sid}", headers=h2).status_code == 404


def test_explain(client, auth, fake_ai):
    r = client.post(f"{API}/mentor/explain", headers=auth,
                    json={"code": "print(1)", "language": "python", "focus": "time_complexity"})
    assert r.status_code == 200 and r.json()["time_complexity"] == "O(1)"


def test_debug_returns_real_diagnostics_without_ai(client, auth):
    r = client.post(f"{API}/mentor/debug", headers=auth,
                    json={"code": "for i in range(3)\n    print(i)", "language": "python"})
    body = r.json()
    assert r.status_code == 200
    assert body["actual_diagnostics"][0]["source"] == "syntax"
    assert body["ai"] is None and body["ai_error"]["code"] == "AI_NOT_CONFIGURED"


# ---------------------------------------------------------------- execution unavailable path

def test_execution_unavailable_never_falls_back(client, auth, monkeypatch):
    monkeypatch.setattr(sandbox, "docker_status", lambda: (False, "Docker daemon is not running."))
    r = client.post(f"{API}/run", headers=auth, json={"language": "python", "code": "print('host!')"}).json()
    assert r["status"] == "unavailable" and r["executed"] is False and r["stdout"] == ""
    assert "docker pull" in r["message"]
    s = client.post(f"{API}/submissions", headers=auth,
                    json={"language": "python", "code": "print(1)", "problem_id": 1}).json()
    assert s["execution_status"] == "unavailable" and s["topic_progress"] is None
    dash = client.get(f"{API}/dashboard", headers=auth).json()
    assert dash["stats"]["problems_attempted"] == 0  # unavailable runs never count as attempts


# ---------------------------------------------------------------- real sandbox

@needs_docker
def test_run_python(client, auth):
    r = client.post(f"{API}/run", headers=auth,
                    json={"language": "python", "code": "print(int(input()) * 2)", "stdin": "21"}).json()
    assert r["status"] == "success" and r["stdout"].strip() == "42" and r["executed"]


@needs_docker
def test_runtime_error_has_line(client, auth):
    r = client.post(f"{API}/run", headers=auth,
                    json={"language": "python", "code": "x = 1\nprint(y)\n"}).json()
    assert r["status"] == "runtime_error"
    d = [d for d in r["diagnostics"] if d["source"] == "runtime"][0]
    assert d["line"] == 2 and "NameError" in d["message"]


@needs_docker
def test_sandbox_restrictions(client, auth):
    net = client.post(f"{API}/run", headers=auth, json={"language": "python", "code":
                      "import socket\ns=socket.socket()\ns.settimeout(2)\ns.connect(('1.1.1.1',80))"}).json()
    assert net["status"] == "runtime_error"
    ro = client.post(f"{API}/run", headers=auth, json={"language": "python", "code":
                     "open('/sandbox/x','w').write('x')"}).json()
    assert ro["status"] == "runtime_error"
    who = client.post(f"{API}/run", headers=auth, json={"language": "python", "code":
                      "import os; print(os.getuid())"}).json()
    assert who["stdout"].strip() != "0"


@needs_docker
def test_timeout(client, auth):
    r = client.post(f"{API}/run", headers=auth, json={"language": "python", "code": "while True: pass"}).json()
    assert r["status"] == "timeout"


@needs_docker
def test_output_flood_is_capped(client, auth):
    r = client.post(f"{API}/run", headers=auth, json={"language": "python", "code": "while True: print('x'*1000)"}).json()
    assert r["output_truncated"] and len(r["stdout"]) <= settings.MAX_OUTPUT_BYTES


@needs_docker
def test_submission_flow_updates_progress(client, auth):
    probs = client.get(f"{API}/problems", params={"search": "Sum of Two"}).json()
    pid = probs[0]["id"]
    wrong = client.post(f"{API}/submissions", headers=auth,
                        json={"language": "python", "code": "a,b=map(int,input().split())\nprint(a-b)", "problem_id": pid}).json()
    assert wrong["execution_status"] == "wrong_answer" and wrong["tests_passed"] < wrong["tests_total"]
    hidden = [r for r in wrong["results"]["results"] if r["hidden"]]
    assert hidden and hidden[0]["input"] is None  # hidden tests don't leak
    ok = client.post(f"{API}/submissions", headers=auth,
                     json={"language": "python", "code": "a,b=map(int,input().split())\nprint(a+b)", "problem_id": pid}).json()
    assert ok["execution_status"] == "accepted" and ok["tests_passed"] == ok["tests_total"]
    assert ok["topic_progress"]["topic"] == "variables" and ok["topic_progress"]["mastery_score"] > 0
    dash = client.get(f"{API}/dashboard", headers=auth).json()
    assert dash["stats"]["problems_solved"] == 1 and dash["stats"]["problems_attempted"] == 1
    assert dash["stats"]["current_streak_days"] == 1
    assert 0 < dash["stats"]["average_test_success_rate"] < 100
    lp = client.get(f"{API}/learning-path", headers=auth).json()
    var = next(t for lvl in lp["levels"] for t in lvl["topics"] if t["topic"] == "variables")
    assert var["problems_solved"] == 1
    subs = client.get(f"{API}/submissions", headers=auth).json()
    assert subs["total"] == 2
    analytics = client.get(f"{API}/analytics", headers=auth).json()
    assert analytics["has_data"] and analytics["solved_over_time"][-1]["solved"] == 1


@needs_docker
def test_weak_topic_recommendation(client, auth):
    pid = next(p["id"] for p in client.get(f"{API}/problems", params={"topic": "loops"}).json())
    for _ in range(3):
        client.post(f"{API}/submissions", headers=auth, json={"language": "python", "code": "print(0)", "problem_id": pid})
    recs = client.get(f"{API}/recommendations", headers=auth).json()
    assert recs["items"][0]["type"] == "strengthen" and recs["items"][0]["topic"] == "loops"
    assert "Loops" in recs["message"]


@pytest.mark.skipif(not os.environ.get("TEST_ALL_LANGUAGES"), reason="set TEST_ALL_LANGUAGES=1 with all images pulled")
@pytest.mark.parametrize("language,code", [
    ("javascript", "const l=require('fs').readFileSync(0,'utf8').trim().split(/\\s+/).map(Number);console.log(l[0]+l[1]);"),
    ("c", "#include <stdio.h>\nint main(){long long a,b;scanf(\"%lld %lld\",&a,&b);printf(\"%lld\\n\",a+b);return 0;}"),
    ("cpp", "#include <iostream>\nint main(){long long a,b;std::cin>>a>>b;std::cout<<a+b<<\"\\n\";}"),
    ("java", "import java.util.*;\npublic class Main{public static void main(String[] x){Scanner s=new Scanner(System.in);"
             "long a=s.nextLong(),b=s.nextLong();System.out.println(a+b);}}"),
])
def test_all_languages_accepted(client, auth, language, code):
    pid = client.get(f"{API}/problems", params={"search": "Sum of Two"}).json()[0]["id"]
    r = client.post(f"{API}/run-tests", headers=auth, json={"language": language, "code": code, "problem_id": pid}).json()
    assert r["status"] == "accepted", r


@pytest.mark.skipif(not os.environ.get("TEST_ALL_LANGUAGES"), reason="set TEST_ALL_LANGUAGES=1 with all images pulled")
def test_compile_error_c(client, auth):
    r = client.post(f"{API}/run", headers=auth, json={"language": "c", "code": "int main(){ return x; }"}).json()
    assert r["status"] == "compile_error" and r["diagnostics"][0]["line"] == 1
