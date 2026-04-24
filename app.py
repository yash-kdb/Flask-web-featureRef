from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os


app = Flask(__name__, template_folder='templates')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-in-prod')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///featureref.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

print(os.path.abspath(app.template_folder))

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'


# ── Models ────────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(80), unique=True, nullable=False)
    features = db.relationship('Feature', backref='category', lazy=True)


class Feature(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    summary = db.Column(db.String(300))
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='stable')  # stable, beta, deprecated
    version_added = db.Column(db.String(20))
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── Helpers ───────────────────────────────────────────────────────────────────

def slugify(text):
    import re
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text


# ── Auth Routes ───────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if not username or not email or not password:
            flash('All fields are required.', 'error')
        elif User.query.filter_by(username=username).first():
            flash('Username already taken.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
        else:
            # First user becomes admin
            is_admin = User.query.count() == 0
            user = User(username=username, email=email, is_admin=is_admin)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash('Invalid username or password.', 'error')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))


# ── Public Routes ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    categories = Category.query.all()
    recent = Feature.query.order_by(Feature.updated_at.desc()).limit(6).all()
    total = Feature.query.count()
    return render_template('index.html', categories=categories, recent=recent, total=total)


@app.route('/features')
def features():
    q = request.args.get('q', '').strip()
    cat = request.args.get('category', '')
    status = request.args.get('status', '')

    query = Feature.query
    if q:
        query = query.filter(
            db.or_(Feature.title.ilike(f'%{q}%'), Feature.summary.ilike(f'%{q}%'))
        )
    if cat:
        category = Category.query.filter_by(slug=cat).first()
        if category:
            query = query.filter_by(category_id=category.id)
    if status:
        query = query.filter_by(status=status)

    features_list = query.order_by(Feature.title).all()
    categories = Category.query.all()
    return render_template('features.html', features=features_list, categories=categories,
                           q=q, active_cat=cat, active_status=status)


@app.route('/features/<slug>')
def feature_detail(slug):
    feature = Feature.query.filter_by(slug=slug).first_or_404()
    return render_template('feature_detail.html', feature=feature)


# ── Search API ────────────────────────────────────────────────────────────────

@app.route('/api/search')
def api_search():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    results = Feature.query.filter(
        db.or_(Feature.title.ilike(f'%{q}%'), Feature.summary.ilike(f'%{q}%'))
    ).limit(8).all()
    return jsonify([{'title': f.title, 'slug': f.slug, 'summary': f.summary, 'status': f.status} for f in results])


# ── Admin Routes ──────────────────────────────────────────────────────────────

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Admin access required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


@app.route('/admin')
@login_required
@admin_required
def admin():
    features_list = Feature.query.order_by(Feature.updated_at.desc()).all()
    categories = Category.query.all()
    users = User.query.all()
    return render_template('admin.html', features=features_list, categories=categories, users=users)


@app.route('/admin/feature/new', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_new_feature():
    categories = Category.query.all()
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        if not title:
            flash('Title is required.', 'error')
        else:
            slug = slugify(title)
            # Ensure unique slug
            base, n = slug, 1
            while Feature.query.filter_by(slug=slug).first():
                slug = f"{base}-{n}"; n += 1
            feature = Feature(
                title=title,
                slug=slug,
                summary=request.form.get('summary', '').strip(),
                description=request.form.get('description', '').strip(),
                status=request.form.get('status', 'stable'),
                version_added=request.form.get('version_added', '').strip(),
                category_id=request.form.get('category_id') or None,
                created_by=current_user.id
            )
            db.session.add(feature)
            db.session.commit()
            flash(f'Feature "{title}" created.', 'success')
            return redirect(url_for('admin'))
    return render_template('admin_feature_form.html', feature=None, categories=categories)


@app.route('/admin/feature/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_edit_feature(id):
    feature = Feature.query.get_or_404(id)
    categories = Category.query.all()
    if request.method == 'POST':
        feature.title = request.form.get('title', '').strip()
        feature.summary = request.form.get('summary', '').strip()
        feature.description = request.form.get('description', '').strip()
        feature.status = request.form.get('status', 'stable')
        feature.version_added = request.form.get('version_added', '').strip()
        feature.category_id = request.form.get('category_id') or None
        feature.updated_at = datetime.utcnow()
        db.session.commit()
        flash('Feature updated.', 'success')
        return redirect(url_for('admin'))
    return render_template('admin_feature_form.html', feature=feature, categories=categories)


@app.route('/admin/feature/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_feature(id):
    feature = Feature.query.get_or_404(id)
    db.session.delete(feature)
    db.session.commit()
    flash('Feature deleted.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/category/new', methods=['POST'])
@login_required
@admin_required
def admin_new_category():
    name = request.form.get('name', '').strip()
    if name:
        slug = slugify(name)
        if not Category.query.filter_by(slug=slug).first():
            db.session.add(Category(name=name, slug=slug))
            db.session.commit()
            flash(f'Category "{name}" created.', 'success')
        else:
            flash('Category already exists.', 'error')
    return redirect(url_for('admin'))


@app.route('/admin/category/<int:id>/delete', methods=['POST'])
@login_required
@admin_required
def admin_delete_category(id):
    cat = Category.query.get_or_404(id)
    db.session.delete(cat)
    db.session.commit()
    flash('Category deleted.', 'success')
    return redirect(url_for('admin'))


# ── Init ──────────────────────────────────────────────────────────────────────

def init_db():
    with app.app_context():
        db.create_all()


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
