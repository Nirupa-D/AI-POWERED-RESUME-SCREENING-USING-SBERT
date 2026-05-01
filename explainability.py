def generate_explanation(result_payload: dict):
    matched = ', '.join(result_payload['matched_skills'][:6]) if result_payload['matched_skills'] else 'limited direct skill overlap'
    missing = ', '.join(result_payload['missing_skills'][:5]) if result_payload['missing_skills'] else 'no major gaps detected'
    evidence = ', '.join(result_payload.get('project_evidence', [])[:4]) or 'general project evidence'

    explanation = (
        f"This resume earned a final score of {result_payload['final_score']}% by combining semantic fit, validated skill evidence, "
        f"and project relevance. The strongest signals came from {matched}. Project evidence observed: {evidence}. "
        f"Key gaps relative to the selected role include {missing}."
    )

    why_suitable = (
        f"The profile aligns best with {result_payload['best_suited_role']} because its resume language, tools, and project context "
        f"match the role's required responsibilities better than the originally selected role."
    )

    suggestions = (
        f"Improve the profile by adding measurable outcomes, deployment details, stronger evidence for {missing}, "
        f"and role-specific achievements linked to business or engineering impact."
    )
    return explanation, why_suitable, suggestions
