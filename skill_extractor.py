import re

ACTION_VERBS = {
    'developed', 'built', 'designed', 'implemented', 'deployed', 'optimized',
    'analyzed', 'engineered', 'created', 'integrated', 'automated', 'scaled',
    'trained', 'evaluated', 'improved', 'delivered', 'maintained'
}

GENERIC_BIAS_TERMS = {'ai', 'ml', 'system', 'report', 'project', 'application', 'tool'}

RELATED_SKILLS = {
    'react': ['javascript', 'frontend'],
    'node.js': ['api', 'backend'],
    'tensorflow': ['deep learning', 'mlops'],
    'pytorch': ['deep learning'],
    'power bi': ['dashboarding', 'visualization'],
    'sql': ['data analysis', 'etl'],
}

def preprocess_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z0-9+#./\s-]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def extract_contextual_skill_score(resume_text: str, expected_skills: list[str]):
    clean = preprocess_text(resume_text)
    matched_skills, missing_skills = [], []
    score = 0.0

    for skill in expected_skills:
        s = skill.lower()
        if s in clean:
            matched_skills.append(skill)
            local_bonus = 1.0
            pattern = rf"({'|'.join(ACTION_VERBS)})[^.\n]{{0,45}}{re.escape(s)}|{re.escape(s)}[^.\n]{{0,45}}({'|'.join(ACTION_VERBS)})"
            if re.search(pattern, clean):
                local_bonus += 0.75
            if s in GENERIC_BIAS_TERMS:
                local_bonus -= 0.35
            score += max(local_bonus, 0.25)
        else:
            related = RELATED_SKILLS.get(s, [])
            if any(rel in clean for rel in related):
                score += 0.35
            missing_skills.append(skill)

    normalized = min((score / max(len(expected_skills), 1)) * 100, 100)
    return round(normalized, 2), matched_skills, missing_skills
