from flask import Flask, render_template, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SubmitField, PasswordField
from wtforms.validators import DataRequired, EqualTo, ValidationError
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'db.sqlite')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Configure Gemini API
# genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class Story(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    user = db.relationship('User', backref=db.backref('stories', lazy=True))
    pages = db.relationship('Page', backref='story', lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f'<Story {self.title}>'

class Page(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    page_number = db.Column(db.Integer, nullable=False)
    text = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(200), nullable=True)
    story_id = db.Column(db.Integer, db.ForeignKey('story.id'), nullable=False)

    def __repr__(self):
        return f'<Page {self.page_number} of Story {self.story_id}>'

# Forms
class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    password2 = PasswordField(
        'Repeat Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user is not None:
            raise ValidationError('Please use a different username.')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class StoryForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    prompt = TextAreaField('Prompt', validators=[DataRequired()])
    submit = SubmitField('Generate Story')

# Gemini API (mock for now)
def generate_story_from_prompt(prompt):
    # This is a mock function. In a real scenario, we would use:
    # model = genai.GenerativeModel('gemini-pro')
    # response = model.generate_content(f"Tell a 10-page story about {prompt}. Split each page with a newline.")
    # return response.text.strip().split('\n')
    story_text = [f"Page {i+1} of the story about {prompt}" for i in range(10)]
    return story_text

def generate_image_from_text(text):
    # This is a mock function. In a real scenario, we would use a text-to-image model.
    # For now, it returns a placeholder.
    return 'images/placeholder.png'

# Routes
@app.route('/')
def index():
    stories = Story.query.all()
    return render_template('index.html', stories=stories)

@app.route('/story/<int:story_id>')
def view_story(story_id):
    story = Story.query.get_or_404(story_id)
    return render_template('story.html', story=story)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Invalid username or password')
            return redirect(url_for('login'))
        login_user(user)
        return redirect(url_for('index'))
    return render_template('login.html', form=form)

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Congratulations, you are now a registered user!')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    form = StoryForm()
    if form.validate_on_submit():
        title = form.title.data
        prompt = form.prompt.data

        # Generate story
        story_pages_text = generate_story_from_prompt(prompt)

        # Create story object
        new_story = Story(title=title, prompt=prompt, user_id=current_user.id)
        db.session.add(new_story)
        db.session.commit()

        # Create page objects
        for i, page_text in enumerate(story_pages_text):
            image_url = generate_image_from_text(page_text)
            page = Page(page_number=i+1, text=page_text, image_url=image_url, story_id=new_story.id)
            db.session.add(page)

        db.session.commit()

        flash('Your story has been created!', 'success')
        return redirect(url_for('view_story', story_id=new_story.id))

    return render_template('create.html', form=form)

if __name__ == '__main__':
    app.run(debug=True)
