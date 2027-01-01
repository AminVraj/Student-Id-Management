print("APP.PY IS RUNNING")
import os
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, send_from_directory
)

from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)

from flask_bcrypt import Bcrypt
from werkzeug.utils import secure_filename

from config import Config
from database import get_db_connection, create_tables


# ---------------------------------
# APPLICATION CONFIGURATION
# ---------------------------------

app = Flask(__name__)
app.config.from_object(Config)

app.config["UPLOAD_FOLDER"] = os.path.join(
    app.root_path, "uploads"
)

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

bcrypt = Bcrypt(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please login to access this page."


# ---------------------------------
# USER CLASSES AND ROLE MANAGEMENT
# ---------------------------------

class Admin(UserMixin):

    role = "admin"

    def __init__(self, admin_id, username):
        self.id = f"admin:{admin_id}"
        self.username = username


class Student(UserMixin):

    role = "student"

    def __init__(self, student_id, username):
        self.id = f"student:{student_id}"
        self.student_id = student_id
        self.username = username


@login_manager.user_loader
def load_user(user_id):

    try:
        role, record_id = user_id.split(":", 1)
        record_id = int(record_id)
    except (ValueError, AttributeError):
        return None

    connection = get_db_connection()

    if not connection:
        return None

    cursor = connection.cursor(dictionary=True)

    try:
        if role == "admin":
            cursor.execute(
                "SELECT admin_id, username FROM admins WHERE admin_id = %s",
                (record_id,)
            )
            account = cursor.fetchone()

            if account:
                return Admin(account["admin_id"], account["username"])

        elif role == "student":
            cursor.execute(
                """
                SELECT student_id, username
                FROM student_accounts
                WHERE student_id = %s
                """,
                (record_id,)
            )
            account = cursor.fetchone()

            if account:
                return Student(account["student_id"], account["username"])

        return None

    finally:
        cursor.close()
        connection.close()


def admin_required(view_function):
    """Allow only authenticated administrators to access a route."""

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()

        if getattr(current_user, "role", None) != "admin":
            flash("You do not have permission to access that page.", "danger")
            return redirect(url_for("student_dashboard"))

        return view_function(*args, **kwargs)

    return wrapped_view


# ---------------------------------
# CREATE FIRST ADMIN ACCOUNT
# ---------------------------------

def create_default_admin():

    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")

    if not username or not password:
        print("Admin credentials are missing from .env")
        return

    connection = get_db_connection()

    if not connection:
        print("Unable to connect to database for admin creation.")
        return

    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT admin_id FROM admins WHERE username = %s",
            (username,)
        )

        existing_admin = cursor.fetchone()

        if not existing_admin:

            hashed_password = bcrypt.generate_password_hash(
                password
            ).decode("utf-8")

            cursor.execute(
                """
                INSERT INTO admins (username, password)
                VALUES (%s, %s)
                """,
                (username, hashed_password)
            )

            connection.commit()

            print("Administrator account created successfully!")

        else:
            print("Administrator account already exists.")

    except Exception as error:
        connection.rollback()
        print("Admin creation error:", error)

    finally:
        cursor.close()
        connection.close()


# ---------------------------------
# HELPER FUNCTIONS
# ---------------------------------

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def save_student_photo(photo):

    if not photo or not photo.filename:
        return None

    if not allowed_file(photo.filename):
        return None

    filename = secure_filename(photo.filename)

    unique_name = (
        datetime.now().strftime("%Y%m%d%H%M%S%f")
        + "_" + filename
    )

    photo_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        unique_name
    )

    photo.save(photo_path)

    return unique_name


# ---------------------------------
# DISPLAY UPLOADED STUDENT PHOTOS
# ---------------------------------

@app.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename
    )


# ---------------------------------
# ADMIN LOGIN
# ---------------------------------

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        if getattr(current_user, "role", None) == "student":
            return redirect(url_for("student_dashboard"))
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()

        if not connection:
            flash("Unable to connect to database.", "danger")
            return render_template("login.html")

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM admins WHERE username = %s",
                (username,)
            )

            admin = cursor.fetchone()

        finally:
            cursor.close()
            connection.close()

        if admin and bcrypt.check_password_hash(
            admin["password"], password
        ):

            user = Admin(
                admin["admin_id"],
                admin["username"]
            )

            login_user(user)

            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


# ---------------------------------
# STUDENT LOGIN
# ---------------------------------

@app.route("/student-login", methods=["GET", "POST"])
def student_login():

    if current_user.is_authenticated:
        if getattr(current_user, "role", None) == "student":
            return redirect(url_for("student_dashboard"))
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_db_connection()

        if not connection:
            flash("Unable to connect to database.", "danger")
            return render_template("student_login.html")

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT student_id, username, password
                FROM student_accounts
                WHERE username = %s
                """,
                (username,)
            )
            student_account = cursor.fetchone()

        finally:
            cursor.close()
            connection.close()

        if student_account and bcrypt.check_password_hash(
            student_account["password"], password
        ):
            user = Student(
                student_account["student_id"],
                student_account["username"]
            )
            login_user(user)
            return redirect(url_for("student_dashboard"))

        flash("Invalid enrollment number or password.", "danger")

    return render_template("student_login.html")


# ---------------------------------
# STUDENT DASHBOARD
# ---------------------------------

@app.route("/student-dashboard")
@login_required
def student_dashboard():

    if getattr(current_user, "role", None) != "student":
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return render_template("student_dashboard.html", student=None)

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                student_id, name, enrollment_number, course,
                department, semester, email, contact, photo
            FROM students
            WHERE student_id = %s
            """,
            (current_user.student_id,)
        )
        student = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not student:
        logout_user()
        flash("Student record not found. Please contact the administrator.", "danger")
        return redirect(url_for("student_login"))

    return render_template("student_dashboard.html", student=student)


# ---------------------------------
# VIEW STUDENTS FROM MY SEMESTER
# ---------------------------------

@app.route("/my-semester")
@login_required
def my_semester():

    # Only students can access this page.
    if getattr(current_user, "role", None) != "student":
        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return redirect(url_for("student_dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        # Get students belonging to the logged-in student's semester.
        cursor.execute(
            """
            SELECT
                s.student_id,
                s.name,
                s.enrollment_number,
                s.course,
                s.department,
                s.semester,
                s.photo
            FROM students s
            WHERE s.semester = (
                SELECT semester
                FROM students
                WHERE student_id = %s
            )
            ORDER BY s.name ASC
            """,
            (current_user.student_id,)
        )

        semester_students = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "semester_students.html",
        students=semester_students
    )

# ---------------------------------
# ADMIN LOGOUT
# ---------------------------------

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash("You have logged out successfully.", "success")

    return redirect(url_for("login"))


# ---------------------------------
# DASHBOARD
# ---------------------------------

@app.route("/dashboard")
@login_required
@admin_required
def dashboard():

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")

        return render_template(
            "dashboard.html",
            total_students=0,
            generated_cards=0,
            recent_students=[]
        )

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT COUNT(*) AS total FROM students"
        )

        total_students = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM students
            WHERE id_card_generated = TRUE
            """
        )

        generated_cards = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT *
            FROM students
            ORDER BY created_at DESC
            LIMIT 5
            """
        )

        recent_students = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "dashboard.html",
        total_students=total_students,
        generated_cards=generated_cards,
        recent_students=recent_students
    )


# ---------------------------------
# STUDENT MANAGEMENT
# ---------------------------------

@app.route("/students")
@login_required
@admin_required
def students():

    search = request.args.get("search", "").strip()

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:

        if search:

            cursor.execute(
                """
                SELECT * FROM students
                WHERE name LIKE %s
                OR enrollment_number LIKE %s
                OR course LIKE %s
                ORDER BY student_id DESC
                """,
                (
                    f"%{search}%",
                    f"%{search}%",
                    f"%{search}%"
                )
            )

        else:

            cursor.execute(
                "SELECT * FROM students ORDER BY student_id DESC"
            )

        student_list = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "students.html",
        students=student_list,
        search=search
    )


# ---------------------------------
# ADD NEW STUDENT
# ---------------------------------

@app.route("/students/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_student():

    if request.method == "POST":

        data = request.form

        photo = request.files.get("photo")
        photo_name = save_student_photo(photo)

        if photo and photo.filename and not photo_name:
            flash("Please upload a valid JPG or PNG image.", "danger")
            return render_template("add_student.html", student=None)

        connection = get_db_connection()

        if not connection:
            flash("Database connection failed.", "danger")
            return render_template("add_student.html", student=None)

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                INSERT INTO students
                (
                    name, enrollment_number, course,
                    department, semester, dob, contact,
                    email, address, photo
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    data.get("name"),
                    data.get("enrollment_number"),
                    data.get("course"),
                    data.get("department"),
                    data.get("semester"),
                    data.get("dob"),
                    data.get("contact"),
                    data.get("email"),
                    data.get("address"),
                    photo_name
                )
            )

            # Get the ID of the newly registered student.
            student_id = cursor.lastrowid

            # Create the student's login account automatically.
            # Initial username and temporary password are the enrollment number.
            enrollment_number = data.get("enrollment_number", "").strip()

            hashed_student_password = bcrypt.generate_password_hash(
                enrollment_number
            ).decode("utf-8")

            cursor.execute(
                """
                INSERT INTO student_accounts
                    (student_id, username, password,
                     can_edit_profile, profile_edit_used)
                VALUES (%s, %s, %s, TRUE, FALSE)
                """,
                (
                    student_id,
                    enrollment_number,
                    hashed_student_password
                )
            )

            # Save the student record and account together.
            connection.commit()

            flash(
                "Student registered successfully! "
                "A student login account has also been created.",
                "success"
            )

            return redirect(url_for("students"))

        except Exception as error:

            connection.rollback()

            print("Student registration error:", error)

            flash(
                "Unable to register student. Check the details "
                "and enrollment number.",
                "danger"
            )

        finally:
            cursor.close()
            connection.close()

    return render_template("add_student.html", student=None)


# ---------------------------------
# EDIT STUDENT
# ---------------------------------

@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_student(student_id):

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return redirect(url_for("students"))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT * FROM students WHERE student_id = %s",
            (student_id,)
        )

        student = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("students"))

    if request.method == "POST":

        data = request.form

        photo = request.files.get("photo")

        # Keep the existing photograph if no new one is selected.
        photo_name = student["photo"]

        if photo and photo.filename:

            new_photo = save_student_photo(photo)

            if not new_photo:
                flash("Please upload a valid JPG or PNG image.", "danger")
                return render_template("add_student.html", student=student)

            photo_name = new_photo

        connection = get_db_connection()

        if not connection:
            flash("Database connection failed.", "danger")
            return redirect(url_for("students"))

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                UPDATE students SET
                    name = %s,
                    enrollment_number = %s,
                    course = %s,
                    department = %s,
                    semester = %s,
                    dob = %s,
                    contact = %s,
                    email = %s,
                    address = %s,
                    photo = %s
                WHERE student_id = %s
                """,
                (
                    data.get("name"),
                    data.get("enrollment_number"),
                    data.get("course"),
                    data.get("department"),
                    data.get("semester"),
                    data.get("dob"),
                    data.get("contact"),
                    data.get("email"),
                    data.get("address"),
                    photo_name,
                    student_id
                )
            )

            connection.commit()

            flash("Student details updated successfully!", "success")

            return redirect(url_for("students"))

        except Exception as error:

            connection.rollback()

            print("Student update error:", error)

            flash("Unable to update student details.", "danger")

        finally:
            cursor.close()
            connection.close()

    return render_template("add_student.html", student=student)


# ---------------------------------
# DELETE STUDENT
# ---------------------------------

@app.route("/students/delete/<int:student_id>", methods=["POST"])
@login_required
@admin_required
def delete_student(student_id):

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return redirect(url_for("students"))

    cursor = connection.cursor()

    try:

        cursor.execute(
            "DELETE FROM students WHERE student_id = %s",
            (student_id,)
        )

        connection.commit()

        if cursor.rowcount > 0:
            flash("Student deleted successfully!", "success")
        else:
            flash("Student not found.", "danger")

    except Exception as error:

        connection.rollback()

        print("Student deletion error:", error)

        flash("Unable to delete student.", "danger")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("students"))


# ---------------------------------
# GENERATE STUDENT ID CARD
# ---------------------------------

@app.route("/students/id-card/<int:student_id>")
@login_required
@admin_required
def id_card(student_id):

    connection = get_db_connection()

    if not connection:
        flash("Database connection failed.", "danger")
        return redirect(url_for("students"))

    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            "SELECT * FROM students WHERE student_id = %s",
            (student_id,)
        )

        student = cursor.fetchone()

        if student:

            cursor.execute(
                """
                UPDATE students
                SET id_card_generated = TRUE
                WHERE student_id = %s
                """,
                (student_id,)
            )

            connection.commit()

    finally:
        cursor.close()
        connection.close()

    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("students"))

    return render_template("id_card.html", student=student)


# ---------------------------------
# RUN APPLICATION
# ---------------------------------

if __name__ == "__main__":

    print("STEP 1: Creating database tables...")
    create_tables()

    print("STEP 2: Creating admin account...")
    create_default_admin()

    print("STEP 3: Starting Flask server...")
    app.run(debug=True)
