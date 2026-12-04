from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import LearningActivity, MentorSession, Submission, User, utcnow
from app.schemas import ActivityIn
from app.services import learning

router = APIRouter(tags=["learning"])


@router.get("/recommendations")
def get_recommendations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recs = learning.recommendations(db, user)
    return {"message": learning.recommendation_message(recs), "items": recs,
            "weakness": learning.classify_weakness(db, user.id)}


@router.get("/learning-path")
def get_learning_path(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return learning.learning_path(db, user)


@router.get("/learning-path/progress")
def get_progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    states = learning.topic_states(db, user)
    attempted = [s for s in states if s["attempts"] > 0]
    return {
        "topics": states,
        "strongest": sorted([s for s in attempted if s["mastery_score"] >= 70],
                            key=lambda s: -s["mastery_score"])[:5],
        "needs_improvement": sorted([s for s in attempted if s["mastery_score"] < learning.WEAK_MASTERY
                                     or (s["accuracy"] or 0) < 50], key=lambda s: s["mastery_score"])[:5],
    }


@router.post("/activity", status_code=status.HTTP_201_CREATED)
def log_activity(body: ActivityIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(LearningActivity(user_id=user.id, activity_type=body.activity_type, duration=body.duration,
                            detail=body.detail))
    db.commit()
    return {"ok": True}


def _recent_activity(db: Session, user: User, limit: int = 10) -> list[dict]:
    subs = db.execute(select(Submission).options(joinedload(Submission.problem))
                      .where(Submission.user_id == user.id).order_by(Submission.created_at.desc()).limit(limit)).scalars()
    sessions = db.execute(select(MentorSession).where(MentorSession.user_id == user.id)
                          .order_by(MentorSession.updated_at.desc()).limit(limit)).scalars()
    items = [{"type": "submission", "id": s.id, "title": s.problem.title, "status": s.execution_status,
              "detail": f"{s.tests_passed}/{s.tests_total} tests · {s.language}", "problem_id": s.problem_id,
              "at": s.created_at} for s in subs]
    items += [{"type": "mentor_session", "id": m.id, "title": m.title, "status": None,
               "detail": f"AI mentor · {m.language}", "problem_id": m.problem_id, "at": m.updated_at}
              for m in sessions]
    items.sort(key=lambda i: i["at"], reverse=True)
    return items[:limit]


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    states = learning.topic_states(db, user)
    attempted = [s for s in states if s["attempts"] > 0]
    recs = learning.recommendations(db, user)
    return {
        "user": {"full_name": user.full_name, "learning_level": user.learning_level,
                 "preferred_language": user.preferred_language},
        "stats": learning.user_stats(db, user),
        "topic_performance": [{"topic": s["topic"], "name": s["name"], "mastery_score": s["mastery_score"],
                               "accuracy": s["accuracy"], "attempts": s["attempts"]} for s in attempted],
        "skills_mastered": [s["name"] for s in states if s["status"] == "completed"],
        "needs_improvement": [s["name"] for s in attempted if s["status"] != "completed"
                              and s["mastery_score"] < learning.WEAK_MASTERY],
        "weekly_activity": learning.weekly_activity(db, user.id, 7),
        "recommendations": {"message": learning.recommendation_message(recs), "items": recs},
        "recent_activity": _recent_activity(db, user),
    }


@router.get("/analytics")
def analytics(days: int = Query(default=30, ge=7, le=365), user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    start = utcnow() - timedelta(days=days - 1)
    subs = db.execute(select(Submission).options(joinedload(Submission.problem))
                      .where(Submission.user_id == user.id).order_by(Submission.created_at)).scalars().all()
    executed = [s for s in subs if s.execution_status != "unavailable"]

    # cumulative distinct problems solved over time (within window)
    first_solved: dict[int, datetime] = {}
    for s in executed:
        if s.execution_status == "accepted" and s.problem_id not in first_solved:
            first_solved[s.problem_id] = s.created_at
    daily = learning.weekly_activity(db, user.id, days)
    before = sum(1 for t in first_solved.values() if t < start.replace(hour=0, minute=0, second=0, microsecond=0))
    cumulative, running = [], before
    for d in daily:
        running += sum(1 for t in first_solved.values() if t.date().isoformat() == d["date"])
        cumulative.append({"date": d["date"], "solved": running})

    per_topic = defaultdict(lambda: {"tests_passed": 0, "tests_total": 0, "submissions": 0, "accepted": 0})
    for s in executed:
        t = per_topic[s.problem.topic]
        t["tests_passed"] += s.tests_passed
        t["tests_total"] += s.tests_total
        t["submissions"] += 1
        t["accepted"] += s.execution_status == "accepted"
    topic_accuracy = [{"topic": k, "name": learning.topic_name(k), **v,
                       "accuracy": round(100 * v["accepted"] / v["submissions"], 1),
                       "test_pass_rate": round(100 * v["tests_passed"] / v["tests_total"], 1) if v["tests_total"] else 0}
                      for k, v in per_topic.items()]
    states = [s for s in learning.topic_states(db, user) if s["attempts"] > 0]
    all_states = learning.topic_states(db, user)
    topic_hints = [
        {"topic": s["topic"], "name": s["name"], "hints_used": s["hints_used"],
         "errors": s["errors_count"], "attempts": s["attempts"]}
        for s in all_states if s["attempts"] > 0 or s["hints_used"] > 0 or s["errors_count"] > 0
    ]
    total_hints = sum(s["hints_used"] for s in all_states)
    total_errors = sum(s["errors_count"] for s in all_states)
    by_lang = defaultdict(int)
    for s in executed:
        by_lang[s.language] += 1
    status_counts = defaultdict(int)
    for s in executed:
        status_counts[s.execution_status] += 1
    total_tests = sum(s.tests_total for s in executed)
    return {
        "range_days": days,
        "solved_over_time": cumulative,
        "daily_activity": daily,
        "topic_accuracy": sorted(topic_accuracy, key=lambda t: learning.TOPIC_ORDER.index(t["topic"])
                                 if t["topic"] in learning.TOPIC_ORDER else 99),
        "test_success_rate": round(100 * sum(s.tests_passed for s in executed) / total_tests, 1) if total_tests else None,
        "strongest_topics": sorted(states, key=lambda s: -s["mastery_score"])[:3],
        "weakest_topics": sorted(states, key=lambda s: s["mastery_score"])[:3],
        "languages": [{"language": k, "submissions": v} for k, v in sorted(by_lang.items(), key=lambda x: -x[1])],
        "status_breakdown": [{"status": k, "count": v} for k, v in status_counts.items()],
        "learning_progress": learning.user_stats(db, user),
        "hints_used_total": total_hints,
        "errors_total": total_errors,
        "topic_hints": topic_hints,
        "has_data": bool(executed),
        "activity_sessions": db.execute(select(func.count(LearningActivity.id)).where(
            LearningActivity.user_id == user.id, LearningActivity.created_at >= start)).scalar_one(),
    }
