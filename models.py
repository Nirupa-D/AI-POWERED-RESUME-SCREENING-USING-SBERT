from datetime import datetime
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class SubscriptionPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    upload_limit = db.Column(db.Integer, default=10)
    price = db.Column(db.Float, default=0.0)
    features = db.Column(db.Text)

class Company(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    industry = db.Column(db.String(120))
    location = db.Column(db.String(120))
    description = db.Column(db.Text)
    job_roles = db.relationship('JobRole', backref='company', lazy=True)
    users = db.relationship('User', backref='company', lazy=True)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='hr')
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plan.id'), nullable=True)
    is_active_user = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plan = db.relationship('SubscriptionPlan', backref='users')
    resumes = db.relationship('ResumeRecord', backref='uploader', lazy=True)
    payments = db.relationship('PaymentRecord', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class JobRole(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(120))
    industry = db.Column(db.String(120))
    job_type = db.Column(db.String(80))
    experience_level = db.Column(db.String(80))
    salary_range = db.Column(db.String(80))
    location = db.Column(db.String(120))
    employment_type = db.Column(db.String(80))
    work_mode = db.Column(db.String(80))
    expected_skills = db.Column(db.Text)
    expected_project_signals = db.Column(db.Text)
    description = db.Column(db.Text)
    semantic_weight = db.Column(db.Float, default=0.55)
    skill_weight = db.Column(db.Float, default=0.25)
    project_weight = db.Column(db.Float, default=0.20)

    resumes = db.relationship('ResumeRecord', backref='job_role', lazy=True)

class ResumeRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    selected_role_id = db.Column(db.Integer, db.ForeignKey('job_role.id'), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    extracted_text = db.Column(db.Text)
    upload_count_snapshot = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    company = db.relationship('Company', backref='resume_records')
    screening_results = db.relationship('ScreeningResult', backref='resume_record', lazy=True, cascade='all, delete-orphan')

class ScreeningResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    resume_record_id = db.Column(db.Integer, db.ForeignKey('resume_record.id'), nullable=False)
    selected_role_id = db.Column(db.Integer, db.ForeignKey('job_role.id'), nullable=False)
    best_role_id = db.Column(db.Integer, db.ForeignKey('job_role.id'), nullable=True)
    final_score = db.Column(db.Float, default=0.0)
    semantic_score = db.Column(db.Float, default=0.0)
    skill_score = db.Column(db.Float, default=0.0)
    project_score = db.Column(db.Float, default=0.0)
    matched_skills = db.Column(db.Text)
    missing_skills = db.Column(db.Text)
    best_suited_role = db.Column(db.String(120))
    explanation = db.Column(db.Text)
    suggestions = db.Column(db.Text)
    why_suitable = db.Column(db.Text)
    rank_position = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    selected_role = db.relationship('JobRole', foreign_keys=[selected_role_id])
    best_role = db.relationship('JobRole', foreign_keys=[best_role_id])

class PaymentRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('subscription_plan.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    card_last4 = db.Column(db.String(4))
    cardholder_name = db.Column(db.String(120))
    status = db.Column(db.String(40), default='success')
    paid_at = db.Column(db.DateTime, default=datetime.utcnow)

    plan = db.relationship('SubscriptionPlan', backref='payments')
