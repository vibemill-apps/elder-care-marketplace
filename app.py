import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///nuns.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------- Models ----------
class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    contact_info = db.Column(db.String(100), nullable=True)
    posted_by = db.Column(db.String(50), nullable=False)
    posted_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='available')  # available, fulfilled
    interests = db.relationship('Interest', backref='item', lazy=True)

class Interest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    username = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ---------- Seed data ----------
def seed_items():
    if Item.query.first():
        return
    items = [
        {'title': 'Need a ride to the clinic', 'description': 'Sister Mary, age 78, needs transport to St. Joseph\'s Clinic every Tuesday. Can you help?', 'category': 'Transport', 'location': 'Kampala', 'contact_info': 'Call convent office', 'posted_by': 'Sister Agnes'},
        {'title': 'Volunteer English teacher wanted', 'description': 'We have 12 young nuns who need English lessons to help with their community work. Classes twice a week.', 'category': 'Teaching', 'location': 'Jinja', 'contact_info': 'Email convent@example.com', 'posted_by': 'Mother Superior'},
        {'title': 'Help with garden planting', 'description': 'Our vegetable garden needs pruning and new seeds. Any green thumbs?', 'category': 'Errands', 'location': 'Gulu', 'contact_info': 'Ask for Sister Grace at the gate', 'posted_by': 'Sister Grace'},
        {'title': 'Need a hand with grocery shopping', 'description': 'Elderly nuns cannot carry heavy bags. Looking for a weekly helper on Saturdays.', 'category': 'Errands', 'location': 'Entebbe', 'contact_info': 'Text 0700-123456', 'posted_by': 'Sister Catherine'},
        {'title': 'Companion for afternoon walks', 'description': 'Sister Elizabeth enjoys short walks but needs someone to accompany her for safety.', 'category': 'Companionship', 'location': 'Mbale', 'contact_info': 'Visit convent after 3pm', 'posted_by': 'Sister Elizabeth'},
        {'title': 'Tech support for old laptops', 'description': 'We have donated laptops that need software updates. Any tech-savvy volunteer?', 'category': 'Other', 'location': 'Kampala', 'contact_info': 'Contact via parish office', 'posted_by': 'Brother John'},
    ]
    for data in items:
        item = Item(**data)
        db.session.add(item)
    db.session.commit()

# ---------- Routes ----------
@app.before_request
def require_username():
    if request.endpoint and request.endpoint != 'static' and request.endpoint not in ('set_username',):
        if 'username' not in session:
            return redirect(url_for('set_username'))

@app.route('/set-username', methods=['GET', 'POST'])
def set_username():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        if username:
            session['username'] = username
            flash('Welcome, {}!'.format(username))
            return redirect(url_for('index'))
        else:
            flash('Please enter a name.')
    return render_template('set_username.html')

@app.route('/')
def index():
    category = request.args.get('category')
    search = request.args.get('q')
    query = Item.query.filter_by(status='available')
    if category:
        query = query.filter_by(category=category)
    if search:
        query = query.filter(Item.title.contains(search) | Item.description.contains(search))
    items = query.order_by(Item.posted_at.desc()).all()
    categories = db.session.query(Item.category).distinct().all()
    categories = [c[0] for c in categories]
    return render_template('index.html', items=items, categories=categories, current_category=category, search=search)

@app.route('/items/<int:item_id>')
def detail(item_id):
    item = Item.query.get_or_404(item_id)
    user_interested = Interest.query.filter_by(item_id=item.id, username=session['username']).first() is not None
    return render_template('detail.html', item=item, user_interested=user_interested)

@app.route('/items/<int:item_id>/interest', methods=['POST'])
def express_interest(item_id):
    item = Item.query.get_or_404(item_id)
    if item.status != 'available':
        flash('This listing is no longer available.')
        return redirect(url_for('detail', item_id=item_id))
    existing = Interest.query.filter_by(item_id=item_id, username=session['username']).first()
    if existing:
        flash('You already expressed interest.')
    else:
        interest = Interest(item_id=item_id, username=session['username'])
        db.session.add(interest)
        db.session.commit()
        flash('Interest recorded! The poster will be notified.')
    return redirect(url_for('detail', item_id=item_id))

@app.route('/items/<int:item_id>/fulfill', methods=['POST'])
def mark_fulfilled(item_id):
    item = Item.query.get_or_404(item_id)
    if item.posted_by != session['username']:
        flash('Only the original poster can mark as fulfilled.')
        return redirect(url_for('detail', item_id=item_id))
    if item.status == 'available':
        item.status = 'fulfilled'
        db.session.commit()
        flash('Listing marked as fulfilled. Thank you!')
    else:
        flash('Listing already fulfilled.')
    return redirect(url_for('detail', item_id=item_id))

@app.route('/post', methods=['GET', 'POST'])
def post_item():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        category = request.form.get('category', '').strip()
        location = request.form.get('location', '').strip()
        contact_info = request.form.get('contact_info', '').strip()
        if not title or not description or not category or not location:
            flash('Please fill in all required fields.')
            return render_template('post.html')
        item = Item(
            title=title,
            description=description,
            category=category,
            location=location,
            contact_info=contact_info,
            posted_by=session['username']
        )
        db.session.add(item)
        db.session.commit()
        flash('Your help request has been posted!')
        return redirect(url_for('detail', item_id=item.id))
    return render_template('post.html')

# ---------- Main ----------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_items()
    app.run(debug=True, host='0.0.0.0', port=5000)
# nudge
# good enough
# good enough
