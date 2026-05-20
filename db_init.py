from models import db, User, Issue
from app import create_app
from werkzeug.security import generate_password_hash

app = create_app()

sample_users = [
    {'name': 'Admin User', 'email': 'admin@example.com', 'password': 'admin123', 'role': 'admin'},
    {'name': 'IT Support Specialist', 'email': 'support@example.com', 'password': 'support123', 'role': 'support'},
    {'name': 'IT Support 2', 'email': 'support2@example.com', 'password': 'support123', 'role': 'support'},
    {'name': 'IT Support 3', 'email': 'support3@example.com', 'password': 'support123', 'role': 'support'},
    {'name': 'IT Support 4', 'email': 'support4@example.com', 'password': 'support123', 'role': 'support'},
    {'name': 'Employee One', 'email': 'employee1@example.com', 'password': 'employee123', 'role': 'user'},
    {'name': 'Employee Two', 'email': 'employee2@example.com', 'password': 'employee123', 'role': 'user'},
]

sample_issues = [
    {'title': 'Cannot connect to Enterprise VPN', 'description': 'VPN disconnects frequently from home network.', 'category': 'Network', 'priority': 'High', 'status': 'Open'},
    {'title': 'HR portal login failure', 'description': 'Unable to login to HR portal with valid Active Directory credentials.', 'category': 'Authentication', 'priority': 'Medium', 'status': 'Open'},
    {'title': 'Monitor not working at Desk 14', 'description': 'External monitor displays no signal when plugged into docking station.', 'category': 'Hardware', 'priority': 'Low', 'status': 'Open'},
]

with app.app_context():
    db.drop_all()
    db.create_all()

    for u in sample_users:
        user = User(
            name=u['name'],
            email=u['email'],
            password=generate_password_hash(u['password']),
            role=u['role']
        )
        db.session.add(user)
    db.session.commit()

    # Add sample issues
    admin = User.query.filter_by(email='admin@example.com').first()
    employee = User.query.filter_by(email='employee1@example.com').first()

    for it in sample_issues:
        issue = Issue(
            title=it['title'],
            description=it['description'],
            category=it['category'],
            priority=it['priority'],
            status=it['status'],
            created_by=employee.id
        )
        db.session.add(issue)
    db.session.commit()

    # Add one completed issue as demo
    demo_issue = Issue(
        title='Completed: Replace faulty monitor cable',
        description='Display cable was replaced by IT support and tested.',
        category='Hardware',
        priority='Low',
        status='Completed',
        created_by=employee.id
    )
    db.session.add(demo_issue)
    db.session.commit()
    # mark completed by admin
    demo_issue.mark_completed(admin.id, 'Replaced bulb and verified projection. Closed.')
    db.session.commit()

print('Database initialized with sample data.')
