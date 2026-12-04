"""Pydantic request/response schemas."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Language = Literal["python", "javascript", "c", "cpp", "java"]
LearningLevel = Literal["beginner", "intermediate", "advanced"]
Difficulty = Literal["easy", "medium", "hard"]

MAX_CODE = 64_000


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- auth / users

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    confirm_password: str

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Full name is required")
        return v

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number")
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password is too long")
        return v

    @model_validator(mode="after")
    def _match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(ORM):
    id: int
    full_name: str
    email: str
    created_at: datetime
    preferred_language: str
    learning_level: str
    theme: str
    bio: str
    is_admin: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    preferred_language: Language | None = None
    learning_level: LearningLevel | None = None
    theme: Literal["dark", "light"] | None = None
    bio: str | None = Field(default=None, max_length=500)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        if not any(c.isalpha() for c in v) or not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one letter and one number")
        return v


# ---------------------------------------------------------------- problems

class TestCaseOut(ORM):
    id: int
    input: str
    expected_output: str
    is_hidden: bool


class ProblemSummary(ORM):
    id: int
    slug: str
    title: str
    topic: str
    topic_name: str = ""
    difficulty: str
    supported_languages: list[str] = []
    status: Literal["solved", "attempted", "unattempted"] = "unattempted"


class ProblemDetail(ProblemSummary):
    description: str
    input_format: str
    output_format: str
    sample_input: str
    sample_output: str
    constraints: str
    sample_tests: list[TestCaseOut] = []
    hidden_test_count: int = 0


class TestCaseIn(BaseModel):
    input: str = Field(max_length=16_000)
    expected_output: str = Field(max_length=16_000)
    is_hidden: bool = False


class ProblemCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{3,120}$")
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10)
    topic: str = Field(min_length=2, max_length=50)
    difficulty: Difficulty
    input_format: str = ""
    output_format: str = ""
    sample_input: str = ""
    sample_output: str = ""
    constraints: str = ""
    supported_language: str = "python,javascript,c,cpp,java"
    test_cases: list[TestCaseIn] = Field(min_length=1, max_length=30)


# ---------------------------------------------------------------- execution / analysis

class CodeIn(BaseModel):
    code: str = Field(max_length=MAX_CODE)
    language: Language


class RunRequest(CodeIn):
    stdin: str = Field(default="", max_length=16_000)


class RunTestsRequest(CodeIn):
    problem_id: int


class SubmissionCreate(CodeIn):
    problem_id: int


# ---------------------------------------------------------------- mentor

class DiagnosticIn(BaseModel):
    line: int | None = None
    column: int | None = None
    severity: str = "error"
    message: str = Field(max_length=2000)
    source: str = "compiler"


class ExecutionContext(BaseModel):
    status: str | None = None
    exit_code: int | None = None
    stdout: str | None = Field(default=None, max_length=20_000)
    stderr: str | None = Field(default=None, max_length=20_000)
    tests_summary: str | None = Field(default=None, max_length=2000)


class MentorRequest(BaseModel):
    session_id: int | None = None
    action: Literal["chat", "hint", "next_hint", "solution"] = "chat"
    question: str = Field(default="", max_length=4000)
    code: str = Field(default="", max_length=MAX_CODE)
    language: Language = "python"
    problem_id: int | None = None
    problem_context: str | None = Field(default=None, max_length=8000)
    hint_level: int | None = Field(default=None, ge=1, le=3)
    previous_hints: list[str] = Field(default_factory=list, max_length=10)
    diagnostics: list[DiagnosticIn] = Field(default_factory=list, max_length=50)
    execution: ExecutionContext | None = None
    confirm_solution: bool = False


class MentorResponse(BaseModel):
    session_id: int
    message_id: int
    response: str
    hint_level: int | None
    max_hint_level: int = 3
    mode: str
    explanation: str
    next_suggested_action: str
    model: str


class ExplainRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    language: Language
    selection: str | None = Field(default=None, max_length=MAX_CODE)
    focus: Literal["line", "function", "step_by_step", "time_complexity", "space_complexity", "optimize",
                   "beginner", "general"] = "general"
    question: str = Field(default="", max_length=2000)
    problem_id: int | None = None
    session_id: int | None = None


class DebugRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    language: Language
    diagnostics: list[DiagnosticIn] = Field(default_factory=list, max_length=50)
    execution: ExecutionContext | None = None
    question: str = Field(default="", max_length=2000)
    problem_id: int | None = None
    session_id: int | None = None
    collect_diagnostics: bool = True


class ReviewRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    language: Language
    problem_id: int | None = None
    session_id: int | None = None
    question: str = Field(default="", max_length=2000)
    execution: ExecutionContext | None = None


class InjectBugRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    language: Language
    problem_id: int | None = None
    session_id: int | None = None
    question: str = Field(default="", max_length=2000)


class TraceRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    language: Language
    problem_id: int | None = None
    session_id: int | None = None
    question: str = Field(default="", max_length=2000)


class MentorMessageOut(ORM):
    id: int
    role: str
    content: str
    hint_level: int | None
    meta: dict | None
    created_at: datetime


class MentorSessionOut(ORM):
    id: int
    title: str
    language: str
    problem_id: int | None
    current_hint_level: int
    created_at: datetime
    updated_at: datetime


class MentorSessionDetail(MentorSessionOut):
    messages: list[MentorMessageOut]


class SessionCreate(BaseModel):
    title: str = Field(default="New session", max_length=200)
    language: Language = "python"
    problem_id: int | None = None


# ---------------------------------------------------------------- snippets / activity

class SnippetIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: Language
    code: str = Field(max_length=MAX_CODE)
    problem_id: int | None = None


class SnippetOut(ORM):
    id: int
    title: str
    language: str
    code: str
    problem_id: int | None
    created_at: datetime
    updated_at: datetime


class ActivityIn(BaseModel):
    activity_type: Literal["coding"] = "coding"
    duration: int = Field(ge=1, le=300)  # seconds; heartbeat-sized chunks only
    detail: str = Field(default="", max_length=300)
