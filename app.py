#i put comments to help in the oral if i have to go over code. also useful for making changes and debugging
from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os
import csv
from werkzeug.utils import secure_filename #this makes file names secure to prevent attacks. good for security

app = Flask(__name__)
app.secret_key = "super_secret_key"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# file management config
UPLOAD_FOLDER = 'static/cvs' 
ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# database
class Applicant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    years_of_experience = db.Column(db.Integer, nullable=False)
    password = db.Column(db.String(50), nullable=False)
    background = db.Column(db.Text, nullable=True)
    experience = db.Column(db.Text, nullable=True)
    certifications = db.Column(db.Text, nullable=True)
    cvpath = db.Column(db.String(1000), nullable=True)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    password = db.Column(db.Text, nullable=False)
    role = db.Column(db.String(20), nullable=False)

class Opening(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_title = db.Column(db.String(100), nullable=False)
    #lambda makes the date set on creation
    post_datetime= db.Column(db.DateTime, default=lambda: datetime.now(ZoneInfo("Asia/Amman")))
    income = db.Column(db.Integer, nullable=False)
    requirements = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=False)

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    opening_id = db.Column(db.Integer, db.ForeignKey('opening.id'), nullable=False)
    applicant_id = db.Column(db.Integer, db.ForeignKey('applicant.id'), nullable=False)
    application_datetime = db.Column(db.DateTime, default=lambda: datetime.now(ZoneInfo("Asia/Amman")))
    opening = db.relationship('Opening', backref=db.backref('applications', lazy=True, cascade="all, delete-orphan"))
    applicant = db.relationship('Applicant', backref=db.backref('applications', lazy=True , cascade="all, delete-orphan"))

def ensure_admin_exists():
    admin_exists = Employee.query.filter_by(role='Admin').first()
    if not admin_exists:
        master_admin = Employee(id=1, name="admin01", password="admin01", role="Admin")
        db.session.add(master_admin)
        db.session.commit()
        log("No admin, default admin account created.")

def log(message):
    timestamp = datetime.now(ZoneInfo("Asia/Amman")).strftime('%d/%m/%Y %H:%M:%S')
    with open("log.txt", "a") as log:
        log.write(f"{timestamp} || {message}\n")

@app.route('/', methods=['GET', 'POST'])
def index():
    ensure_admin_exists() 
    if request.method == 'POST':
        user_name = request.form.get('username')
        user_pass = request.form.get('password')

        #finding user type by  looking through both tables

        applicant = Applicant.query.filter_by(name=user_name, password=user_pass).first()
        
        if applicant:
            session['user_id'] = applicant.id
            session['username'] = applicant.name
            session['role'] = 'applicant'
            if applicant.age == 0:
                return f"""
            <script>
                alert('Please complete your profile before logging in.');
                window.location.href = '{url_for('complete_profile')}';
            </script>
            """
            log(f"Applicant {applicant.name} logged in.")
            return redirect(url_for('welcome_applicant'))

        employee = Employee.query.filter_by(name=user_name, password=user_pass).first()        
        if employee:
            session['user_id'] = employee.id
            session['username'] = employee.name
            session['role'] = employee.role
            log(f"Employee {employee.name} with role {employee.role} logged in.")
            return redirect(url_for('welcome_admin' if employee.role == 'Admin' else 'welcome_hr'))
        
        return f"""
            <script>
                alert('Invalid username or password.');
                window.history.back();
            </script>
        """
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if password != request.form.get('password2'):
            return "<script>alert('Passwords do not match!'); window.history.back();</script>"

        if Applicant.query.filter_by(name=username).first() or Employee.query.filter_by(name=username).first():
            return "<script>alert('That name is already taken!'); window.history.back();</script>"
        
        if len(password) < 6 or len(password) > 20:
            return "<script>alert('Password must be 6-20 characters long'); window.history.back();</script>"
        
        if password.isnumeric() or password.isalpha():
            return "<script>alert('Password must contain at least 1 letter and 1 number'); window.history.back();</script>"

        new_user = Applicant(name=username, password=password, age=0, years_of_experience=0)
        db.session.add(new_user)
        db.session.commit()
        session['user_id'], session['role'] = new_user.id, 'applicant'
        log(f"New applicant {username} signed up.")
        return redirect(url_for('complete_profile'))
    return render_template('signup.html')

#user mgmt

@app.route('/manage-users')
def users():
    if session.get('role') != 'Admin':
        log("Unauthorized access attempt to user management blocked.")
        return redirect(url_for('index'))
    #request args are extra parameters used to sort
    sort_by = request.args.get('sort', 'newest')
    
    if sort_by == 'name':
        employees = Employee.query.order_by(Employee.name).all()
        applicants = Applicant.query.order_by(Applicant.name).all()
    elif sort_by == 'role':
        employees = Employee.query.order_by(Employee.role).all()
        applicants = Applicant.query.order_by(Applicant.name).all()
    else: #id is ordered by default
        employees = Employee.query.order_by(Employee.id.desc()).all()
        applicants = Applicant.query.order_by(Applicant.id.desc()).all()
        
    return render_template('users.html', employees=employees, applicants=applicants, current_sort=sort_by)

@app.route('/delete/<string:category>/<int:id>')
def delete_user(category, id):
    current_user_id = session.get('user_id')
    is_admin = session.get('role') == 'Admin'
    
    # unauthorized
    if not is_admin:
        print("Unauthorized deletion attempt blocked.")
        return redirect(url_for('users', sort = 'newest'))

    if category == 'employee':
        target = Employee.query.get(id)
    else:
        target = Applicant.query.get(id)

    if target:
        log(f"{session.get('username')} deleted {category} with ID {id}.")   
        db.session.delete(target)
        db.session.commit()

    #logout if self-deleting
    if current_user_id == id and category == 'employee':
        log(f"{session.get('username')} deleted account, logging out.")
        session.clear()
        return redirect(url_for('index'))
    return redirect(url_for('users', sort = 'newest'))


@app.route('/welcome_applicant')
def welcome_applicant():
    if session.get('role') != 'applicant':
        log(f"Unauthorized access attempt to Applicant welcome page by {session.get('username')} blocked.")
        #no real reason for this because HR and Admin have higher priveliges but i'll keep it consistent
        return redirect(url_for('home'))

    return render_template('welcomeapplicant.html')

@app.route('/welcome_admin')
def welcome_admin():
    if session.get('role') != 'Admin':
        log(f"Unauthorized access attempt to Admin welcome page by {session.get('username')} blocked.")
        return redirect(url_for('home'))
    return render_template('welcomeadmin.html')

@app.route('/welcome_hr')
def welcome_hr():
    if session.get('role') != 'HR':
        log(f"Unauthorized access attempt to HR welcome page by {session.get('username')} blocked.")
        return redirect(url_for('home'))
    return render_template('welcomehr.html')

@app.route('/complete_profile', methods=['GET', 'POST'])
def complete_profile():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login'))

    if request.method == 'POST':
        applicant = Applicant.query.get(user_id)
        if applicant.name != request.form['name'] and ( Applicant.query.filter_by(name=request.form['name']).first() or Employee.query.filter_by(name=request.form['name']).first()):
            return "<script>alert('That name is already taken!'); window.history.back();</script>"        
        applicant.name = request.form['name']
        applicant.age = request.form['age']
        applicant.years_of_experience = request.form['years']
        applicant.background = request.form['bg']
        applicant.experience = request.form['xp']
        applicant.certifications = request.form['cert']
        
        if 'cv_file' in request.files:
            file = request.files['cv_file']
            if file and allowed_file(file.filename):
                filename = secure_filename(f"user_{user_id}_{file.filename}")
                #os path join means that it does the slashes right on Windows or on Linux
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                applicant.cvpath = filename
        log(f"Applicant {applicant.name} completed their profile.") 
        db.session.commit()
        session['username'] = applicant.name
        return redirect(url_for('welcome_applicant')) 

    return render_template('completeprofile.html', applicant = Applicant.query.get(user_id))

@app.route('/profile')
def view_profile():
    applicant_id = session.get('user_id')
    if not applicant_id:
        return redirect(url_for('login'))
        
    applicant = Applicant.query.get(applicant_id)
    return render_template('profile.html', applicant=applicant)


@app.route('/download_cv/<int:id>')
def download_cv(id):
    if not id:
        return redirect(url_for('login'))
    
    applicant = Applicant.query.get(id)
    
    if applicant.cvpath:
        log(f"CV for {applicant.name} downloaded.")
        return send_from_directory(app.config['UPLOAD_FOLDER'], applicant.cvpath, as_attachment=True)
    else:
        return "<script>alert('CV not found.'); window.history.back();</script>"

@app.route('/edit-profile', methods=['GET', 'POST'])
def edit_profile(): 
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login')) 
    


    if request.method == 'POST':
        applicant = Applicant.query.get(user_id)        
        applicant.name = request.form['name']
        applicant.age = request.form['age']
        applicant.years_of_experience = request.form['years']
        applicant.background = request.form['bg']
        applicant.experience = request.form['xp']
        applicant.certifications = request.form['cert']

        if 'cv_file' in request.files:
            file = request.files['cv_file']
            if file and allowed_file(file.filename):
                filename = secure_filename(f"user_{user_id}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                applicant.cvpath = filename
                log(f"Applicant {applicant.name} updated their CV.") 
        log(f"Applicant {applicant.name} updated their profile.")
        
        db.session.commit()
        return redirect(url_for('view_profile'))
    return render_template('editprofile.html', applicant = Applicant.query.get(session.get('user_id')))

@app.route('/openings-list')
def opening_list_applicant():


    
    sort_by = request.args.get('sort' , 'newest') 
    # newest is technically redudant because there's no need for a
    # default when there's an else condition, but it's more readable this way


    if sort_by == 'name':
        all_openings = Opening.query.order_by(Opening.job_title.asc()).all()
    elif sort_by == 'income':
        all_openings = Opening.query.order_by(Opening.income.desc()).all()
    elif sort_by == 'oldest':
        all_openings = Opening.query.order_by(Opening.post_datetime.asc()).all()
    else:
        all_openings = Opening.query.order_by(Opening.post_datetime.desc()).all()

    return render_template('openinglistapplicant.html', openings=all_openings, current_sort=sort_by)

@app.route('/view-opening/<int:id>')
def opening_applicant(id): 
    if Opening.query.get(id) is None:
        return "<script>alert('Opening not found.'); window.history.back();</script>"
    job_data = Opening.query.get_or_404(id)
    age = datetime.now() - job_data.post_datetime #no timezone issues because subtraction cancels out
    final_age = 0
    if age.seconds < 60:
        final_age = age.seconds
        time_units = "second"
    elif age.seconds < 3600:
        final_age = age.seconds // 60
        time_units = "minute"
    elif age.days < 1:
        final_age = age.seconds // 3600
        time_units = "hour"
    elif age.days >= 1:
        final_age = age.days
        time_units = "day"
    
    has_applied = Application.query.filter_by(applicant_id=session.get('user_id'), opening_id=id).first() is not None
    return render_template('openingapplicant.html', job=job_data, final_age=final_age, time_units=time_units, has_applied=has_applied)

@app.route('/apply/<int:opening_id>', methods=['POST'])
def apply(opening_id):
    applicant_id = session.get('user_id')
    if not applicant_id:
        return redirect(url_for('index'))

    existing_application = Application.query.filter_by(opening_id=opening_id, applicant_id=applicant_id).first()
    if existing_application:
        return "<script>alert('You have already applied for this opening.'); window.history.back();</script>"

    new_application = Application(opening_id=opening_id, applicant_id=applicant_id)
    db.session.add(new_application)
    db.session.commit()
    log(f"{session.get('username')} applied for opening ID {opening_id}.")

    return redirect(url_for('opening_list_applicant'))
@app.route('/manage-openings')
def opening_list():
    if session.get('role') not in ['Admin', 'HR']:
        return redirect(url_for('index'))
    
    sort_by = request.args.get('sort' , 'newest') 
    # newest is technically redudant because there's no need for a
    # default when there's an else condition, but it's more readable this way


    if sort_by == 'name':
        all_openings = Opening.query.order_by(Opening.job_title.asc()).all()
    elif sort_by == 'income':
        all_openings = Opening.query.order_by(Opening.income.desc()).all()
    elif sort_by == 'oldest':
        all_openings = Opening.query.order_by(Opening.post_datetime.asc()).all()
    else:
        all_openings = Opening.query.order_by(Opening.post_datetime.desc()).all()

    return render_template('openinglist.html', openings=all_openings, current_sort=sort_by)

@app.route('/add-opening', methods=['GET', 'POST'])
def  add_opening():
    if session.get('role') not in ['Admin', 'HR']:
        return redirect(url_for('index'))

    if request.method == 'POST':
        job_title = request.form.get('title')
        income = request.form.get('income')
        requirements = request.form.get('requirements')
        description = request.form.get('description')

        new_job = Opening(job_title=job_title, income=income, requirements=requirements, description=description)
        db.session.add(new_job)
        db.session.commit()
        log(f"New opening '{job_title}' added by {session.get('username')}.")

        return redirect(url_for('opening_list'))

    return render_template('addopening.html')
@app.route('/edit-opening/<int:id>', methods=['GET', 'POST'])
def edit_opening(id):
    if session.get('role') not in ['Admin', 'HR']:
        return redirect(url_for('index'))

    job_to_edit = Opening.query.get_or_404(id)

    if request.method == 'POST':

        job_to_edit.job_title = request.form.get('title')
        job_to_edit.income = request.form.get('income')
        job_to_edit.requirements = request.form.get('requirements')
        job_to_edit.description = request.form.get('description')
        log(f"{session.get('username')} edited opening {id}.")
        db.session.commit()
        return redirect(url_for('opening_list'))

    return render_template('editopening.html', job=job_to_edit)

@app.route('/delete-opening/<int:id>')
def delete_opening(id):
    if session.get('role') not in ['Admin', 'HR']:
        return redirect(url_for('index'))

    job = Opening.query.get_or_404(id)
    log(f"{session.get('username')} deleted opening {id}.")
    db.session.delete(job)
    db.session.commit()
    
    return redirect(url_for('opening_list'))

@app.route('/view-opening-staff/<int:id>')
def opening(id):
    if Opening.query.get(id) is None:
        return "<script>alert('Opening not found.'); window.history.back();</script>"
    job_data = Opening.query.get_or_404(id)
    age = datetime.now() - job_data.post_datetime
    final_age = 0
    if age.seconds < 60:
        final_age = age.seconds
        time_units = "second"
    elif age.seconds < 3600:
        final_age = age.seconds // 60
        time_units = "minute"
    elif age.days < 1:
        final_age = age.seconds // 3600
        time_units = "hour"
    elif age.days >= 1:
        final_age = age.days
        time_units = "day"
    #sqlite doesnt fully support the timezone stuff so ill just use datetime
    return render_template('opening.html', job=job_data, final_age=final_age, time_units=time_units)

@app.route('/view-applicants/<int:job_id>')
def applicant_list(job_id): 
    if session.get('role') not in ['Admin', 'HR']:
         return redirect(url_for('index'))

    sort_by = request.args.get('sort', 'newest')
    
   

    job = Opening.query.get_or_404(job_id)

    query = Applicant.query.join(Application).filter(Application.opening_id == job_id)

    if sort_by == 'name':
        query = query.order_by(Applicant.name.asc())
    
    elif sort_by == 'experience':
        query = query.order_by(Applicant.years_of_experience.desc())
        
    elif sort_by == 'age':
        query = query.order_by(Applicant.age.asc())
    
    elif sort_by == 'oldest':
        query = query.order_by(Application.application_datetime.asc())
    
    else: #default is newest
        query = query.order_by(Application.application_datetime.desc())

    applicants = query.all()

    return render_template('applicantlist.html', applicants=applicants, current_sort=sort_by, job=job)

@app.route('/applicantinfo/<int:id>')
def applicantinfo(id):
    if session.get('role') not in ['Admin', 'HR']:
        print("Unauthorized access attempt to applicant info blocked.") # privacy
        return redirect(url_for('index'))
    return render_template('applicantinfo.html', applicant=Applicant.query.get_or_404(id))

@app.route('/add-user', methods=['GET', 'POST'])
def add_user():
    if session.get('role') != 'Admin':
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name')
        password = request.form.get('password')
        confirm = request.form.get('confirm')
        role = request.form.get('role')

        if password != confirm:
            return f"""
            <script>
                alert('Passwords do not match!');
                window.history.back();
            </script>
            """ 

        if Employee.query.filter_by(name=name).first() or Applicant.query.filter_by(name=name).first():
            return  f"""
            <script>
                alert('Username already taken!');
                window.history.back();
            </script>
            """

        new_emp = Employee(name=name, password=password, role=role)
        db.session.add(new_emp)
        log(f"New user '{name}' with role '{role}' added by {session.get('username')}.")
        db.session.commit()

        return redirect(url_for('users', sort='newest'))

    return render_template('adduser.html')

@app.route('/edit-user/<int:id>', methods=['GET', 'POST'])
def edit_user(id):
    if session.get('role') != 'Admin':
        return redirect(url_for('index'))

    user_to_edit = Employee.query.get_or_404(id)

    if request.method == 'POST':
        name = request.form.get('name')
        password = request.form.get('password')
        confirm = request.form.get('confirm')
        role = request.form.get('role')


        #window history back is really useful it means the form wont be empty when alert shows up
        if password != confirm:
            return f"""
            <script>
                alert('Passwords do not match!');
                window.history.back();
            </script>
            """
        #if name is changed it cant be another user's name
        if user_to_edit.name != name and ( Applicant.query.filter_by(name=name).first() or Employee.query.filter_by(name=name).first()):
            return "<script>alert('That name is already taken!'); window.history.back();</script>"
        
        if len(password) < 6 or len(password) > 20:
            return "<script>alert('Password must be 6-20 characters long'); window.history.back();</script>"
        
        if password.isnumeric() or password.isalpha():
            return "<script>alert('Password must contain at least 1 letter and 1 number'); window.history.back();</script>"
        user_to_edit.name = name
        user_to_edit.password = password
        user_to_edit.role = role
        log(f"{session.get('username')} edited user with ID {id}.") #name could change so i logged ID
        db.session.commit()
        if user_to_edit.id == session.get('user_id'):
            return redirect(url_for('logout')) #if admin edits self, logout to refresh session
        return redirect(url_for('users', sort='newest'))

    return render_template('edituser.html', user=user_to_edit)

@app.route('/statistics')
def statistics():
    if session.get('role') not in ['Admin', 'HR']: 
        return redirect(url_for('index'))

    total_applicants = Applicant.query.count()
    total_employees = Employee.query.count()
    total_hr = Employee.query.filter_by(role='HR').count()
    total_admins = Employee.query.filter_by(role='Admin').count()
    total_openings = Opening.query.count()
    total_applications = Application.query.count()
        
    average_experience = int(db.session.query(db.func.avg(Applicant.years_of_experience)).scalar() or 0)

    average_age = int(db.session.query(db.func.avg(Applicant.age)).scalar() or 0)

    average_salary = int(db.session.query(db.func.avg(Opening.income)).scalar() or 0)

    yesterday = datetime.now(ZoneInfo("Asia/Amman")) - timedelta(days=1)
    applications_last_24h = Application.query.filter(Application.application_datetime >= yesterday).count()

    average_applications_per_opening = int(total_applications / total_openings) if total_openings > 0 else 0
    average_applications_per_applicant = int(total_applications / total_applicants) if total_applicants > 0 else 0

    most_popular_query = db.session.query(
        Opening.job_title, 
        db.func.count(Application.id).label('application_count')
    ).join(Application).group_by(Opening.id).order_by(db.func.count(Application.id).desc()).first()
    #we take the query but the name is only extracted if it exists, otherwise it defaults
    most_popular_name = most_popular_query.job_title if most_popular_query else "N/A"
    

    #reverse
    least_popular_query = db.session.query(
        Opening.job_title, 
        db.func.count(Application.id).label('application_count')
    ).join(Application, isouter=True).group_by(Opening.id).order_by(db.func.count(Application.id).asc()).first()
    
    least_popular_name = least_popular_query.job_title if least_popular_query else "N/A"

#is outer makes it include jobs with no applications, which have a count of zero

    #csv updating when the page is opened

    #find yesterday once instead of every loop. performance isn't a big priority for this simple
    #website but there's no need for obvious inefficiency
    yesterday = datetime.now(ZoneInfo("Asia/Amman")) - timedelta(days=1)
    
# by getting all openings they're now python objects in a list, not just in sql
    openings = Opening.query.all() 
    csvpath = os.path.join(app.root_path, 'report.csv')
    with open(csvpath, 'w', newline='') as csvfile:
        fieldnames = ['ID', 'Title', 'Post Date/Time', 'Annual Salary', 'Total Applications', 'Applications in the last 24hrs', 'Average Applicant Age', 'Average Applicant Years of Experience']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for opening in openings:
            application_count = Application.query.filter_by(opening_id=opening.id).count()

            apps_24h = Application.query.filter(
                Application.opening_id == opening.id, 
                Application.application_datetime >= yesterday
            ).count()

            # join is used to filter applications for this opening, then we find the applicant's age
            average_applicant_age = int(db.session.query(
                db.func.avg(Applicant.age),
            ).join(Application).filter(Application.opening_id == opening.id).scalar() or 0)
            
            average_applicant_experience = int(db.session.query(
                db.func.avg(Applicant.years_of_experience),
            ).join(Application).filter(Application.opening_id == opening.id).scalar() or 0)

            writer.writerow({
                'ID': opening.id, 
                'Title': opening.job_title, 
                'Post Date/Time': opening.post_datetime.strftime('%d/%m/%Y %H:%M'),
                'Annual Salary': opening.income,    
                'Total Applications': application_count,
                'Applications in the last 24hrs': apps_24h,
                'Average Applicant Age': average_applicant_age,
                'Average Applicant Years of Experience': average_applicant_experience
            }) 
    return render_template('statistics.html', 
                           
                           total_applicants=total_applicants, 
                           total_employees=total_employees, 
                           total_openings=total_openings, 
                           total_applications=total_applications, 
                           total_hr=total_hr, 
                           total_admins=total_admins, 
                           average_experience=average_experience, 
                           average_age=average_age, 
                           average_salary=average_salary, 
                           applications_last_24h=applications_last_24h, 
                           average_applications_per_opening=average_applications_per_opening, 
                           average_applications_per_applicant=average_applications_per_applicant, 
                           most_popular_opening=most_popular_name, 
                           least_popular_opening=least_popular_name)
@app.route('/download-report')
def download_report():
    if session.get('role') not in ['Admin', 'HR']: 
        return redirect(url_for('index'))
    log(f"{session.get('username')} downloaded the report.")
    timestamp = datetime.now(ZoneInfo("Asia/Amman")).strftime('%d_%m_%Y_%H_%M_%S') #m is months, M is minutes
    return send_from_directory(app.root_path, 'report.csv', as_attachment=True, download_name=f'report_{timestamp}.csv')


@app.route('/home')
def home():
    if session.get('role') == 'Admin':
        return redirect(url_for('welcome_admin'))
    elif session.get('role') == 'HR':
        return redirect(url_for('welcome_hr'))
    elif session.get('role') == 'applicant':
        return redirect(url_for('welcome_applicant'))
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    log(f"{session.get('username')} logged out.")
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        ensure_admin_exists()
    app.run(debug=True)