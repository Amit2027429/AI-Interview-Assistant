import json
from collections import Counter


def build_report_summary(session_record, answers):
    strengths = []
    weaknesses = []
    suggestions = []
    category_scores = {}

    for answer in answers:
        category = answer.question.category if answer.question else 'General'
        score = answer.score or 0
        category_scores.setdefault(category, []).append(score)
        if score >= 8:
            strengths.append(category)
        if score <= 5:
            weaknesses.append(category)
        if answer.missing_points:
            suggestions.append(answer.missing_points)

    score_breakdown = {category: sum(scores) / len(scores) for category, scores in category_scores.items()}
    summary = (
        f'Interview completed with an average score of {session_record.readiness_score:.1f} out of 10. '
        f'You performed well on {", ".join(set(strengths)) or "core topics"} and should review {", ".join(set(weaknesses)) or "additional areas"}.'
    )

    return {
        'summary': summary,
        'strengths': sorted(set(strengths)),
        'weaknesses': sorted(set(weaknesses)),
        'suggestions': sorted(set(suggestions))[:8],
        'score_breakdown': score_breakdown
    }


def aggregate_dashboard_metrics(user_id):
    from models import InterviewSession, Answer, Report
    from models import db
    sessions = InterviewSession.query.filter_by(user_id=user_id).all()
    total = len(sessions)
    completed = [s for s in sessions if s.status == 'completed']
    average_score = sum([s.readiness_score or 0 for s in completed]) / max(len(completed), 1)
    strong_areas = []
    weak_areas = []
    readiness = int(min(100, average_score * 10))

    for report in Report.query.join(InterviewSession).filter(InterviewSession.user_id == user_id).all():
        if report.strengths:
            strong_areas.extend(report.strengths.split('; '))
        if report.weaknesses:
            weak_areas.extend(report.weaknesses.split('; '))

    strength_counts = Counter(strong_areas)
    weak_counts = Counter(weak_areas)

    return {
        'total_sessions': total,
        'completed_sessions': len(completed),
        'average_score': round(average_score, 1),
        'readiness': readiness,
        'top_strengths': [k for k, _ in strength_counts.most_common(3)],
        'top_weaknesses': [k for k, _ in weak_counts.most_common(3)]
    }
