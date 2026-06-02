import os
import requests
from config import GEMINI_API_KEY, GEMINI_API_URL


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
        'max_output_tokens': 500
    }
    response = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=25)
    response.raise_for_status()
    data = response.json()
    return data.get('output', {}).get('text', '').strip() or data.get('text', '')


def evaluate_answer(question, answer):
    prompt = (
        'Evaluate the following interview answer and return a JSON object with keys: '
        'score, technical_accuracy, communication_quality, missing_points, improved_answer, feedback.\n\n'
        f'Question: {question}\n\n'
        f'Answer: {answer}\n\n'
        'Score the answer out of 10, include a short text for each field.'
    )
    fallback = {
        'score': 6.0,
        'technical_accuracy': 'Basic concepts are correct',
        'communication_quality': 'Clear but can be more succinct',
        'missing_points': 'Add more specific examples and technical metrics',
        'improved_answer': 'Use a concise structure, mention tools and outcomes, and tie to results.',
        'feedback': 'Good direction; strengthen examples and include metrics.'
    }
    try:
        raw = call_gemini(prompt)
        parsed = parse_json_like(raw)
        return {**fallback, **parsed}
    except Exception:
        return fallback


def parse_json_like(raw_text):
    data = {}
    try:
        import json
        return json.loads(raw_text)
    except Exception:
        lines = [line.strip() for line in raw_text.splitlines() if ':' in line]
        for line in lines:
            key, value = line.split(':', 1)
            key = key.strip().lower().replace(' ', '_')
            value = value.strip().strip('"')
            if key == 'score':
                try:
                    data[key] = float(value.split()[0])
                except Exception:
                    data[key] = 0.0
            else:
                data[key] = value
    return data
