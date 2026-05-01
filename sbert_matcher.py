from functools import lru_cache
from sentence_transformers import SentenceTransformer, util
from skill_extractor import preprocess_text

@lru_cache(maxsize=1)
def get_model(model_name='sentence-transformers/all-MiniLM-L6-v2'):
    return SentenceTransformer(model_name)


def semantic_similarity(resume_text: str, job_description: str, model_name='sentence-transformers/all-MiniLM-L6-v2'):
    model = get_model(model_name)
    texts = [preprocess_text(resume_text), preprocess_text(job_description)]
    embeddings = model.encode(texts, convert_to_tensor=True)
    score = util.cos_sim(embeddings[0], embeddings[1]).item()
    return round(max(score, 0) * 100, 2)


def find_best_role(resume_text: str, job_roles: list, model_name='sentence-transformers/all-MiniLM-L6-v2'):
    model = get_model(model_name)
    resume_embedding = model.encode(preprocess_text(resume_text), convert_to_tensor=True)
    ranked = []
    for role in job_roles:
        role_text = f"{role.title}. {role.description}. Skills: {role.expected_skills}. Signals: {role.expected_project_signals}"
        role_embedding = model.encode(preprocess_text(role_text), convert_to_tensor=True)
        score = util.cos_sim(resume_embedding, role_embedding).item()
        ranked.append((role, round(max(score, 0) * 100, 2)))
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked
