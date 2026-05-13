import os
import random
import smtplib
from email.message import EmailMessage
from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "super_secret_key_for_evaluation_system"

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True) 

# ==========================================
# EMAIL SETTINGS 
# ==========================================
MY_EMAIL = "md.rezauddin2002@gmail.com" 
APP_PASSWORD = "tspg tfvo pcom rtzp" 

def send_otp_email(receiver_email, otp_code, user_name, user_id, department, role):
    try:
        msg = EmailMessage()
        msg['Subject'] = 'Action Required: Verify Your Registration - Port City International University'
        msg['From'] = MY_EMAIL
        msg['To'] = receiver_email
        
        email_body = f"""Dear {user_name},

Welcome to the Port City International University Student and Teacher Evaluation Portal.

We have recently received a registration request for your account. Please review your submitted details below:
--------------------------------------------------
Account Type : {role.capitalize()}
Full Name    : {user_name}
ID / Initial : {user_id}
Department   : {department}
--------------------------------------------------

To securely complete your registration and verify your email address, please enter the following 6-digit One-Time Password (OTP) in the portal:

Your Verification Code: {otp_code}

Note: This code is highly confidential. If you did not initiate this registration request, please disregard this email.

Best Regards,
System Administrator
Port City International University Evaluation Portal
"""
        msg.set_content(email_body)

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(MY_EMAIL, APP_PASSWORD)
            smtp.send_message(msg)
        return True
    except Exception as e:
        print(f"Email Error: {e}")
        return False

def get_db_connection():
    conn = sqlite3.connect('database/evaluation.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/', methods=['GET', 'POST'])
def auth():
    if request.method == 'POST':
        action = request.form.get('action')
        
        # --- LOGIN LOGIC ---
        if action == 'login':
            role = request.form.get('role')
            email = request.form.get('email')
            password = request.form.get('password')
            
            conn = get_db_connection()
            if role == 'student':
                user = conn.execute('SELECT * FROM students WHERE email = ? AND password = ?', (email, password)).fetchone()
                if user:
                    session['user_id'] = user['student_id']
                    session['user_name'] = user['full_name']
                    session['role'] = 'student'
                    session['dept'] = user['department'] 
                    session['profile_pic'] = user['profile_pic']
                    conn.close()
                    return redirect(url_for('student_dashboard'))
            elif role == 'teacher':
                user = conn.execute('SELECT * FROM teachers WHERE email = ? AND password = ?', (email, password)).fetchone()
                if user:
                    session['user_id'] = user['teacher_id']
                    session['user_name'] = user['full_name']
                    session['role'] = 'teacher'
                    session['dept'] = user['department'] 
                    session['profile_pic'] = user['profile_pic']
                    conn.close()
                    return redirect(url_for('teacher_dashboard'))
            
            conn.close()
            return "Login Failed! Check Email/Password." 

        # --- SIGNUP LOGIC ---
        elif action == 'signup':
            session['temp_role'] = request.form.get('signup_role')
            session['temp_dept'] = request.form.get('department') 
            session['temp_id'] = request.form.get('id')
            session['temp_name'] = request.form.get('name')
            session['temp_email'] = request.form.get('email')
            session['temp_password'] = request.form.get('password')
            
            profile_pic = request.files.get('profile_pic')
            filename = None
            if profile_pic and profile_pic.filename != '':
                filename = secure_filename(profile_pic.filename)
                filename = f"{session['temp_id']}_{filename}" 
                profile_pic.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            session['temp_pic'] = filename

            otp_code = str(random.randint(100000, 999999))
            session['otp_code'] = otp_code

            # Fixed: Ekhane 6 ta jinish pass kora hocche
            email_sent = send_otp_email(
                receiver_email=session['temp_email'], 
                otp_code=otp_code, 
                user_name=session['temp_name'], 
                user_id=session['temp_id'], 
                department=session['temp_dept'],
                role=session['temp_role']
            )
            
            if email_sent:
                return redirect(url_for('verify_otp'))
            else:
                return "Error sending email. Please check your internet connection or email address."

    return render_template('login_signUp.html')

# ==========================================
# OTP VERIFICATION
# ==========================================
@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if 'temp_email' not in session:
        return redirect(url_for('auth'))

    error_msg = None
    if request.method == 'POST':
        user_input_otp = request.form.get('otp_code')
        
        if user_input_otp == session.get('otp_code'):
            conn = get_db_connection()
            try:
                if session['temp_role'] == 'student':
                    conn.execute('INSERT INTO students (student_id, full_name, email, password, department, profile_pic) VALUES (?, ?, ?, ?, ?, ?)', 
                                 (session['temp_id'], session['temp_name'], session['temp_email'], session['temp_password'], session['temp_dept'], session['temp_pic']))
                elif session['temp_role'] == 'teacher':
                    conn.execute('INSERT INTO teachers (teacher_id, full_name, email, password, department, profile_pic) VALUES (?, ?, ?, ?, ?, ?)', 
                                 (session['temp_id'], session['temp_name'], session['temp_email'], session['temp_password'], session['temp_dept'], session['temp_pic']))
                conn.commit()
                
                session['user_id'] = session['temp_id']
                session['user_name'] = session['temp_name']
                session['role'] = session['temp_role']
                session['dept'] = session['temp_dept']
                session['profile_pic'] = session['temp_pic']
                
                session.pop('otp_code', None)
                session.pop('temp_email', None)
                
                if session['role'] == 'student':
                    return redirect(url_for('student_dashboard'))
                else:
                    return redirect(url_for('teacher_dashboard'))

            except sqlite3.IntegrityError:
                error_msg = "Error: This Email or ID already exists in our database."
            finally:
                conn.close()
        else:
            error_msg = "Invalid OTP! Please try again."

    return render_template('otp_verify.html', email=session.get('temp_email'), error=error_msg)


@app.route('/student_dashboard')
def student_dashboard():
    if 'user_id' not in session or session['role'] != 'student':
        return redirect(url_for('auth'))
    return render_template('index.html', user_name=session['user_name'], user_id=session['user_id'], dept=session.get('dept'), profile_pic=session.get('profile_pic'))

@app.route('/teacher_dashboard')
def teacher_dashboard():
    if 'user_id' not in session or session['role'] != 'teacher':
        return redirect(url_for('auth'))
    return render_template('teacher_dashboard.html', user_name=session['user_name'], user_id=session['user_id'], profile_pic=session.get('profile_pic'))

@app.route('/evaluation', methods=['GET', 'POST'])
def evaluation():
    if 'user_id' not in session: return redirect(url_for('auth'))
    
    if request.method == 'POST':
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO student_evaluations 
            (student_id, course_name, teacher_name, r1, r2, r3, r4, r5, r6, r7, r8, materials, lab_condition, feedback, improvement)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], request.form.get('course_name'), request.form.get('teacher_name'), 
              request.form.get('rating-1'), request.form.get('rating-2'), request.form.get('rating-3'),
              request.form.get('rating-4'), request.form.get('rating-5'), request.form.get('rating-6'),
              request.form.get('rating-7'), request.form.get('rating-8'), 
              request.form.get('materials'), request.form.get('lab_condition'), 
              request.form.get('feedback'), request.form.get('improvement')))
        conn.commit()
        conn.close()
        return redirect(url_for('submit_success', dash='student'))
        
    return render_template('Evaluation.html')

@app.route('/teacher_evaluation', methods=['GET', 'POST'])
def teacher_evaluation():
    if 'user_id' not in session: return redirect(url_for('auth'))
    
    if request.method == 'POST':
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO teacher_evaluations 
            (teacher_id, batch_name, course_name, br1, br2, br3, br4, br5, br6, syllabus, lab, challenges, recommendations)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], request.form.get('batch_name'), request.form.get('course_name'), 
              request.form.get('batch-rat-1'), request.form.get('batch-rat-2'), request.form.get('batch-rat-3'),
              request.form.get('batch-rat-4'), request.form.get('batch-rat-5'), request.form.get('batch-rat-6'),
              request.form.get('syllabus'), request.form.get('lab'), 
              request.form.get('challenges'), request.form.get('recommendations')))
        conn.commit()
        conn.close()
        return redirect(url_for('submit_success', dash='teacher'))

    return render_template('Teacher_Evaluation.html')

@app.route('/success')
def submit_success():
    dash = request.args.get('dash', 'student')
    redirect_url = url_for('student_dashboard') if dash == 'student' else url_for('teacher_dashboard')
    return render_template('submit.html', redirect_url=redirect_url)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth'))

if __name__ == '__main__':
    app.run(debug=True)