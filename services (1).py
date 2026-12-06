"""
services.py
The link between the screens (main.py), the OOP classes (models.py) and PostgreSQL (database.py).

- Rows read from the database are turned into objects (Student, Lecturer, Course, Result ...).
- Objects are validated by their own setters BEFORE anything is saved.
- Every SQL statement uses %s placeholders (parameterised queries, no SQL injection).
- The database's own functions, views, stored procedures and triggers do the heavy work.
"""

import csv

from database import Database
from models import Course, Lecturer, LecturerUser, RecordManager, Student, StudentUser, User


class ExamResultsService:
    def __init__(self, db=None):
        self.db = db or Database()
        # in-memory collections (data structures from models.py)
        self.students = RecordManager(lambda s: s.student_no)
        self.lecturers = RecordManager(lambda l: l.staff_no)
        self.courses = RecordManager(lambda c: c.course_code)

    # ------------------------------------------------------------------ login
    def login(self, username, password):
        row = self.db.fetch_one(
            "SELECT user_id, username, password, role, lecturer_id, student_id, is_active "
            "FROM users WHERE username = %s", (username.strip(),))
        if row is None or not User.check_password(password, row["password"]):
            raise ValueError("Wrong username or password.")
        if not row["is_active"]:
            raise ValueError("This account has been disabled. Please contact the Exams Office.")
        return User.from_db_row(row)

    ROLES = ("Admin", "Lecturer", "Student")

    def login_as(self, username, password, role, person_id=None):
        """
        Log in and open the chosen role.
        - A Lecturer or Student account opens its own role.
        - An Admin account (e.g. the team account team.work) may open ANY role:
          for Lecturer or Student it must choose which lecturer or student to view as.
        """
        user = self.login(username, password)
        if role == user.get_role():
            return user
        if user.get_role() == "Admin":
            if not person_id:
                raise ValueError(f"Choose which {role.lower()} to view as.")
            if role == "Lecturer":
                viewed = LecturerUser(user.user_id, user.username, person_id)
            else:
                viewed = StudentUser(user.user_id, user.username, person_id)
            viewed.viewed_by = user.username
            return viewed
        raise ValueError(f"'{username}' is a {user.get_role()} account. "
                         f"Choose '{user.get_role()}' in 'Log in as'.")

    def people(self, role):
        """Lecturers or students for the 'View as' list on the login screen."""
        if role == "Lecturer":
            return self.db.fetch_all(
                "SELECT l.lecturer_id AS id, concat_ws(' ', l.title, l.first_name, l.last_name) || ' - ' || "
                "       COALESCE(string_agg(DISTINCT c.course_code, ', '), 'no courses') AS label "
                "FROM lecturers l LEFT JOIN course_offerings co ON co.lecturer_id = l.lecturer_id "
                "LEFT JOIN courses c ON c.course_id = co.course_id "
                "GROUP BY l.lecturer_id ORDER BY l.staff_no")
        return self.db.fetch_all(
            "SELECT student_id AS id, student_no || ' - ' || concat_ws(' ', first_name, middle_name, last_name) || "
            "       CASE WHEN status <> 'Active' THEN ' (' || status || ')' ELSE '' END AS label "
            "FROM students ORDER BY student_no")

    def lecturer_courses(self, lecturer_id):
        return self.db.fetch_all(
            "SELECT co.offering_id, c.course_code, c.course_title, sm.academic_year || ' ' || sm.term AS semester, "
            "       COUNT(DISTINCT e.enrolment_id) AS students, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Draft')     AS draft, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Submitted') AS submitted, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Approved')  AS approved, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Published') AS published, "
            "       ROUND(AVG(r.coursework_mark + r.exam_mark), 1) AS average_total, "
            "       fn_course_pass_rate(co.offering_id) AS pass_rate_percent "
            "FROM course_offerings co "
            "JOIN courses c    ON c.course_id    = co.course_id "
            "JOIN semesters sm ON sm.semester_id = co.semester_id "
            "LEFT JOIN enrolments e ON e.offering_id = co.offering_id "
            "LEFT JOIN results r    ON r.enrolment_id = e.enrolment_id "
            "WHERE co.lecturer_id = %s "
            "GROUP BY co.offering_id, c.course_code, c.course_title, sm.academic_year, sm.term, sm.start_date "
            "ORDER BY sm.start_date DESC, c.course_code", (lecturer_id,))

    def student_profile(self, student_id):
        return self.db.fetch_one(
            "SELECT student_no, full_name, gender, date_of_birth, email, phone, programme_name, faculty_name, "
            "       enrolment_year, status FROM vw_student_details WHERE student_id = %s", (student_id,))

    def student_enrolments(self, student_id):
        return self.db.fetch_all(
            "SELECT sm.academic_year, sm.term, c.course_code, c.course_title, c.credit_hours, "
            "       concat_ws(' ', l.title, l.first_name, l.last_name) AS lecturer, e.enrolled_on, "
            "       CASE WHEN r.status = 'Published' THEN fn_get_grade(r.coursework_mark + r.exam_mark) END AS grade, "
            "       CASE WHEN r.status = 'Published' THEN 'Published' "
            "            WHEN r.result_id IS NULL    THEN 'Not marked yet' "
            "            ELSE 'Being marked / approved' END AS result_status "
            "FROM enrolments e "
            "JOIN course_offerings co ON co.offering_id = e.offering_id "
            "JOIN courses c    ON c.course_id    = co.course_id "
            "JOIN semesters sm ON sm.semester_id = co.semester_id "
            "JOIN lecturers l  ON l.lecturer_id  = co.lecturer_id "
            "LEFT JOIN results r ON r.enrolment_id = e.enrolment_id "
            "WHERE e.student_id = %s ORDER BY sm.start_date DESC, c.course_code", (student_id,))

    def display_name(self, user):
        """Full name shown at the top of the window."""
        if user.get_role() == "Student":
            row = self.db.fetch_one("SELECT full_name, student_no, programme_name FROM vw_student_details "
                                    "WHERE student_id = %s", (user.student_id,))
            return f"{row['full_name']} ({row['student_no']}, {row['programme_name']})"
        if user.get_role() == "Lecturer":
            row = self.db.fetch_one("SELECT concat_ws(' ', title, first_name, last_name) AS name "
                                    "FROM lecturers WHERE lecturer_id = %s", (user.lecturer_id,))
            return row["name"]
        return "Exams Office (Administrator)"

    # ----------------------------------------------------------- lookup lists
    def programmes(self):
        return self.db.fetch_all("SELECT programme_id, programme_code, programme_name FROM programmes "
                                 "ORDER BY programme_code")

    def faculties(self):
        return self.db.fetch_all("SELECT faculty_id, faculty_name FROM faculties ORDER BY faculty_name")

    def semesters(self):
        return self.db.fetch_all("SELECT semester_id, academic_year, term, is_current FROM semesters "
                                 "ORDER BY start_date DESC")

    # ---------------------------------------------------------------- students
    def load_students(self):
        rows = self.db.fetch_all(
            "SELECT s.*, p.programme_code FROM students s "
            "JOIN programmes p ON p.programme_id = s.programme_id ORDER BY s.student_no")
        self.students.load(Student.from_db_row(r) for r in rows)
        return self.students.all()

    def add_student(self, student):
        data = student.to_dict()
        row = self.db.execute(
            "INSERT INTO students (student_no, first_name, middle_name, last_name, gender, date_of_birth, "
            "email, phone, programme_id, enrolment_year, status) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING student_id",
            tuple(data.values()))
        student.id = row["student_id"]
        return student

    def update_student(self, student):
        data = student.to_dict()
        return self.db.execute(
            "UPDATE students SET student_no=%s, first_name=%s, middle_name=%s, last_name=%s, gender=%s, "
            "date_of_birth=%s, email=%s, phone=%s, programme_id=%s, enrolment_year=%s, status=%s "
            "WHERE student_id=%s", tuple(data.values()) + (student.id,))

    def delete_student(self, student_id):
        return self.db.execute("DELETE FROM students WHERE student_id = %s", (student_id,))

    # --------------------------------------------------------------- lecturers
    def load_lecturers(self):
        rows = self.db.fetch_all(
            "SELECT l.*, f.faculty_name FROM lecturers l "
            "JOIN faculties f ON f.faculty_id = l.faculty_id ORDER BY l.staff_no")
        self.lecturers.load(Lecturer.from_db_row(r) for r in rows)
        return self.lecturers.all()

    def add_lecturer(self, lecturer):
        row = self.db.execute(
            "INSERT INTO lecturers (staff_no, title, first_name, middle_name, last_name, email, phone, faculty_id) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING lecturer_id",
            tuple(lecturer.to_dict().values()))
        lecturer.id = row["lecturer_id"]
        return lecturer

    def update_lecturer(self, lecturer):
        return self.db.execute(
            "UPDATE lecturers SET staff_no=%s, title=%s, first_name=%s, middle_name=%s, last_name=%s, "
            "email=%s, phone=%s, faculty_id=%s WHERE lecturer_id=%s",
            tuple(lecturer.to_dict().values()) + (lecturer.id,))

    def delete_lecturer(self, lecturer_id):
        return self.db.execute("DELETE FROM lecturers WHERE lecturer_id = %s", (lecturer_id,))

    # ----------------------------------------------------------------- courses
    def load_courses(self):
        rows = self.db.fetch_all(
            "SELECT c.*, p.programme_code FROM courses c "
            "JOIN programmes p ON p.programme_id = c.programme_id ORDER BY c.course_code")
        self.courses.load(Course.from_db_row(r) for r in rows)
        return self.courses.all()

    def add_course(self, course):
        row = self.db.execute(
            "INSERT INTO courses (course_code, course_title, credit_hours, semester_level, programme_id) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING course_id", tuple(course.to_dict().values()))
        course.course_id = row["course_id"]
        return course

    def update_course(self, course):
        return self.db.execute(
            "UPDATE courses SET course_code=%s, course_title=%s, credit_hours=%s, semester_level=%s, "
            "programme_id=%s WHERE course_id=%s", tuple(course.to_dict().values()) + (course.course_id,))

    def delete_course(self, course_id):
        return self.db.execute("DELETE FROM courses WHERE course_id = %s", (course_id,))

    # -------------------------------------------------------------- offerings
    def offerings(self, semester_id=None, lecturer_id=None):
        return self.db.fetch_all(
            "SELECT co.offering_id, c.course_code, c.course_title, co.semester_id, sm.academic_year, sm.term, "
            "       sm.is_current, l.first_name || ' ' || l.last_name AS lecturer "
            "FROM course_offerings co "
            "JOIN courses c    ON c.course_id    = co.course_id "
            "JOIN semesters sm ON sm.semester_id = co.semester_id "
            "JOIN lecturers l  ON l.lecturer_id  = co.lecturer_id "
            "WHERE (%s IS NULL OR co.semester_id = %s) AND (%s IS NULL OR co.lecturer_id = %s) "
            "ORDER BY sm.is_current DESC, sm.start_date DESC, c.course_code",
            (semester_id, semester_id, lecturer_id, lecturer_id))

    # ------------------------------------------------------------- enrolments
    def enrol(self, student_no, course_code, semester_id):
        # stored procedure sp_enrol_student checks everything; trigger blocks inactive students
        return self.db.call_procedure("sp_enrol_student", (student_no, course_code, semester_id))

    def enrolments_for_offering(self, offering_id):
        return self.db.fetch_all(
            "SELECT e.enrolment_id, s.student_no, concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS student_name, "
            "       s.status AS student_status, e.enrolled_on, COALESCE(r.status, 'No result yet') AS result_status "
            "FROM enrolments e JOIN students s ON s.student_id = e.student_id "
            "LEFT JOIN results r ON r.enrolment_id = e.enrolment_id "
            "WHERE e.offering_id = %s ORDER BY s.student_no", (offering_id,))

    def remove_enrolment(self, enrolment_id):
        return self.db.execute("DELETE FROM enrolments WHERE enrolment_id = %s", (enrolment_id,))

    # ------------------------------------------------------------------ exams
    def timetable(self, user):
        base = ("SELECT DISTINCT t.exam_id, e.offering_id, t.academic_year, t.term, t.course_code, t.course_title, "
                "t.lecturer, t.exam_date, t.start_time, t.end_time, t.duration_mins, t.venue, t.candidates "
                "FROM vw_exam_timetable t JOIN exams e ON e.exam_id = t.exam_id ")
        role = user.get_role()
        if role == "Student":
            return self.db.fetch_all(base + "JOIN enrolments en ON en.offering_id = e.offering_id "
                                     "WHERE en.student_id = %s ORDER BY t.exam_date, t.start_time",
                                     (user.student_id,))
        if role == "Lecturer":
            return self.db.fetch_all(base + "JOIN course_offerings co ON co.offering_id = e.offering_id "
                                     "WHERE co.lecturer_id = %s ORDER BY t.exam_date, t.start_time",
                                     (user.lecturer_id,))
        return self.db.fetch_all(base + "ORDER BY t.exam_date, t.start_time")

    def add_exam(self, exam):
        return self.db.execute(
            "INSERT INTO exams (offering_id, exam_date, start_time, duration_mins, venue) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING exam_id",
            (exam.offering_id, exam.exam_date, exam.start_time, exam.duration_mins, exam.venue))

    def update_exam(self, exam_id, exam):
        return self.db.execute(
            "UPDATE exams SET offering_id=%s, exam_date=%s, start_time=%s, duration_mins=%s, venue=%s "
            "WHERE exam_id=%s",
            (exam.offering_id, exam.exam_date, exam.start_time, exam.duration_mins, exam.venue, exam_id))

    def delete_exam(self, exam_id):
        return self.db.execute("DELETE FROM exams WHERE exam_id = %s", (exam_id,))

    # ------------------------------------------------------------------ marks
    def mark_sheet(self, offering_id):
        return self.db.fetch_all(
            "SELECT e.enrolment_id, s.student_no, concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS student_name, "
            "       r.coursework_mark, r.exam_mark, (r.coursework_mark + r.exam_mark) AS total, "
            "       fn_get_grade(r.coursework_mark + r.exam_mark) AS grade, "
            "       COALESCE(r.status, 'No result yet') AS status "
            "FROM enrolments e JOIN students s ON s.student_id = e.student_id "
            "LEFT JOIN results r ON r.enrolment_id = e.enrolment_id "
            "WHERE e.offering_id = %s ORDER BY s.student_no", (offering_id,))

    def record_marks(self, result):
        # stored procedure sp_record_marks; the trigger protects approved/published results
        return self.db.call_procedure("sp_record_marks",
                                      (result.enrolment_id, result.coursework_mark, result.exam_mark))

    def submit_results(self, offering_id):
        return self.db.call_procedure("sp_submit_results", (offering_id,))

    # ---------------------------------------------------- approve and publish
    def offering_status_summary(self):
        return self.db.fetch_all(
            "SELECT co.offering_id, c.course_code, c.course_title, sm.academic_year || ' ' || sm.term AS semester, "
            "       l.first_name || ' ' || l.last_name AS lecturer, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Draft')     AS draft, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Submitted') AS submitted, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Approved')  AS approved, "
            "       COUNT(r.result_id) FILTER (WHERE r.status = 'Published') AS published "
            "FROM course_offerings co "
            "JOIN courses c    ON c.course_id    = co.course_id "
            "JOIN semesters sm ON sm.semester_id = co.semester_id "
            "JOIN lecturers l  ON l.lecturer_id  = co.lecturer_id "
            "LEFT JOIN enrolments e ON e.offering_id = co.offering_id "
            "LEFT JOIN results r    ON r.enrolment_id = e.enrolment_id "
            "GROUP BY co.offering_id, c.course_code, c.course_title, sm.academic_year, sm.term, sm.start_date, "
            "         l.first_name, l.last_name "
            "ORDER BY sm.start_date DESC, c.course_code")

    def result_details(self, offering_id):
        return self.db.fetch_all(
            "SELECT student_no, student_name, coursework_mark, exam_mark, total_mark, grade, outcome, status "
            "FROM vw_result_details WHERE offering_id = %s ORDER BY student_no", (offering_id,))

    def approve(self, offering_id, admin_user_id):
        return self.db.call_procedure("sp_approve_results", (offering_id, admin_user_id))

    def publish(self, offering_id):
        return self.db.call_procedure("sp_publish_results", (offering_id,))

    # ------------------------------------------------------- student portal
    def transcript(self, student_id):
        return self.db.fetch_all(
            "SELECT academic_year, term, course_code, course_title, credit_hours, total_mark, grade, "
            "       grade_point, outcome FROM vw_published_transcript "
            "WHERE student_id = %s ORDER BY academic_year, term, course_code", (student_id,))

    def gpa(self, student_id):
        row = self.db.fetch_one("SELECT fn_student_gpa(%s) AS cgpa, fn_classification(fn_student_gpa(%s)) AS cls",
                                (student_id, student_id))
        return float(row["cgpa"]), row["cls"]

    # ---------------------------------------------------------------- reports
    def report(self, name):
        if name == "Course performance":
            return self.db.fetch_all(
                "SELECT course_code, course_title, academic_year, term, lecturer, students_with_marks, "
                "average_mark, highest_mark, lowest_mark, passed, failed, pass_rate_percent "
                "FROM vw_course_performance ORDER BY academic_year, term, course_code")
        if name == "Grade distribution (published)":
            return self.db.fetch_all(
                "SELECT g.letter AS grade, g.remark, COUNT(r.result_id) AS number_of_results "
                "FROM grade_scale g LEFT JOIN results r ON r.status = 'Published' "
                "AND (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark "
                "GROUP BY g.letter, g.remark, g.grade_point ORDER BY g.grade_point DESC")
        if name == "Student CGPA and classification":
            return self.db.fetch_all(
                "SELECT student_no, student_name, programme_code, cgpa, classification "
                "FROM vw_student_gpa ORDER BY cgpa DESC, student_no")
        if name == "Students on probation":
            return self.db.fetch_all(
                "SELECT student_no, student_name, programme_code, cgpa FROM vw_student_gpa "
                "WHERE classification = 'Probation' AND cgpa > 0 ORDER BY cgpa")
        raise ValueError(f"Unknown report: {name}")

    REPORTS = ("Course performance", "Grade distribution (published)",
               "Student CGPA and classification", "Students on probation")

    def audit_log(self, limit=200):
        return self.db.fetch_all(
            "SELECT log_id, table_name, action, record_id, "
            "       old_data->>'status' AS old_status, new_data->>'status' AS new_status, "
            "       old_data->>'exam_mark' AS old_exam_mark, new_data->>'exam_mark' AS new_exam_mark, "
            "       changed_by, changed_at "
            "FROM audit_log ORDER BY log_id DESC LIMIT %s", (limit,))

    # ----------------------------------------------------------------- export
    @staticmethod
    def export_csv(path, headers, rows):
        """Save any table to a CSV file (DPG: users own and can move their data)."""
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)
        return len(rows)
