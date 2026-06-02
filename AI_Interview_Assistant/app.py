import os
import json
import re
from datetime import datetime
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from config import SECRET_KEY, SQLALCHEMY_DATABASE_URI, SQLALCHEMY_TRACK_MODIFICATIONS, UPLOAD_FOLDER, ALLOWED_EXTENSIONS, MAX_CONTENT_LENGTH
from models import db, User, Resume, Question, Answer, InterviewSession, Report
from services.resume_parser import parse_resume, compute_ats_score
from services.question_generator import generate_questions
from services.answer_evaluator import evaluate_answer
from services.analytics import build_report_summary, aggregate_dashboard_metrics

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = SQLALCHEMY_TRACK_MODIFICATIONS
app.config['UPLOAD_FOLDER'] = str(UPLOAD_FOLDER)
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

login_manager = LoginManager(app)
login_manager.login_view = 'login'

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)

with app.app_context():
    db.create_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_latest_resume(user_id):
    return Resume.query.filter_by(user_id=user_id).order_by(Resume.created_at.desc()).first()


@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not email or not password:
            flash('Please fill in all fields.', 'danger')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('register'))

        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash('Username or email is already taken.', 'danger')
            return redirect(url_for('register'))

        new_user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful. Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    query = request.args.get('q', '').strip()
    resume = get_latest_resume(current_user.id)
    metrics = aggregate_dashboard_metrics(current_user.id)
    interview_history = InterviewSession.query.filter_by(user_id=current_user.id).order_by(InterviewSession.started_at.desc()).all()

    search_results = []
    if query:
        search_results = InterviewSession.query.filter(
            InterviewSession.user_id == current_user.id,
            InterviewSession.topic.ilike(f"%{query}%")
        ).order_by(InterviewSession.started_at.desc()).all()

    return render_template(
        'dashboard.html',
        resume=resume,
        metrics=metrics,
        interview_history=interview_history,
        query=query,
        search_results=search_results
    )


@app.route('/upload_resume', methods=['GET', 'POST'])
@login_required
def upload_resume():
    resume = get_latest_resume(current_user.id)
    parsed = None

    if request.method == 'POST':
        if 'resume' not in request.files:
            flash('No resume file selected.', 'danger')
            return redirect(request.url)

        file = request.files['resume']
        if file.filename == '':
            flash('No file selected.', 'danger')
            return redirect(request.url)

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            filename = f"{current_user.id}_{timestamp}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            parsed = parse_resume(filepath)
            ats_score = compute_ats_score(parsed)

            new_resume = Resume(
                user_id=current_user.id,
                filename=filename,
                filepath=filepath,
                skills='; '.join(parsed.get('skills', [])),
                education='; '.join(parsed.get('education', [])),
                projects='; '.join(parsed.get('projects', [])),
                certifications='; '.join(parsed.get('certifications', [])),
                experience='; '.join(parsed.get('experience', [])),
                ats_score=ats_score
            )
            db.session.add(new_resume)
            db.session.commit()
            flash('Resume uploaded and parsed successfully.', 'success')
            return redirect(url_for('upload_resume'))

        flash('Unsupported file type. Upload a PDF or DOCX file.', 'danger')
        return redirect(request.url)

    if resume:
        parsed = {
            'skills': resume.skills.split('; ') if resume.skills else [],
            'education': resume.education.split('; ') if resume.education else [],
            'projects': resume.projects.split('; ') if resume.projects else [],
            'certifications': resume.certifications.split('; ') if resume.certifications else [],
            'experience': resume.experience.split('; ') if resume.experience else []
        }

    return render_template('upload_resume.html', resume=resume, parsed=parsed)


@app.route('/generate_questions', methods=['POST'])
@login_required
def generate_questions_route():
    resume = get_latest_resume(current_user.id)
    if not resume or not resume.skills:
        flash('Upload your resume first to generate AI interview questions.', 'warning')
        return redirect(url_for('upload_resume'))

    categories = request.form.getlist('category') or ['Technical', 'HR', 'Project-Based', 'Aptitude']
    difficulty = request.form.get('difficulty', 'Medium')
    count = int(request.form.get('count', 8))
    skills = [skill.strip() for skill in resume.skills.split(';') if skill.strip()]
    generated = generate_questions(skills, categories, difficulty, count)

    for item in generated:
        question = Question(
            user_id=current_user.id,
            resume_id=resume.id,
            category=item['category'],
            difficulty=item['difficulty'],
            skills=', '.join(item.get('skills', skills)),
            prompt=item['prompt']
        )
        db.session.add(question)
    db.session.commit()

    flash(f'Generated {len(generated)} questions based on your resume skills.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/interview', methods=['GET', 'POST'])
@login_required
def interview():
    resume = get_latest_resume(current_user.id)
    if request.method == 'POST':
        categories = request.form.getlist('category') or ['Technical', 'HR', 'Project-Based', 'Aptitude']
        difficulty = request.form.get('difficulty', 'Medium')
        count = int(request.form.get('count', 6))
        topic = request.form.get('topic', 'Mock Interview')

        resume_skills = resume.skills.split(';') if resume and resume.skills else []
        questions = Question.query.filter(
            Question.user_id == current_user.id,
            Question.category.in_(categories),
            Question.difficulty == difficulty
        ).limit(count).all()

        if len(questions) < count:
            generated = generate_questions(resume_skills, categories, difficulty, count - len(questions))
            for item in generated:
                question = Question(
                    user_id=current_user.id,
                    resume_id=resume.id if resume else None,
                    category=item['category'],
                    difficulty=item['difficulty'],
                    skills=', '.join(item.get('skills', resume_skills)),
                    prompt=item['prompt']
                )
                db.session.add(question)
                questions.append(question)
            db.session.commit()

        session_record = InterviewSession(
            user_id=current_user.id,
            resume_id=resume.id if resume else None,
            topic=topic,
            status='in_progress'
        )
        db.session.add(session_record)
        db.session.commit()

        for question in questions:
            answer = Answer(
                question_id=question.id,
                session_id=session_record.id,
                user_id=current_user.id,
                answer_text='',
                time_taken=0.0,
                score=0.0
            )
            db.session.add(answer)
        db.session.commit()

        return redirect(url_for('interview_question', session_id=session_record.id, index=1))

    return render_template('interview.html', resume=resume, initializing=True)


@app.route('/interview/<int:session_id>/question/<int:index>', methods=['GET', 'POST'])
@login_required
def interview_question(session_id, index):
    session_record = InterviewSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    answers = Answer.query.filter_by(session_id=session_id).order_by(Answer.id).all()

    if not answers:
        flash('This interview session does not contain any questions.', 'warning')
        return redirect(url_for('dashboard'))

    if index < 1 or index > len(answers):
        return redirect(url_for('report', session_id=session_id))

    current_answer = answers[index - 1]
    question = Question.query.get(current_answer.question_id)

    if request.method == 'POST':
        response_text = request.form.get('answer_text', '').strip()
        time_taken = float(request.form.get('time_taken', 0))
        if not response_text:
            flash('Please type your answer before continuing.', 'danger')
            return redirect(url_for('interview_question', session_id=session_id, index=index))

        evaluation = evaluate_answer(question.prompt, response_text)
        current_answer.answer_text = response_text
        current_answer.time_taken = time_taken
        current_answer.score = evaluation.get('score', 0)
        current_answer.technical_accuracy = evaluation.get('technical_accuracy', '')
        current_answer.communication_quality = evaluation.get('communication_quality', '')
        current_answer.missing_points = evaluation.get('missing_points', '')
        current_answer.improved_answer = evaluation.get('improved_answer', '')
        current_answer.feedback = evaluation.get('feedback', '')
        db.session.commit()

        if index >= len(answers):
            session_record.completed_at = datetime.utcnow()
            session_record.status = 'completed'
            session_record.readiness_score = sum([a.score or 0 for a in answers]) / max(len(answers), 1)
            db.session.commit()

            report = build_report_summary(session_record, answers)
            report_data = Report(
                session_id=session_record.id,
                summary=report['summary'],
                strengths='; '.join(report['strengths']),
                weaknesses='; '.join(report['weaknesses']),
                suggestions='; '.join(report['suggestions']),
                score_breakdown=json.dumps(report['score_breakdown'])
            )
            db.session.add(report_data)
            db.session.commit()
            return redirect(url_for('report', session_id=session_record.id))

        return redirect(url_for('interview_question', session_id=session_id, index=index + 1))

    return render_template(
        'interview.html',
        initializing=False,
        session_record=session_record,
        question=question,
        answer_index=index,
        total_questions=len(answers),
        current_answer=current_answer
    )


@app.route('/report/<int:session_id>')
@login_required
def report(session_id):
    session_record = InterviewSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    report_data = Report.query.filter_by(session_id=session_record.id).first()
    answers = Answer.query.filter_by(session_id=session_id).all()
    question_map = {a.question_id: Question.query.get(a.question_id) for a in answers}
    score_breakdown = json.loads(report_data.score_breakdown) if report_data and report_data.score_breakdown else {}

    return render_template(
        'report.html',
        session=session_record,
        report=report_data,
        answers=answers,
        question_map=question_map,
        score_breakdown=score_breakdown
    )


@app.route('/report/<int:session_id>/download')
@login_required
def download_report(session_id):
    from xhtml2pdf import pisa
    from io import BytesIO

    session_record = InterviewSession.query.filter_by(id=session_id, user_id=current_user.id).first_or_404()
    report_data = Report.query.filter_by(session_id=session_record.id).first_or_404()
    answers = Answer.query.filter_by(session_id=session_id).all()
    question_map = {a.question_id: Question.query.get(a.question_id) for a in answers}
    score_breakdown = json.loads(report_data.score_breakdown) if report_data.score_breakdown else {}

    html_content = render_template(
        'report.html',
        session=session_record,
        report=report_data,
        answers=answers,
        question_map=question_map,
        score_breakdown=score_breakdown,
        pdf_mode=True
    )

    pdf_file = BytesIO()
    pisa_status = pisa.CreatePDF(html_content, dest=pdf_file)
    if pisa_status.err:
        flash('Could not generate PDF. Try again later.', 'danger')
        return redirect(url_for('report', session_id=session_id))

    pdf_file.seek(0)
    return send_file(pdf_file, download_name=f'interview_report_{session_id}.pdf', as_attachment=True)


@app.errorhandler(413)
def file_too_large(error):
    flash('Uploaded file is too large. Maximum size is 5MB.', 'danger')
    return redirect(request.url)


if __name__ == '__main__':
    app.run(debug=True)
