from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash
from datetime import datetime, timedelta
import json
import hashlib
import os

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

# In-memory user database (in production, use a real database)
users_db = {}
user_data = {}

# Default data structure for new users
def create_user_data():
    return {
        'workouts': [],
        'goals': [],
        'meals': [],
        'user_stats': {
            'workout_streak': 0,
            'meal_streak': 0,
            'last_workout_date': None,
            'last_meal_date': None,
            'total_workouts': 0,
            'total_calories_logged': 0,
            'badges': []
        },
        'achievements': [
            {"name": "First Workout", "description": "Complete your first workout", "unlocked": False},
            {"name": "Consistency King", "description": "Log 5 workouts", "unlocked": False},
            {"name": "Heavy Lifter", "description": "Lift over 100 lbs in any exercise", "unlocked": False},
            {"name": "Rep Master", "description": "Complete 50+ reps in a single exercise", "unlocked": False},
            {"name": "Calorie Counter", "description": "Log 1000+ calories", "unlocked": False},
            {"name": "Week Warrior", "description": "7-day workout streak", "unlocked": False}
        ],
        'weekly_challenges': [
            {"name": "Strength Week", "description": "Complete 5 strength workouts", "progress": 0, "target": 5, "reward": "Strength Badge"},
            {"name": "Calorie Crusher", "description": "Log 7000 calories this week", "progress": 0, "target": 7000, "reward": "Nutrition Badge"},
            {"name": "Consistency Champion", "description": "Log activity 7 days in a row", "progress": 0, "target": 7, "reward": "Streak Badge"}
        ]
    }

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_current_user_data():
    if 'user_id' not in session:
        return None
    user_id = session['user_id']
    if user_id not in user_data:
        user_data[user_id] = create_user_data()
    return user_data[user_id]

def calculate_streaks(data):
    today = datetime.now().date()
    
    # Calculate workout streak
    if data['workouts']:
        last_workout = datetime.strptime(data['workouts'][-1]['date'], "%Y-%m-%d %H:%M").date()
        if last_workout == today:
            data['user_stats']['workout_streak'] = max(data['user_stats']['workout_streak'], 1)
        elif last_workout == today - timedelta(days=1):
            data['user_stats']['workout_streak'] += 1
        else:
            data['user_stats']['workout_streak'] = 0
    
    # Calculate meal streak
    if data['meals']:
        last_meal = datetime.strptime(data['meals'][-1]['date'], "%Y-%m-%d %H:%M").date()
        if last_meal == today:
            data['user_stats']['meal_streak'] = max(data['user_stats']['meal_streak'], 1)
        elif last_meal == today - timedelta(days=1):
            data['user_stats']['meal_streak'] += 1
        else:
            data['user_stats']['meal_streak'] = 0

def check_badges(data):
    # Streak badges
    if data['user_stats']['workout_streak'] >= 7 and "7-Day Streak" not in data['user_stats']['badges']:
        data['user_stats']['badges'].append("7-Day Streak")
    
    if data['user_stats']['workout_streak'] >= 30 and "30-Day Streak" not in data['user_stats']['badges']:
        data['user_stats']['badges'].append("30-Day Streak")
    
    if data['user_stats']['total_workouts'] >= 50 and "Workout Master" not in data['user_stats']['badges']:
        data['user_stats']['badges'].append("Workout Master")

def get_recommendations(data):
    recommendations = []
    
    if not data['workouts']:
        recommendations.append({
            "type": "workout",
            "title": "Start Your Journey",
            "description": "Begin with 20 minutes of light cardio or bodyweight exercises"
        })
    else:
        last_exercises = [w['exercise'].lower() for w in data['workouts'][-3:]]
        if 'cardio' not in ' '.join(last_exercises):
            recommendations.append({
                "type": "workout",
                "title": "Add Some Cardio",
                "description": "Try 30 minutes of running, cycling, or swimming for heart health"
            })
        
        if 'strength' not in ' '.join(last_exercises) and 'weight' not in ' '.join(last_exercises):
            recommendations.append({
                "type": "workout",
                "title": "Strength Training",
                "description": "Include resistance exercises to build muscle and bone density"
            })
    
    if data['user_stats']['total_calories_logged'] < 1500:
        recommendations.append({
            "type": "nutrition",
            "title": "Fuel Your Body",
            "description": "Aim for balanced meals with protein, healthy fats, and complex carbs"
        })
    
    return recommendations

def update_challenges(data):
    # Update strength week challenge
    strength_workouts = len([w for w in data['workouts'] if 'strength' in w['exercise'].lower() or 'weight' in w['exercise'].lower()])
    data['weekly_challenges'][0]['progress'] = min(strength_workouts, 5)
    
    # Update calorie challenge
    total_calories = sum(meal['calories'] for meal in data['meals'])
    data['weekly_challenges'][1]['progress'] = min(total_calories, 7000)
    
    # Update consistency challenge
    activity_days = len(set([w['date'][:10] for w in data['workouts']] + [m['date'][:10] for m in data['meals']]))
    data['weekly_challenges'][2]['progress'] = min(activity_days, 7)

def check_achievements(data):
    # First workout achievement
    if len(data['workouts']) >= 1 and not data['achievements'][0]["unlocked"]:
        data['achievements'][0]["unlocked"] = True
    
    # 5 workouts achievement
    if len(data['workouts']) >= 5 and not data['achievements'][1]["unlocked"]:
        data['achievements'][1]["unlocked"] = True
    
    # Heavy lifter achievement
    for workout in data['workouts']:
        if int(workout['weight']) > 100 and not data['achievements'][2]["unlocked"]:
            data['achievements'][2]["unlocked"] = True
            break
    
    # Rep master achievement
    for workout in data['workouts']:
        if int(workout['reps']) >= 50 and not data['achievements'][3]["unlocked"]:
            data['achievements'][3]["unlocked"] = True
            break
    
    # Calorie counter achievement
    total_calories = sum(meal['calories'] for meal in data['meals'])
    if total_calories >= 1000 and not data['achievements'][4]["unlocked"]:
        data['achievements'][4]["unlocked"] = True
    
    # Week warrior achievement
    if data['user_stats']['workout_streak'] >= 7 and not data['achievements'][5]["unlocked"]:
        data['achievements'][5]["unlocked"] = True

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username in users_db and users_db[username]['password'] == hash_password(password):
            session['user_id'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form['email']
        
        if username in users_db:
            flash('Username already exists', 'error')
        else:
            users_db[username] = {
                'password': hash_password(password),
                'email': email,
                'created_at': datetime.now().strftime("%Y-%m-%d %H:%M")
            }
            user_data[username] = create_user_data()
            session['user_id'] = username
            flash('Registration successful!', 'success')
            return redirect(url_for('index'))
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    if not data:
        return redirect(url_for('login'))
    
    calculate_streaks(data)
    check_badges(data)
    check_achievements(data)
    update_challenges(data)
    
    total_calories = sum(meal['calories'] for meal in data['meals'])
    data['user_stats']['total_workouts'] = len(data['workouts'])
    data['user_stats']['total_calories_logged'] = total_calories
    
    recommendations = get_recommendations(data)
    
    return render_template('index.html', 
                         workouts=list(reversed(data['workouts'])), 
                         goals=data['goals'], 
                         achievements=data['achievements'],
                         meals=list(reversed(data['meals'])),
                         total_calories=total_calories,
                         user_stats=data['user_stats'],
                         recommendations=recommendations,
                         weekly_challenges=data['weekly_challenges'],
                         username=session['user_id'])

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    if not data:
        return redirect(url_for('login'))
    
    # Group workouts by date
    workout_dates = {}
    for workout in data['workouts']:
        date = workout['date'][:10]
        if date not in workout_dates:
            workout_dates[date] = 0
        workout_dates[date] += 1
    
    # Group calories by date
    calorie_dates = {}
    for meal in data['meals']:
        date = meal['date'][:10]
        if date not in calorie_dates:
            calorie_dates[date] = 0
        calorie_dates[date] += meal['calories']
    
    # Analyze workout types
    workout_types = {}
    for workout in data['workouts']:
        exercise = workout['exercise'].lower()
        if 'run' in exercise or 'cardio' in exercise or 'bike' in exercise:
            workout_types['Cardio'] = workout_types.get('Cardio', 0) + 1
        elif 'weight' in exercise or 'lift' in exercise or 'press' in exercise or 'squat' in exercise:
            workout_types['Strength'] = workout_types.get('Strength', 0) + 1
        elif 'yoga' in exercise or 'stretch' in exercise or 'flexibility' in exercise:
            workout_types['Flexibility'] = workout_types.get('Flexibility', 0) + 1
        elif 'sport' in exercise or 'basketball' in exercise or 'soccer' in exercise:
            workout_types['Sports'] = workout_types.get('Sports', 0) + 1
        else:
            workout_types['Other'] = workout_types.get('Other', 0) + 1
    
    return render_template('dashboard.html',
                         workout_data=json.dumps(workout_dates),
                         calorie_data=json.dumps(calorie_dates),
                         workout_types=json.dumps(workout_types),
                         user_stats=data['user_stats'],
                         username=session['user_id'])

@app.route('/add', methods=['POST'])
def add_workout():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    exercise = request.form['exercise']
    reps = request.form['reps']
    weight = request.form['weight']
    data['workouts'].append({
        'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
        'exercise': exercise,
        'reps': reps,
        'weight': weight
    })
    return redirect(url_for('index'))

@app.route('/add_meal', methods=['POST'])
def add_meal():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    food = request.form['food']
    calories = request.form['calories']
    data['meals'].append({
        'date': datetime.now().strftime("%Y-%m-%d %H:%M"),
        'food': food,
        'calories': int(calories)
    })
    return redirect(url_for('index'))

@app.route('/add_goal', methods=['POST'])
def add_goal():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    goal_text = request.form['goal']
    target_date = request.form['target_date']
    data['goals'].append({
        'text': goal_text,
        'target_date': target_date,
        'completed': False,
        'created': datetime.now().strftime("%Y-%m-%d")
    })
    return redirect(url_for('index'))

@app.route('/complete_goal/<int:goal_id>')
def complete_goal(goal_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    data = get_current_user_data()
    if 0 <= goal_id < len(data['goals']):
        data['goals'][goal_id]['completed'] = True
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)