from skill_extractor import preprocess_text

PROJECT_SIGNAL_MULTIPLIERS = {
    'deployment': 1.25,
    'microservices': 1.25,
    'scalable systems': 1.25,
    'ml pipeline': 1.25,
    'dashboarding': 1.1,
    'analysis': 1.1,
    'backend services': 1.15,
    'web app': 1.1,
}

ACTION_WORDS = ['built', 'developed', 'designed', 'implemented', 'deployed', 'optimized', 'analyzed']


def compute_project_relevance(resume_text: str, expected_project_signals: list[str]):
    clean = preprocess_text(resume_text)
    raw_score = 0.0
    evidence = []

    for signal in expected_project_signals:
        if signal.lower() in clean:
            raw_score += PROJECT_SIGNAL_MULTIPLIERS.get(signal.lower(), 1.0)
            evidence.append(signal)

    action_hits = sum(1 for word in ACTION_WORDS if word in clean)
    raw_score += min(action_hits * 0.3, 1.8)

    max_score = max(len(expected_project_signals) * 1.25 + 1.8, 1)
    normalized = min((raw_score / max_score) * 100, 100)
    return round(normalized, 2), evidence
