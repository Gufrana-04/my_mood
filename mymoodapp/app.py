from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
from datetime import datetime, timedelta
import random

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

DATABASE = 'journal.db'

motivational_quotes = {
    'Positive': ["Keep shining!", "Your smile is contagious!", "You are doing amazing!"],
    'Neutral': ["Every day is a new beginning.", "Take it slow.", "Even a neutral day is progress."],
    'Negative': ["Tough times don't last.", "You're stronger than you think.", "It's okay to feel low."]
}

mood_to_sentiment = {
    'Happy': 'Positive',
    'Excited': 'Positive',
    'Calm': 'Neutral',
    'Okay': 'Neutral',
    'Tired': 'Neutral',
    'Sad': 'Negative',
    'Angry': 'Negative',
    'Anxious': 'Negative'
}

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db_connection() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL)''')

        conn.execute('''CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user TEXT NOT NULL,
            date TEXT NOT NULL,
            mood TEXT NOT NULL,
            note TEXT NOT NULL,
            sentiment TEXT NOT NULL)''')
        conn.commit()

# ✅ Landing page logic
@app.route('/')
def index():
    if 'user' in session:
        return redirect(url_for('home'))
    return render_template('landing.html')

# ✅ Main mood logging page
@app.route('/home', methods=['GET', 'POST'])
def home():
    if 'user' not in session:
        return redirect(url_for('login'))

    username = session['user']
    summary = None
    quote = None

    if request.method == 'POST':
        mood = request.form.get('mood')
        note = request.form.get('note')

        if not mood or not note:
            flash('Please fill in all fields', 'danger')
            return redirect(url_for('home'))

        date = datetime.now().strftime("%Y-%m-%d")
        sentiment = mood_to_sentiment.get(mood, 'Neutral')
        quote = random.choice(motivational_quotes[sentiment])

        try:
            with get_db_connection() as conn:
                conn.execute(
                    'INSERT INTO journal_entries (user, date, mood, note, sentiment) VALUES (?, ?, ?, ?, ?)',
                    (username, date, mood, note, sentiment)
                )
                conn.commit()
            flash(f'Entry saved successfully! 💡 Your Motivation: {quote}', 'success')
        except sqlite3.Error:
            flash('Database error occurred. Please try again.', 'danger')

        return redirect(url_for('home'))

    try:
        with get_db_connection() as conn:
            # Streak count
            streak = 0
            for i in range(0, 100):
                check_date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                entry = conn.execute(
                    'SELECT 1 FROM journal_entries WHERE user = ? AND date = ?',
                    (username, check_date)
                ).fetchone()
                if entry:
                    streak += 1
                else:
                    break

            # Weekly sentiment data
            rows = conn.execute(
                'SELECT sentiment FROM journal_entries WHERE user = ? AND date >= date("now", "-6 days")',
                (username,)
            ).fetchall()

            # For calendar rendering
            raw_entries = conn.execute(
                'SELECT date, mood, sentiment FROM journal_entries WHERE user = ? ORDER BY date DESC',
                (username,)
            ).fetchall()

        calendar_entries = [
            {'date': row['date'], 'mood': row['mood'], 'sentiment': row['sentiment']}
            for row in raw_entries
        ]

        sentiments = [row['sentiment'] for row in rows]
        sentiment_data = {
            'Positive': sentiments.count('Positive'),
            'Neutral': sentiments.count('Neutral'),
            'Negative': sentiments.count('Negative')
        }

        if sentiment_data['Positive'] > 0:
            summary = f"You had {sentiment_data['Positive']} good day{'s' if sentiment_data['Positive'] != 1 else ''} this week! 💚"

        return render_template("home.html",
                               summary=summary,
                               sentiment_data=sentiment_data,
                               streak=streak,
                               calendar_entries=calendar_entries,
                               quote=quote)

    except sqlite3.Error:
        flash('Error loading your data. Please try again.', 'danger')
        return render_template("home.html")

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            flash('Please fill in all fields', 'danger')
            return redirect(url_for('signup'))

        try:
            with get_db_connection() as conn:
                conn.execute(
                    'INSERT INTO users (username, password) VALUES (?, ?)',
                    (username, password)
                )
                conn.commit()
            flash('Signup successful. Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists.', 'danger')
        except sqlite3.Error:
            flash('Registration failed. Please try again.', 'danger')

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            flash('Please fill in all fields', 'danger')
            return redirect(url_for('login'))

        try:
            with get_db_connection() as conn:
                user = conn.execute(
                    'SELECT * FROM users WHERE username = ? AND password = ?',
                    (username, password)
                ).fetchone()

            if user:
                session['user'] = username
                flash('Login successful!', 'success')
                return redirect(url_for('home'))
            else:
                flash('Invalid credentials.', 'danger')
        except sqlite3.Error:
            flash('Login failed. Please try again.', 'danger')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

@app.route('/history')
def history():
    if 'user' not in session:
        return redirect(url_for('login'))

    username = session['user']
    try:
        with get_db_connection() as conn:
            entries = conn.execute(
                'SELECT date, mood, sentiment FROM journal_entries WHERE user = ? ORDER BY date DESC',
                (username,)
            ).fetchall()
        return render_template('history.html', entries=entries)
    except sqlite3.Error:
        flash('Error loading history. Please try again.', 'danger')
        return render_template('history.html', entries=[])

@app.route('/chat', methods=['POST'])
def chat():
    user_message = request.json.get("message", "").strip().lower()

    if not user_message:
        return jsonify({"reply": "Please say something so I can help!"})

    if any(greet in user_message for greet in ["hi", "hello", "hey", "yo", "hola"]):
        reply = random.choice(["Hey there!", "Hello! 😊", "Hi! How are you feeling today?", "Yo! What’s up?"])
    elif any(farewell in user_message for farewell in ["bye", "see you", "good night", "talk later"]):
        reply = random.choice(["Take care!", "Goodbye! Stay strong 💪", "See you again soon!", "Rest well!"])
    elif "thank" in user_message:
        reply = random.choice(["You're welcome! 🤗", "Happy to help!", "Anytime!"])
    elif "sad" in user_message or "depressed" in user_message:
        reply = "I'm really sorry you're feeling this way. I'm here to listen if you want to share more."
    elif "happy" in user_message or "great" in user_message or "joy" in user_message:
        reply = "That's awesome! Keep smiling 😊"
    elif "angry" in user_message:
        reply = "It's okay to feel angry. Want to talk about what triggered it?"
    elif "anxious" in user_message or "worried" in user_message or "panic" in user_message:
        reply = "Take a deep breath. You're doing your best. Would you like to do a calming activity?"
    elif "tired" in user_message or "exhausted" in user_message:
        reply = "Sounds like you need some rest. Don’t forget to take breaks!"
    elif "lonely" in user_message or "alone" in user_message:
        reply = "You’re not alone. I'm always here to talk. Want to tell me more?"
    elif "how are you" in user_message:
        reply = "I'm just a bot, but I'm here to make *you* feel better! 😊"
    elif "who are you" in user_message:
        reply = "I'm MyMoodBot, your personal mental wellness companion 🤖"
    elif "what can you do" in user_message or "help" in user_message:
        reply = "I can chat with you, track your mood, and share motivational quotes!"
    elif "motivate" in user_message or "motivation" in user_message or "inspire" in user_message:
        reply = random.choice(motivational_quotes['Positive'])
    elif user_message in ["ok", "okay", "cool", "nice", "bruh", "hmm", "hm"]:
        reply = random.choice(["😄", "Alright!", "Gotcha!", "I'm here!"])
    elif "bored" in user_message or "nothing to do" in user_message or "i'm bored" in user_message:
        reply = (
            "Here are a few things you could try:\n"
            "🎨 Draw or doodle something\n"
            "📖 Read a short story or blog\n"
            "🎵 Listen to your favorite music\n"
            "🚶‍♂️ Take a 10-minute walk\n"
            "🧘 Try a short meditation\n"
            "🍿 Watch a light comedy video\n"
            "Let me know if you'd like more ideas!"
        )
    else:
        reply = "Hmm... I'm still learning. Could you rephrase that?"

    return jsonify({"reply": reply})

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
