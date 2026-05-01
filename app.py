import json
import os
import uuid
from datetime import datetime

import PyPDF2
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_required, current_user
from sqlalchemy import desc
from werkzeug.utils import secure_filename

from auth import auth_bp
from company_profiles import COMPANY_PROFILES
from config import Config
from explainability import generate_explanation
from models import db, User, Company, JobRole, ResumeRecord, ScreeningResult, SubscriptionPlan, PaymentRecord
from project_analyzer import compute_project_relevance
from sbert_matcher import semantic_similarity, find_best_role
from skill_extractor import extract_contextual_skill_score

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'
app.register_blueprint(auth_bp)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def parse_pdf_text(file_path):
    text_parts = []
    with open(file_path, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            text_parts.append(page.extract_text() or '')
    return '\n'.join(text_parts).strip()


def seed_database():
    if SubscriptionPlan.query.first():
        return

    plans = [
        SubscriptionPlan(name='Free', upload_limit=10, price=0, features='10 resume uploads, semantic ranking, screening history'),
        SubscriptionPlan(name='Plus', upload_limit=100, price=999, features='100 uploads, multi-role recommendations, history export'),
        SubscriptionPlan(name='Pro', upload_limit=500, price=2999, features='500 uploads, priority support, deeper explainability'),
        SubscriptionPlan(name='Premium', upload_limit=5000, price=9999, features='5000 uploads, admin analytics, unlimited company workflows'),
    ]
    db.session.add_all(plans)
    db.session.flush()

    companies = {}
    for company_name, payload in COMPANY_PROFILES.items():
        company = Company(
            name=company_name,
            industry=payload['industry'],
            location=payload['location'],
            description=payload['description']
        )
        db.session.add(company)
        db.session.flush()
        companies[company_name] = company
        for role in payload['roles']:
            db.session.add(JobRole(
                company_id=company.id,
                title=role['title'],
                department=role['department'],
                industry=payload['industry'],
                job_type=role['job_type'],
                experience_level=role['experience_level'],
                salary_range=role['salary_range'],
                location=role['location'],
                employment_type=role['employment_type'],
                work_mode=role['work_mode'],
                expected_skills=json.dumps(role['expected_skills']),
                expected_project_signals=json.dumps(role['expected_project_signals']),
                description=role['description'],
                semantic_weight=role['weights']['semantic'],
                skill_weight=role['weights']['skill'],
                project_weight=role['weights']['project'],
            ))

    admin = User(full_name='Platform Admin', email='admin@gnscreening.com', role='admin', plan=plans[-1])
    admin.set_password('Admin@123')
    hr1 = User(full_name='Asha Recruiter', email='hr.amazon@gnscreening.com', role='hr', company=companies['Amazon'], plan=plans[0])
    hr1.set_password('Hr@12345')
    hr2 = User(full_name='Kiran Recruiter', email='hr.tcs@gnscreening.com', role='hr', company=companies['TCS'], plan=plans[0])
    hr2.set_password('Hr@12345')
    db.session.add_all([admin, hr1, hr2])
    db.session.commit()


def user_upload_count(user_id):
    return ResumeRecord.query.filter_by(user_id=user_id).count()


def plan_requires_upgrade(user):
    if user.role != 'hr':
        return False
    upload_limit = user.plan.upload_limit if user.plan else app.config['FREE_TRIAL_UPLOAD_LIMIT']
    return user_upload_count(user.id) >= upload_limit


def build_role_text(role):
    skills = ', '.join(json.loads(role.expected_skills or '[]'))
    signals = ', '.join(json.loads(role.expected_project_signals or '[]'))
    return f"{role.title}. {role.description}. Skills: {skills}. Project signals: {signals}."


def screen_resume_against_roles(resume_text, selected_role, all_roles):
    expected_skills = json.loads(selected_role.expected_skills or '[]')
    expected_signals = json.loads(selected_role.expected_project_signals or '[]')

    semantic_score = semantic_similarity(resume_text, build_role_text(selected_role), app.config['DEFAULT_MODEL_NAME'])
    skill_score, matched_skills, missing_skills = extract_contextual_skill_score(resume_text, expected_skills)
    project_score, project_evidence = compute_project_relevance(resume_text, expected_signals)

    weighted_final = (
        semantic_score * selected_role.semantic_weight +
        skill_score * selected_role.skill_weight +
        project_score * selected_role.project_weight
    )

    ranked_roles = find_best_role(resume_text, all_roles, app.config['DEFAULT_MODEL_NAME'])
    best_role, _ = ranked_roles[0]

    payload = {
        'final_score': round(weighted_final, 2),
        'semantic_score': semantic_score,
        'skill_score': skill_score,
        'project_score': project_score,
        'matched_skills': matched_skills,
        'missing_skills': missing_skills,
        'best_suited_role': best_role.title,
        'project_evidence': project_evidence,
    }
    explanation, why_suitable, suggestions = generate_explanation(payload)
    payload.update({
        'explanation': explanation,
        'why_suitable': why_suitable,
        'suggestions': suggestions,
        'best_role_id': best_role.id,
    })
    return payload


@app.route('/')
def index():
    featured_roles = JobRole.query.limit(8).all()
    companies = Company.query.all()
    return render_template('index.html', featured_roles=featured_roles, companies=companies)

@app.route('/pricing')
def pricing():
    plans = SubscriptionPlan.query.order_by(SubscriptionPlan.price.asc()).all()
    return render_template('pricing.html', plans=plans)

@app.route('/payment/<int:plan_id>', methods=['GET', 'POST'])
@login_required
def payment(plan_id):
    if current_user.role != 'hr':
        flash('Only HR users can purchase plans.', 'danger')
        return redirect(url_for('index'))

    plan = SubscriptionPlan.query.get_or_404(plan_id)
    if request.method == 'POST':
        card_number = request.form.get('card_number', '').replace(' ', '')
        cardholder_name = request.form.get('cardholder_name', '').strip()
        expiry = request.form.get('expiry', '').strip()
        cvv = request.form.get('cvv', '').strip()
        if len(card_number) < 16 or len(cvv) < 3 or not cardholder_name or not expiry:
            flash('Enter valid payment details.', 'danger')
            return redirect(url_for('payment', plan_id=plan_id))

        payment_row = PaymentRecord(
            user_id=current_user.id,
            plan_id=plan.id,
            amount=plan.price,
            card_last4=card_number[-4:],
            cardholder_name=cardholder_name,
            status='success'
        )
        current_user.plan_id = plan.id
        db.session.add(payment_row)
        db.session.commit()
        flash(f'{plan.name} plan activated successfully.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('payment.html', plan=plan)

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    if current_user.role != 'hr':
        return redirect(url_for('admin_dashboard'))

    company = current_user.company
    all_roles = JobRole.query.filter_by(company_id=company.id).all()

    if request.method == 'POST':
        if plan_requires_upgrade(current_user):
            flash('Your free trial upload limit is exhausted. Upgrade to continue screening.', 'warning')
            return redirect(url_for('pricing'))

        selected_role_id = int(request.form.get('role_id'))
        selected_role = JobRole.query.get_or_404(selected_role_id)
        files = request.files.getlist('resumes')
        processed_count = 0

        for file in files:
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                stored_name = f"{uuid.uuid4().hex}_{filename}"
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], stored_name)
                file.save(save_path)
                extracted_text = parse_pdf_text(save_path)

                resume = ResumeRecord(
                    user_id=current_user.id,
                    company_id=company.id,
                    selected_role_id=selected_role.id,
                    original_filename=filename,
                    stored_filename=stored_name,
                    extracted_text=extracted_text,
                    upload_count_snapshot=user_upload_count(current_user.id) + 1,
                )
                db.session.add(resume)
                db.session.flush()

                result_payload = screen_resume_against_roles(extracted_text, selected_role, all_roles)
                screening = ScreeningResult(
                    resume_record_id=resume.id,
                    selected_role_id=selected_role.id,
                    best_role_id=result_payload['best_role_id'],
                    final_score=result_payload['final_score'],
                    semantic_score=result_payload['semantic_score'],
                    skill_score=result_payload['skill_score'],
                    project_score=result_payload['project_score'],
                    matched_skills=json.dumps(result_payload['matched_skills']),
                    missing_skills=json.dumps(result_payload['missing_skills']),
                    best_suited_role=result_payload['best_suited_role'],
                    explanation=result_payload['explanation'],
                    suggestions=result_payload['suggestions'],
                    why_suitable=result_payload['why_suitable'],
                )
                db.session.add(screening)
                processed_count += 1

        db.session.commit()

        latest = ScreeningResult.query.join(ResumeRecord).filter(
            ResumeRecord.user_id == current_user.id,
            ResumeRecord.company_id == company.id
        ).order_by(desc(ScreeningResult.final_score), desc(ScreeningResult.created_at)).limit(3).all()
        for idx, row in enumerate(latest, start=1):
            row.rank_position = idx
        db.session.commit()
        flash(f'{processed_count} resume(s) screened successfully.', 'success')
        return redirect(url_for('dashboard'))

    query = ScreeningResult.query.join(ResumeRecord).join(JobRole, ScreeningResult.selected_role_id == JobRole.id).filter(
        ResumeRecord.company_id == company.id
    )

    filters = {
        'job_type': request.args.get('job_type', ''),
        'industry': request.args.get('industry', ''),
        'department': request.args.get('department', ''),
        'experience_level': request.args.get('experience_level', ''),
        'salary_range': request.args.get('salary_range', ''),
        'skills': request.args.get('skills', ''),
        'location': request.args.get('location', ''),
        'employment_type': request.args.get('employment_type', ''),
        'work_mode': request.args.get('work_mode', ''),
        'company': request.args.get('company', company.name),
    }

    if filters['job_type']:
        query = query.filter(JobRole.job_type == filters['job_type'])
    if filters['industry']:
        query = query.filter(JobRole.industry == filters['industry'])
    if filters['department']:
        query = query.filter(JobRole.department == filters['department'])
    if filters['experience_level']:
        query = query.filter(JobRole.experience_level == filters['experience_level'])
    if filters['salary_range']:
        query = query.filter(JobRole.salary_range == filters['salary_range'])
    if filters['location']:
        query = query.filter(JobRole.location == filters['location'])
    if filters['employment_type']:
        query = query.filter(JobRole.employment_type == filters['employment_type'])
    if filters['work_mode']:
        query = query.filter(JobRole.work_mode == filters['work_mode'])
    if filters['skills']:
        query = query.filter(JobRole.expected_skills.ilike(f"%{filters['skills'].lower()}%"))

    results = query.order_by(desc(ScreeningResult.created_at)).all()
    top_candidates = sorted(results, key=lambda x: x.final_score, reverse=True)[:3]

    return render_template(
        'dashboard.html',
        company=company,
        roles=all_roles,
        results=results,
        top_candidates=top_candidates,
        filters=filters,
        upload_count=user_upload_count(current_user.id),
        plan=current_user.plan,
    )

@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('dashboard'))

    companies = Company.query.all()
    hr_users = User.query.filter_by(role='hr').all()
    results = ScreeningResult.query.order_by(desc(ScreeningResult.created_at)).all()
    payments = PaymentRecord.query.order_by(desc(PaymentRecord.paid_at)).limit(10).all()
    return render_template('admin_dashboard.html', companies=companies, hr_users=hr_users, results=results, payments=payments)

@app.route('/history')
@login_required
def history():
    if current_user.role == 'admin':
        history_rows = ResumeRecord.query.order_by(desc(ResumeRecord.created_at)).all()
    else:
        history_rows = ResumeRecord.query.filter_by(company_id=current_user.company_id).order_by(desc(ResumeRecord.created_at)).all()
    return render_template('history.html', history_rows=history_rows)

@app.template_filter('fromjson')
def fromjson_filter(value):
    try:
        return json.loads(value or '[]')
    except Exception:
        return []

@app.context_processor
def inject_now():
    return {'current_year': datetime.utcnow().year}

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_database()
    app.run(debug=True)
