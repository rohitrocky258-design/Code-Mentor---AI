"""Loads the practice problem library (problems.json) into the database. Idempotent by slug."""
import json
import pathlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Problem, TestCase

DATA = pathlib.Path(__file__).with_name("problems.json")


def seed_problems(db: Session) -> int:
    items = json.loads(DATA.read_text(encoding="utf-8"))
    existing = set(db.execute(select(Problem.slug)).scalars())
    added = 0
    for item in items:
        if item["slug"] in existing:
            continue
        tests = item.pop("test_cases")
        p = Problem(**item)
        p.test_cases = [TestCase(position=i, **t) for i, t in enumerate(tests)]
        db.add(p)
        added += 1
    db.commit()
    return added
