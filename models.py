from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

# SQLAlchemy instance
db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')  # 'admin', 'support', 'user'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def is_admin(self):
        return self.role == 'admin'

    def is_support(self):
        return self.role == 'support'

class Issue(db.Model):
    __tablename__ = 'issues'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100), nullable=True)
    priority = db.Column(db.String(20), nullable=True)  # e.g., Low, Medium, High
    status = db.Column(db.String(20), default='Open')  # Open, In Progress, Resolved, Closed, Completed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    attachments = db.Column(db.String(500), nullable=True)
    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    # Admin completion metadata
    completed_at = db.Column(db.DateTime, nullable=True)
    completed_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    admin_comment = db.Column(db.Text, nullable=True)

    def mark_resolved(self):
        self.status = 'Resolved'
        self.resolved_at = datetime.utcnow()

    def mark_completed(self, admin_id, comment=None):
        self.status = 'Completed'
        self.completed_at = datetime.utcnow()
        self.completed_by = admin_id
        if comment:
            self.admin_comment = comment

class Comment(db.Model):
    __tablename__ = 'comments'
    id = db.Column(db.Integer, primary_key=True)
    issue_id = db.Column(db.Integer, db.ForeignKey('issues.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def author(self):
        return User.query.get(self.user_id)
