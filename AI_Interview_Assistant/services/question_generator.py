import os
import requests
from config import GEMINI_API_KEY, GEMINI_API_URL

CATEGORY_PROMPTS = {
    'Technical': 'Generate a technical interview question based on these skills: {skills}.',
    'HR': 'Generate a human resources interview question that evaluates culture fit and behavioral traits for a candidate with these skills: {skills}.',
    'Project-Based': 'Generate a project-based interview question that asks the candidate to describe past work and project execution using these skills: {skills}.',
    'Aptitude': 'Generate an aptitude question that is relevant to a technical interview and requires logic, reasoning, or basic math.'
}


def call_gemini(prompt):
    if not GEMINI_API_KEY or 'example.com' in GEMINI_API_URL:
        raise RuntimeError('Gemini API key or URL not configured.')

    headers = {
        'Authorization': f'Bearer {GEMINI_API_KEY}',
        'Content-Type': 'application/json'
    }
    payload = {
        'prompt': prompt,
        'model': 'gemini-1.5',
        'max_output_tokens': 300
    }
    response = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=25)
    response.raise_for_status()
    data = response.json()
    return data.get('output', {}).get('text', '').strip() or data.get('text', '')


def generate_questions(skills, categories, difficulty, count=6):
    if not skills:
        skills = ['software engineering', 'problem solving', 'teamwork']
    skill_text = ', '.join(skills[:10])
    generated = []
    per_category = max(1, count // max(len(categories), 1))

    for category in categories:
        prompt_template = CATEGORY_PROMPTS.get(category, CATEGORY_PROMPTS['Technical'])
        prompt = prompt_template.format(skills=skill_text)
        prompt += f' Create a {difficulty.lower()} difficulty question and label the result clearly.'
        try:
            answer_text = call_gemini(prompt)
        except Exception:
            answer_text = f'{category} question for {skill_text} at {difficulty} difficulty: Describe your experience and approach.'

        if answer_text:
            generated.append({
                'category': category,
                'difficulty': difficulty,
                'skills': skills,
                'prompt': answer_text
            })
        if len(generated) >= count:
            break

    if len(generated) < count:
        fallback = []
        while len(generated) + len(fallback) < count:
            fallback.append({
                'category': categories[len(fallback) % len(categories)],
                'difficulty': difficulty,
                'skills': skills,
                'prompt': f'[{difficulty}] {categories[len(fallback) % len(categories)]} question about {skill_text}.'
            })
        generated.extend(fallback)

    return generated[:count]
