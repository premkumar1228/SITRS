from app import create_app
from models import db, User
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():
    db.create_all()
    if not User.query.filter_by(email='admin@example.com').first():
        admin = User(name='Admin User', email='admin@example.com', password=generate_password_hash('admin123'), role='admin')
        db.session.add(admin)
        db.session.commit()
        print('Admin user created: admin@example.com / admin123')
    else:
        print('Admin user already exists.')
