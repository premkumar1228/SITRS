import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import pkgutil
import importlib.util
# Compatibility shim: Python 3.14 removed pkgutil.get_loader; some Flask internals expect it.
if not hasattr(pkgutil, 'get_loader'):
    def _compat_get_loader(name):
        # avoid calling importlib for '__main__' (find_spec('__main__') can raise ValueError)
        try:
            if name == '__main__':
                return None
            spec = importlib.util.find_spec(name)
        except (ValueError, Exception):
            return None
        return getattr(spec, 'loader', None) if spec else None
    pkgutil.get_loader = _compat_get_loader

from config import SQLALCHEMY_DATABASE_URI, SQLALCHEMY_TRACK_MODIFICATIONS, SECRET_KEY, UPLOAD_FOLDER, ALLOWED_EXTENSIONS, GEMINI_API_KEY, GEMINI_API_URL, MAIL_SERVER, MAIL_USERNAME
import sys
# Models import may fail if not running inside the project's venv or dependencies are missing. Provide helpful guidance.
try:
    from models import db, User, Issue, Comment
except ModuleNotFoundError as e:
    print(f"Missing package: {e.name}")
    print("It looks like required packages are not installed in the current Python environment.")
    print("Please run the app using the project's virtual environment (recommended: `.venv`, fallback: `venv`):")
    print(r"  .\\.venv\\Scripts\\Activate.ps1  # PowerShell (preferred)")
    print(r"  .\\venv\\Scripts\\Activate.ps1   # PowerShell (alternative)")
    print(r"  .\\.venv\\Scripts\\activate.bat   # cmd")
    print(r"  .\\venv\\Scripts\\activate.bat    # cmd")
    print("Or run using the venv python executable:")
    print(r"  .\\.venv\\Scripts\\python.exe app.py")
    print(r"  .\\venv\\Scripts\\python.exe app.py")
    print("To create a venv and install dependencies quickly (recommended):")
    print("  python -m venv .venv")
    print(r"  .\\.venv\\Scripts\\Activate.ps1")
    print(r"  pip install -r requirements-lite.txt  # fast - excludes heavy ML packages")
    print("")
    print("If you need full ML features (scikit-learn/pandas/nltk) install: ")
    print(r"  pip install -r requirements.txt  # may require build tools on Windows")
    sys.exit(1)

from ai_model import predict, load_model
from email_utils import send_email


def create_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = SQLALCHEMY_TRACK_MODIFICATIONS
    app.config['SECRET_KEY'] = SECRET_KEY
    app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

    db.init_app(app)
    # DB migrations support
    try:
        from flask_migrate import Migrate
        Migrate(app, db)
    except Exception:
        # Flask-Migrate is optional in dev; install via requirements if needed
        pass

    # ensure upload folder
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Startup info
    if GEMINI_API_KEY:
        print('Gemini API key detected. LLM predictions will be attempted when GEMINI_API_URL is provided.')
    else:
        print('No Gemini API key found. Using local model only.')

    @app.route('/health')
    def health():
        model_present = load_model() is not None
        return jsonify({'status': 'ok', 'model_present': model_present})

    @app.route('/favicon.ico')
    def favicon():
        # No favicon provided; return 204 No Content to avoid 404 spam in logs
        return '', 204

    @app.errorhandler(404)
    def page_not_found(e):
        # Friendly 404 page with the requested path
        return render_template('404.html', path=request.path), 404

    @app.errorhandler(500)
    def server_error(e):
        # Generic 500 error page
        return render_template('500.html', error=str(e)), 500

    @app.context_processor
    def inject_user():
        user = None
        if 'user_id' in session:
            user = User.query.get(session['user_id'])
        return dict(current_user=user)

    # --- Auth routes ---
    @app.route('/')
    def index():
        if 'user_id' in session:
            return redirect(url_for('issues'))
        return redirect(url_for('login'))

    @app.route('/register', methods=['GET'])
    def register():
        # registration landing page - choose employee or IT support
        return render_template('register.html')

    @app.route('/register/employee', methods=['GET', 'POST'])
    def register_employee():
        if request.method == 'POST':
            name = request.form['name']
            email = request.form['email']
            password = request.form['password']
            if User.query.filter_by(email=email).first():
                flash('Email already registered', 'danger')
                return redirect(url_for('register_employee'))
            user = User(name=name, email=email, password=generate_password_hash(password), role='user')
            db.session.add(user)
            db.session.commit()
            flash('Employee registered successfully. Please login.', 'success')
            return redirect(url_for('login'))
        return render_template('register_employee.html')

    @app.route('/register/support', methods=['GET', 'POST'])
    def register_support():
        if request.method == 'POST':
            name = request.form['name']
            email = request.form['email']
            password = request.form['password']
            if User.query.filter_by(email=email).first():
                flash('Email already registered', 'danger')
                return redirect(url_for('register_support'))
            # IT support registrations require admin/manager approval
            user = User(name=name, email=email, password=generate_password_hash(password), role='staff_pending')
            db.session.add(user)
            db.session.commit()
            flash('IT Support registration submitted. Waiting for system admin approval.', 'info')
            return redirect(url_for('login'))
        return render_template('register_support.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form['email']
            password = request.form['password']
            user = User.query.filter_by(email=email).first()
            if user and check_password_hash(user.password, password):
                session['user_id'] = user.id
                if user.role == 'staff_pending':
                    flash('Your IT support account is awaiting admin approval. You can log in but will not have support privileges until approved.', 'warning')
                else:
                    flash('Logged in successfully', 'success')
                return redirect(url_for('issues'))
            flash('Invalid credentials', 'danger')
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        flash('Logged out', 'info')
        return redirect(url_for('login'))

    # --- Utilities ---
    def allowed_file(filename):
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

    def login_required(f):
        from functools import wraps
        @wraps(f)
        def decorated(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please login to access this page.', 'warning')
                return redirect(url_for('login'))
            user = User.query.get(session['user_id'])
            if not user:
                session.clear()
                flash('Session expired or invalid. Please login again.', 'warning')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated

    def roles_required(*roles):
        from functools import wraps
        def wrapper(f):
            @wraps(f)
            def decorated(*args, **kwargs):
                user = User.query.get(session.get('user_id'))
                if user is None or user.role not in roles:
                    flash('Access denied.', 'danger')
                    return redirect(url_for('issues'))
                return f(*args, **kwargs)
            return decorated
        return wrapper

    # --- Issue routes ---
    @app.route('/submit', methods=['GET', 'POST'])
    @login_required
    def submit_issue():
        if request.method == 'POST':
            title = request.form['title']
            description = request.form['description']
            category = request.form.get('category') or None
            priority = request.form.get('priority') or None

            attachments_list = []
            files = request.files.getlist('attachments')
            for file in files:
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"{datetime.utcnow().timestamp()}_{file.filename}")
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    attachments_list.append(filename)

            attachments = ','.join(attachments_list) if attachments_list else None

            # If category or priority missing, use AI predict
            if not category or not priority:
                cat, pr = predict(description)
                category = category or cat
                priority = priority or pr

            issue = Issue(
                title=title,
                description=description,
                category=category,
                priority=priority,
                status='Open',
                attachments=attachments,
                created_by=session['user_id']
            )
            db.session.add(issue)
            db.session.commit()
            flash('Issue submitted successfully', 'success')
            return redirect(url_for('issues'))
        return render_template('submit_issue.html')

    @app.route('/predict', methods=['POST'])
    @login_required
    def predict_route():
        data = request.json or {}
        text = data.get('text', '')
        cat, pr = predict(text)
        return jsonify({'category': cat, 'priority': pr})

    @app.route('/issues')
    @login_required
    def issues():
        user = User.query.get(session['user_id'])
        if user.is_admin() or user.is_support():
            issues = Issue.query.order_by(Issue.created_at.desc()).all()
        else:
            issues = Issue.query.filter_by(created_by=user.id).order_by(Issue.created_at.desc()).all()
        return render_template('issues.html', issues=issues)

    @app.route('/issue/<int:issue_id>')
    @login_required
    def issue_detail(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        assignee = User.query.get(issue.assigned_to) if issue.assigned_to else None
        creator = User.query.get(issue.created_by)
        support_users = User.query.filter_by(role='support').all()
        completed_by_name = None
        if issue.completed_by:
            u = User.query.get(issue.completed_by)
            completed_by_name = u.name if u else None
        # fetch comments (remarks)
        comments = []
        try:
            comments = Comment.query.filter_by(issue_id=issue.id).order_by(Comment.created_at.asc()).all()
        except Exception:
            # If comments table/migration missing, ignore gracefully
            comments = []
        return render_template('issue_detail.html', issue=issue, assignee=assignee, creator=creator, support_users=support_users, completed_by_name=completed_by_name, comments=comments)

    @app.route('/issue/<int:issue_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_issue(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        if user.id != issue.created_by and not user.is_admin():
            flash('Not authorized to edit this issue.', 'danger')
            return redirect(url_for('issues'))
        if request.method == 'POST':
            issue.title = request.form['title']
            issue.description = request.form['description']
            issue.category = request.form.get('category')
            issue.priority = request.form.get('priority')
            db.session.commit()
            flash('Issue updated.', 'success')
            return redirect(url_for('issue_detail', issue_id=issue.id))
        return render_template('edit_issue.html', issue=issue)

    # delete_issue is implemented later to restrict deletion to admin only (Manager/Admin)
    @app.route('/issue/<int:issue_id>/assign', methods=['POST'])
    @login_required
    def assign_issue(issue_id):
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can assign issues.', 'danger')
            return redirect(url_for('issues'))
        issue = Issue.query.get_or_404(issue_id)
        assignee_id = request.form.get('assignee')
        if assignee_id:
            issue.assigned_to = int(assignee_id)
            db.session.commit()
            assignee = User.query.get(int(assignee_id))
            # send email
            send_email(assignee.email, f'Issue assigned: {issue.title}', f'You have been assigned issue #{issue.id}: {issue.title}')
            flash('Issue assigned.', 'success')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/issue/<int:issue_id>/resolve', methods=['POST'])
    @login_required
    def resolve_issue(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        # Allow assigned support or the creator to mark resolved
        if not (user.id == issue.created_by or user.is_support() or user.is_admin()):
            flash('Not authorized to mark resolved.', 'danger')
            return redirect(url_for('issue_detail', issue_id=issue.id))

        files = request.files.getlist('proofs')
        added = []
        for f in files:
            if f and allowed_file(f.filename):
                filename = secure_filename(f"proof_{datetime.utcnow().timestamp()}_{f.filename}")
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                added.append(filename)
        if added:
            if issue.attachments:
                issue.attachments = issue.attachments + ',' + ','.join(added)
            else:
                issue.attachments = ','.join(added)
        issue.status = 'Resolved'
        issue.resolved_at = datetime.utcnow()
        db.session.commit()
        # notify creator and admin
        creator = User.query.get(issue.created_by)
        admins = User.query.filter_by(role='admin').all()
        send_email(creator.email, f'Issue resolved by {user.name}: {issue.title}', f'Issue #{issue.id} marked Resolved by {user.name}.')
        for a in admins:
            send_email(a.email, f'Issue resolved: {issue.title}', f'Issue #{issue.id} was marked Resolved by {user.name}.')
        flash('Issue marked as Resolved and proofs uploaded.', 'success')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/issue/<int:issue_id>/comment', methods=['POST'])
    @login_required
    def add_comment(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        # Only IT support and admin can add remarks
        if not (user.is_support() or user.is_admin()):
            flash('Only IT support or admin can add remarks.', 'danger')
            return redirect(url_for('issue_detail', issue_id=issue.id))
        content = request.form.get('content', '').strip()
        if not content:
            flash('Remark cannot be empty.', 'warning')
            return redirect(url_for('issue_detail', issue_id=issue.id))
        try:
            c = Comment(issue_id=issue.id, user_id=user.id, content=content)
            db.session.add(c)
            db.session.commit()
            flash('Remark added.', 'success')
        except Exception as e:
            flash('Failed to add remark.', 'danger')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/issue/<int:issue_id>/delete', methods=['POST'])
    @login_required
    def delete_issue(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        # Only admin (Manager) can delete issues
        if not user.is_admin():
            flash('Only admin can delete issues.', 'danger')
            return redirect(url_for('issues'))
        db.session.delete(issue)
        db.session.commit()
        flash('Issue deleted.', 'info')
        return redirect(url_for('issues'))

        files = request.files.getlist('proofs')
        added = []
        for f in files:
            if f and allowed_file(f.filename):
                filename = secure_filename(f"proof_{datetime.utcnow().timestamp()}_{f.filename}")
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                added.append(filename)
        if added:
            if issue.attachments:
                issue.attachments = issue.attachments + ',' + ','.join(added)
            else:
                issue.attachments = ','.join(added)
        issue.status = 'Resolved'
        issue.resolved_at = datetime.utcnow()
        db.session.commit()
        # notify creator and admin
        creator = User.query.get(issue.created_by)
        admins = User.query.filter_by(role='admin').all()
        send_email(creator.email, f'Issue resolved by {user.name}: {issue.title}', f'Issue #{issue.id} marked Resolved by {user.name}.')
        for a in admins:
            send_email(a.email, f'Issue resolved: {issue.title}', f'Issue #{issue.id} was marked Resolved by {user.name}.')
        flash('Issue marked as Resolved and proofs uploaded.', 'success')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/issue/<int:issue_id>/status', methods=['POST'])
    @login_required
    def change_status(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        status = request.form.get('status')
        if status:
            # Only admin can mark Completed
            if status == 'Completed' and not user.is_admin():
                flash('Only admin can mark an issue as Completed.', 'danger')
                return redirect(url_for('issue_detail', issue_id=issue.id))
            # In Progress -> only IT support/admin or assigned employee
            if status == 'In Progress' and not (user.is_admin() or user.is_support() or (issue.assigned_to and user.id == issue.assigned_to)):
                flash('Only IT support or assignee can mark In Progress.', 'danger')
                return redirect(url_for('issue_detail', issue_id=issue.id))
            # Resolved -> allow support, assigned, creator, admin
            if status == 'Resolved' and not (user.is_admin() or user.is_support() or user.id == issue.assigned_to or user.id == issue.created_by):
                flash('Not authorized to mark Resolved.', 'danger')
                return redirect(url_for('issue_detail', issue_id=issue.id))
            # Open/Closed -> allow creator or admin
            if status in ('Open', 'Closed') and not (user.is_admin() or user.id == issue.created_by):
                flash('Not authorized to change to that status.', 'danger')
                return redirect(url_for('issue_detail', issue_id=issue.id))

            issue.status = status
            if status == 'Resolved' and not issue.resolved_at:
                issue.resolved_at = datetime.utcnow()
            if status == 'Completed':
                # notify creator
                creator = User.query.get(issue.created_by)
                send_email(creator.email, f'Issue completed: {issue.title}', f'Your issue #{issue.id} has been completed by admin.')
            db.session.commit()
            flash('Status updated.', 'success')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/issue/<int:issue_id>/complete', methods=['POST'])
    @login_required
    def complete_issue(issue_id):
        issue = Issue.query.get_or_404(issue_id)
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can mark Completed.', 'danger')
            return redirect(url_for('issue_detail', issue_id=issue.id))
        comment = request.form.get('admin_comment')
        issue.mark_completed(user.id, comment)
        db.session.commit()
        creator = User.query.get(issue.created_by)
        send_email(creator.email, f'Issue completed: {issue.title}', f'Your issue #{issue.id} has been completed by admin.\n\nAdmin note:\n{comment or "(no note)"}')
        flash('Issue marked as Completed.', 'success')
        return redirect(url_for('issue_detail', issue_id=issue.id))

    @app.route('/admin/add_issue', methods=['GET', 'POST'])
    @login_required
    def admin_add_issue():
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can add issues on behalf of users.', 'danger')
            return redirect(url_for('issues'))
        if request.method == 'POST':
            title = request.form['title']
            description = request.form['description']
            category = request.form.get('category') or None
            priority = request.form.get('priority') or None
            created_by = int(request.form.get('created_by') or user.id)
            assignee = request.form.get('assignee')

            attachments_list = []
            files = request.files.getlist('attachments')
            for file in files:
                if file and allowed_file(file.filename):
                    filename = secure_filename(f"{datetime.utcnow().timestamp()}_{file.filename}")
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    attachments_list.append(filename)
            attachments = ','.join(attachments_list) if attachments_list else None

            issue = Issue(
                title=title,
                description=description,
                category=category,
                priority=priority,
                status='Open',
                attachments=attachments,
                created_by=created_by,
                assigned_to=int(assignee) if assignee else None
            )
            db.session.add(issue)
            db.session.commit()
            flash('Issue created successfully.', 'success')
            return redirect(url_for('issue_detail', issue_id=issue.id))
        users = User.query.all()
        supports = User.query.filter_by(role='support').all()
        return render_template('add_issue.html', users=users, supports=supports)

    @app.route('/uploads/<filename>')
    @login_required
    def uploaded_file(filename):
        return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

    # --- Admin Dashboard ---
    @app.route('/dashboard')
    @login_required
    def dashboard():
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can view dashboard.', 'danger')
            return redirect(url_for('issues'))
        # analytics
        issues = Issue.query.all()
        total = len(issues)
        per_category = {}
        pending = 0
        resolution_times = []
        for it in issues:
            per_category[it.category or 'Uncategorized'] = per_category.get(it.category or 'Uncategorized', 0) + 1
            if it.status in ('Open', 'In Progress'):
                pending += 1
            if it.resolved_at:
                delta = (it.resolved_at - it.created_at).total_seconds() / 3600.0  # hours
                resolution_times.append(delta)
        avg_res_hours = (sum(resolution_times) / len(resolution_times)) if resolution_times else None
        return render_template('dashboard.html', total=total, per_category=per_category, pending=pending, avg_res_hours=avg_res_hours)

    @app.route('/admin/config')
    @login_required
    def admin_config():
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can view this page.', 'danger')
            return redirect(url_for('issues'))
        cfg = {
            'mail_server': MAIL_SERVER,
            'mail_username': MAIL_USERNAME and (MAIL_USERNAME[:3] + '...' + MAIL_USERNAME.split('@')[-1]) or 'N/A',
            'gemini_present': bool(GEMINI_API_KEY),
            'gemini_url': GEMINI_API_URL or 'Not configured'
        }
        return render_template('admin_config.html', cfg=cfg)

    @app.route('/admin/users')
    @login_required
    def admin_users():
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can view this page.', 'danger')
            return redirect(url_for('issues'))
        pending = User.query.filter_by(role='staff_pending').order_by(User.created_at.desc()).all()
        return render_template('admin_users.html', pending=pending)

    @app.route('/admin/approve_user/<int:user_id>', methods=['POST'])
    @login_required
    def approve_user(user_id):
        user = User.query.get(session['user_id'])
        if not user.is_admin():
            flash('Only admin can do that.', 'danger')
            return redirect(url_for('issues'))
        u = User.query.get_or_404(user_id)
        if u.role == 'staff_pending':
            u.role = 'support'
            db.session.commit()
            flash(f'User {u.email} approved as IT Support.', 'success')
        return redirect(url_for('admin_users'))

    return app


if __name__ == '__main__':
    app = create_app()
    # Disable reloader to avoid import complications when running as a script
    app.run(debug=True, use_reloader=False)
