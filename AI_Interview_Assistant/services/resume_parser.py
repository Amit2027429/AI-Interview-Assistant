import re
from collections import Counter
from pathlib import Path

import pdfplumber
import docx

SKILL_CANDIDATES = [
    'Python', 'Flask', 'Django', 'SQL', 'SQLite', 'JavaScript', 'HTML', 'CSS',
    'Bootstrap', 'REST', 'API', 'Git', 'Docker', 'AWS', 'Azure', 'CI/CD',
    'Pandas', 'NumPy', 'Machine Learning', 'Data Analysis', 'TensorFlow', 'Keras',
    'Linux', 'Agile', 'Scrum', 'Problem Solving', 'Communication'
]

SECTION_REGEX = {
    'education': r'(education|academic background|qualifications)([\s\S]*?)(experience|projects|skills|certifications|$)',
    'projects': r'(projects|project experience)([\s\S]*?)(experience|skills|education|certifications|$)',
    'certifications': r'(certifications|licenses|awards)([\s\S]*?)(experience|projects|skills|education|$)',
    'experience': r'(experience|professional experience|work experience)([\s\S]*?)(education|projects|skills|certifications|$)',
}


def extract_text_from_pdf(path):
    text = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text.append(page.extract_text() or '')
    return '\n'.join(text)


def extract_text_from_docx(path):
    document = docx.Document(path)
    paragraphs = [p.text for p in document.paragraphs if p.text]
    return '\n'.join(paragraphs)


def extract_resume_text(filepath):
    filepath = Path(filepath)
    if filepath.suffix.lower() == '.pdf':
        return extract_text_from_pdf(filepath)
    if filepath.suffix.lower() == '.docx':
        return extract_text_from_docx(filepath)
    return ''


def find_sections(text):
    sections = {'education': [], 'projects': [], 'certifications': [], 'experience': []}
    for key, regex in SECTION_REGEX.items():
        match = re.search(regex, text, re.IGNORECASE)
        if match:
            section_text = match.group(2).strip()
            sections[key] = [line.strip() for line in section_text.split('\n') if line.strip()]
    return sections


def find_skills(text):
    skills = set()
    normalized = text.lower()
    for skill in SKILL_CANDIDATES:
        if skill.lower() in normalized:
            skills.add(skill)
    probable = re.findall(r'\b([A-Za-z\+\#]{2,})\b', text)
    counts = Counter(probable)
    for word, count in counts.most_common(40):
        if count > 2 and word.lower() not in {'the', 'and', 'for', 'with', 'from', 'that', 'this'}:
            if len(word) > 3:
                skills.add(word)
    return sorted(skills)


def parse_resume(filepath):
    raw_text = extract_resume_text(filepath)
    sections = find_sections(raw_text)
    resume_data = {
        'skills': find_skills(raw_text),
        'education': sections.get('education', []),
        'projects': sections.get('projects', []),
        'certifications': sections.get('certifications', []),
        'experience': sections.get('experience', [])
    }
    return resume_data


def compute_ats_score(parsed):
    points = 0
    if parsed.get('skills'):
        points += min(40, len(parsed['skills']) * 5)
    if parsed.get('education'):
        points += min(25, len(parsed['education']) * 5)
    if parsed.get('projects'):
        points += min(20, len(parsed['projects']) * 5)
    if parsed.get('experience'):
        points += min(15, len(parsed['experience']) * 3)
    return min(100, points)
