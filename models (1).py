"""
models.py
OOP classes for the Digital Exam & Results Management System.

Where each OOP requirement of the PROG211 brief is shown:
  Task 2  Classes & objects ..... Person, Student, Lecturer, Course, Exam, Result, User, RecordManager
          instance methods ...... e.g. Result.total, Student.is_active()
          class methods ......... Student.from_db_row(), Person.total_created(), User.from_db_row()
          static methods ........ Person.is_valid_email(), Result.is_valid_mark(), GradeCalculator.*
  Task 3  Data structures ....... RecordManager (dict + list); tuples for fixed values (GRADE_SCALE)
  Task 4  Encapsulation ......... private attributes (self.__name) with @property getters/setters
  Task 5  Inheritance ........... single: Admin(User)
                                  hierarchical: Student(Person) and Lecturer(Person)
                                  multiple: Student(Person, ExportableMixin)
                                  super() is used in every subclass __init__
  Task 6  Polymorphism .......... display_info(), get_role(), allowed_tabs() overridden in subclasses
          Abstract base classes . Person(ABC) and User(ABC) with @abstractmethod
"""

import hmac
import re
from abc import ABC, abstractmethod
from datetime import date, datetime, time, timedelta
from decimal import Decimal

# ----------------------------------------------------------------------------
# Fixed values stored as TUPLES (immutable: they cannot be changed by mistake)
# ----------------------------------------------------------------------------
# (letter, min mark, max mark, grade point, remark) - same as the grade_scale table
GRADE_SCALE = (
    ("A", 70, 100, 4.0, "Distinction"),
    ("B", 60, 69.99, 3.0, "Very Good"),
    ("C", 50, 59.99, 2.0, "Good"),
    ("D", 40, 49.99, 1.0, "Pass"),
    ("F", 0, 39.99, 0.0, "Fail"),
)
COURSEWORK_MAX = 40
EXAM_MAX = 60
PASS_MARK = 40
GENDERS = ("M", "F")
STUDENT_STATUSES = ("Active", "Suspended", "Graduated", "Withdrawn")
LECTURER_TITLES = ("Mr", "Mrs", "Ms", "Dr", "Prof")
RESULT_WORKFLOW = ("Draft", "Submitted", "Approved", "Published")


def _to_float(value):
    """PostgreSQL NUMERIC values arrive as Decimal; convert them to float."""
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return float(value)
    return float(value)


# ============================================================================
# Helper class with STATIC methods only (no object needed)
# ============================================================================
class GradeCalculator:
    """Turns marks into grades, grade points, GPA and degree classification."""

    @staticmethod
    def grade_for(total):
        if total is None:
            return None
        for letter, minimum, _maximum, _point, _remark in GRADE_SCALE:
            if total >= minimum:
                return letter
        return "F"

    @staticmethod
    def grade_point_for(total):
        if total is None:
            return None
        for _letter, minimum, _maximum, point, _remark in GRADE_SCALE:
            if total >= minimum:
                return point
        return 0.0

    @staticmethod
    def remark_for(total):
        if total is None:
            return "Incomplete"
        for _letter, minimum, _maximum, _point, remark in GRADE_SCALE:
            if total >= minimum:
                return remark
        return "Fail"

    @staticmethod
    def gpa(grade_points_and_credits):
        """GPA = sum(grade point x credits) / sum(credits).
        Takes a list of tuples: [(grade_point, credit_hours), ...]"""
        total_credits = sum(credits for _point, credits in grade_points_and_credits)
        if total_credits == 0:
            return 0.0
        weighted = sum(point * credits for point, credits in grade_points_and_credits)
        return round(weighted / total_credits, 2)

    @staticmethod
    def classification(cgpa):
        if cgpa >= 3.60:
            return "First Class"
        if cgpa >= 3.00:
            return "Second Class Upper"
        if cgpa >= 2.50:
            return "Second Class Lower"
        if cgpa >= 2.00:
            return "Pass"
        return "Probation"


# ============================================================================
# MIXIN (used for MULTIPLE INHERITANCE)
# ============================================================================
class ExportableMixin:
    """Adds CSV export to any class that has a to_dict() method (DPG: data portability)."""

    def csv_header(self):
        return list(self.to_dict().keys())

    def to_csv_row(self):
        return ["" if value is None else str(value) for value in self.to_dict().values()]


# ============================================================================
# ABSTRACT BASE CLASS: Person
# ============================================================================
class Person(ABC):
    """Abstract parent of Student and Lecturer. You cannot create a Person directly."""

    _count = 0  # class attribute: shared by all Person objects

    def __init__(self, first_name, last_name, email, middle_name=None, phone=None, person_id=None):
        self.__id = person_id
        self.first_name = first_name      # these lines go through the setters below,
        self.last_name = last_name        # so bad data is refused straight away
        self.middle_name = middle_name
        self.email = email
        self.phone = phone
        Person._count += 1

    # ---- encapsulation: private attributes + @property ----
    @property
    def id(self):
        return self.__id

    @id.setter
    def id(self, value):
        self.__id = value

    @property
    def first_name(self):
        return self.__first_name

    @first_name.setter
    def first_name(self, value):
        value = (value or "").strip()
        if not value:
            raise ValueError("First name is required.")
        self.__first_name = value

    @property
    def middle_name(self):
        return self.__middle_name

    @middle_name.setter
    def middle_name(self, value):
        value = (value or "").strip()
        self.__middle_name = value or None

    @property
    def last_name(self):
        return self.__last_name

    @last_name.setter
    def last_name(self, value):
        value = (value or "").strip()
        if not value:
            raise ValueError("Last name is required.")
        self.__last_name = value

    @property
    def email(self):
        return self.__email

    @email.setter
    def email(self, value):
        value = (value or "").strip().lower()
        if not Person.is_valid_email(value):
            raise ValueError(f"'{value}' is not a valid email address.")
        self.__email = value

    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self, value):
        value = (value or "").strip()
        self.__phone = value or None

    @property
    def full_name(self):
        return " ".join(part for part in (self.first_name, self.middle_name, self.last_name) if part)

    # ---- static and class methods ----
    @staticmethod
    def is_valid_email(email):
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""))

    @classmethod
    def total_created(cls):
        return Person._count

    # ---- abstract methods: every subclass MUST write its own version ----
    @abstractmethod
    def get_role(self):
        pass

    @abstractmethod
    def display_info(self):
        pass

    def __str__(self):
        return self.display_info()


# ============================================================================
# Student  ->  hierarchical + multiple inheritance
# ============================================================================
class Student(Person, ExportableMixin):
    def __init__(self, student_no, first_name, last_name, gender, email, programme_id,
                 enrolment_year, middle_name=None, date_of_birth=None, phone=None,
                 status="Active", student_id=None, programme_code=None):
        super().__init__(first_name, last_name, email, middle_name, phone, student_id)
        self.student_no = student_no
        self.gender = gender
        self.programme_id = programme_id
        self.enrolment_year = enrolment_year
        self.date_of_birth = date_of_birth
        self.status = status
        self.programme_code = programme_code

    @property
    def student_no(self):
        return self.__student_no

    @student_no.setter
    def student_no(self, value):
        value = (value or "").strip().upper()
        if not value:
            raise ValueError("Student number is required.")
        self.__student_no = value

    @property
    def gender(self):
        return self.__gender

    @gender.setter
    def gender(self, value):
        if value not in GENDERS:
            raise ValueError("Gender must be M or F.")
        self.__gender = value

    @property
    def enrolment_year(self):
        return self.__enrolment_year

    @enrolment_year.setter
    def enrolment_year(self, value):
        value = int(value)
        if not 2000 <= value <= 2100:
            raise ValueError("Enrolment year must be between 2000 and 2100.")
        self.__enrolment_year = value

    @property
    def date_of_birth(self):
        return self.__date_of_birth

    @date_of_birth.setter
    def date_of_birth(self, value):
        if value is not None and value >= date.today():
            raise ValueError("Date of birth must be in the past.")
        self.__date_of_birth = value

    @property
    def status(self):
        return self.__status

    @status.setter
    def status(self, value):
        if value not in STUDENT_STATUSES:
            raise ValueError(f"Status must be one of {', '.join(STUDENT_STATUSES)}.")
        self.__status = value

    def is_active(self):
        return self.status == "Active"

    def get_role(self):                      # polymorphism (overrides Person)
        return "Student"

    def display_info(self):                  # polymorphism (overrides Person)
        return f"[Student] {self.student_no} - {self.full_name} ({self.programme_code or 'programme ' + str(self.programme_id)}, {self.status})"

    def to_dict(self):
        return {
            "student_no": self.student_no, "first_name": self.first_name,
            "middle_name": self.middle_name, "last_name": self.last_name,
            "gender": self.gender, "date_of_birth": self.date_of_birth,
            "email": self.email, "phone": self.phone, "programme_id": self.programme_id,
            "enrolment_year": self.enrolment_year, "status": self.status,
        }

    @classmethod
    def from_db_row(cls, row):
        """Create a Student object from one database row (a dictionary)."""
        return cls(row["student_no"], row["first_name"], row["last_name"], row["gender"],
                   row["email"], row["programme_id"], row["enrolment_year"],
                   middle_name=row.get("middle_name"), date_of_birth=row.get("date_of_birth"),
                   phone=row.get("phone"), status=row.get("status", "Active"),
                   student_id=row.get("student_id"), programme_code=row.get("programme_code"))


# ============================================================================
# Lecturer  ->  hierarchical + multiple inheritance
# ============================================================================
class Lecturer(Person, ExportableMixin):
    def __init__(self, staff_no, first_name, last_name, email, faculty_id, title=None,
                 middle_name=None, phone=None, lecturer_id=None, faculty_name=None):
        super().__init__(first_name, last_name, email, middle_name, phone, lecturer_id)
        self.staff_no = staff_no
        self.title = title
        self.faculty_id = faculty_id
        self.faculty_name = faculty_name

    @property
    def staff_no(self):
        return self.__staff_no

    @staff_no.setter
    def staff_no(self, value):
        value = (value or "").strip().upper()
        if not value:
            raise ValueError("Staff number is required.")
        self.__staff_no = value

    @property
    def title(self):
        return self.__title

    @title.setter
    def title(self, value):
        if value and value not in LECTURER_TITLES:
            raise ValueError(f"Title must be one of {', '.join(LECTURER_TITLES)}.")
        self.__title = value or None

    def get_role(self):
        return "Lecturer"

    def display_info(self):
        name = f"{self.title} {self.full_name}" if self.title else self.full_name
        return f"[Lecturer] {self.staff_no} - {name} ({self.faculty_name or 'faculty ' + str(self.faculty_id)})"

    def to_dict(self):
        return {
            "staff_no": self.staff_no, "title": self.title, "first_name": self.first_name,
            "middle_name": self.middle_name, "last_name": self.last_name,
            "email": self.email, "phone": self.phone, "faculty_id": self.faculty_id,
        }

    @classmethod
    def from_db_row(cls, row):
        return cls(row["staff_no"], row["first_name"], row["last_name"], row["email"],
                   row["faculty_id"], title=row.get("title"), middle_name=row.get("middle_name"),
                   phone=row.get("phone"), lecturer_id=row.get("lecturer_id"),
                   faculty_name=row.get("faculty_name"))


# ============================================================================
# Course
# ============================================================================
class Course(ExportableMixin):
    def __init__(self, course_code, course_title, credit_hours, semester_level, programme_id,
                 course_id=None, programme_code=None):
        self.__course_id = course_id
        self.course_code = course_code
        self.course_title = course_title
        self.credit_hours = credit_hours
        self.semester_level = semester_level
        self.programme_id = programme_id
        self.programme_code = programme_code

    @property
    def course_id(self):
        return self.__course_id

    @course_id.setter
    def course_id(self, value):
        self.__course_id = value

    @property
    def course_code(self):
        return self.__course_code

    @course_code.setter
    def course_code(self, value):
        value = (value or "").strip().upper()
        if not value or len(value) > 10:
            raise ValueError("Course code is required (up to 10 characters).")
        self.__course_code = value

    @property
    def course_title(self):
        return self.__course_title

    @course_title.setter
    def course_title(self, value):
        value = (value or "").strip()
        if not value:
            raise ValueError("Course title is required.")
        self.__course_title = value

    @property
    def credit_hours(self):
        return self.__credit_hours

    @credit_hours.setter
    def credit_hours(self, value):
        value = int(value)
        if not 1 <= value <= 6:
            raise ValueError("Credit hours must be between 1 and 6.")
        self.__credit_hours = value

    @property
    def semester_level(self):
        return self.__semester_level

    @semester_level.setter
    def semester_level(self, value):
        value = int(value)
        if not 1 <= value <= 8:
            raise ValueError("Semester level must be between 1 and 8.")
        self.__semester_level = value

    def display_info(self):
        return f"[Course] {self.course_code} - {self.course_title} ({self.credit_hours} credits)"

    def __str__(self):
        return self.display_info()

    def to_dict(self):
        return {
            "course_code": self.course_code, "course_title": self.course_title,
            "credit_hours": self.credit_hours, "semester_level": self.semester_level,
            "programme_id": self.programme_id,
        }

    @classmethod
    def from_db_row(cls, row):
        return cls(row["course_code"], row["course_title"], row["credit_hours"],
                   row["semester_level"], row["programme_id"], course_id=row.get("course_id"),
                   programme_code=row.get("programme_code"))


# ============================================================================
# Exam
# ============================================================================
class Exam:
    def __init__(self, offering_id, exam_date, start_time, venue, duration_mins=120, exam_id=None):
        self.__exam_id = exam_id
        self.offering_id = offering_id
        self.exam_date = exam_date
        self.start_time = start_time
        self.duration_mins = duration_mins
        self.venue = venue

    @property
    def exam_id(self):
        return self.__exam_id

    @property
    def duration_mins(self):
        return self.__duration_mins

    @duration_mins.setter
    def duration_mins(self, value):
        value = int(value)
        if not 30 <= value <= 240:
            raise ValueError("Exam duration must be between 30 and 240 minutes.")
        self.__duration_mins = value

    @property
    def venue(self):
        return self.__venue

    @venue.setter
    def venue(self, value):
        value = (value or "").strip()
        if not value:
            raise ValueError("Venue is required.")
        self.__venue = value

    @property
    def end_time(self):
        start = datetime.combine(date.today(), self.start_time)
        return (start + timedelta(minutes=self.duration_mins)).time()

    @property
    def time_slot(self):
        """Returns an immutable tuple: (date, start, end)."""
        return (self.exam_date, self.start_time, self.end_time)

    def display_info(self):
        return f"[Exam] {self.exam_date} {self.start_time:%H:%M}-{self.end_time:%H:%M} at {self.venue}"

    def __str__(self):
        return self.display_info()


# ============================================================================
# Result  (strong encapsulation: marks can only be set through validated setters)
# ============================================================================
class Result:
    def __init__(self, enrolment_id, coursework_mark=None, exam_mark=None, status="Draft",
                 result_id=None):
        self.__result_id = result_id
        self.__enrolment_id = enrolment_id
        self.__status = status
        self.coursework_mark = coursework_mark
        self.exam_mark = exam_mark

    @staticmethod
    def is_valid_mark(mark, maximum):
        return mark is None or 0 <= mark <= maximum

    @property
    def result_id(self):
        return self.__result_id

    @property
    def enrolment_id(self):
        return self.__enrolment_id

    @property
    def status(self):
        return self.__status

    @property
    def coursework_mark(self):
        return self.__coursework_mark

    @coursework_mark.setter
    def coursework_mark(self, value):
        value = _to_float(value)
        if not Result.is_valid_mark(value, COURSEWORK_MAX):
            raise ValueError(f"Coursework mark must be between 0 and {COURSEWORK_MAX}.")
        self.__coursework_mark = value

    @property
    def exam_mark(self):
        return self.__exam_mark

    @exam_mark.setter
    def exam_mark(self, value):
        value = _to_float(value)
        if not Result.is_valid_mark(value, EXAM_MAX):
            raise ValueError(f"Exam mark must be between 0 and {EXAM_MAX}.")
        self.__exam_mark = value

    @property
    def is_complete(self):
        return self.coursework_mark is not None and self.exam_mark is not None

    @property
    def total(self):
        if not self.is_complete:
            return None
        return round(self.coursework_mark + self.exam_mark, 2)

    @property
    def grade(self):
        return GradeCalculator.grade_for(self.total)

    @property
    def grade_point(self):
        return GradeCalculator.grade_point_for(self.total)

    @property
    def outcome(self):
        if not self.is_complete:
            return "Incomplete"
        return "Pass" if self.total >= PASS_MARK else "Fail"

    def can_edit_marks(self):
        return self.status in ("Draft", "Submitted")

    def next_status(self):
        position = RESULT_WORKFLOW.index(self.status)
        return RESULT_WORKFLOW[position + 1] if position + 1 < len(RESULT_WORKFLOW) else None

    def display_info(self):
        if not self.is_complete:
            return f"[Result] enrolment {self.enrolment_id}: coursework {self.coursework_mark}, exam not entered ({self.status})"
        return (f"[Result] enrolment {self.enrolment_id}: {self.coursework_mark} + {self.exam_mark} = "
                f"{self.total} -> {self.grade} ({self.outcome}, {self.status})")

    def __str__(self):
        return self.display_info()

    @classmethod
    def from_db_row(cls, row):
        return cls(row["enrolment_id"], row.get("coursework_mark"), row.get("exam_mark"),
                   row.get("status") or "Draft", row.get("result_id"))


# ============================================================================
# ABSTRACT BASE CLASS: User (login accounts) + three subclasses
# ============================================================================
class User(ABC):
    def __init__(self, user_id, username, is_active=True):
        self.__user_id = user_id
        self.__username = username
        self.__is_active = is_active
        self.viewed_by = None      # set when the team/admin account opens this role to view it

    @property
    def user_id(self):
        return self.__user_id

    @property
    def username(self):
        return self.__username

    @property
    def is_active(self):
        return self.__is_active

    @staticmethod
    def check_password(typed_password, saved_password):
        """Compare passwords safely (compare_digest takes the same time for any input)."""
        return hmac.compare_digest(str(typed_password), str(saved_password))

    @classmethod
    def from_db_row(cls, row):
        """Factory: creates the correct subclass for the user's role (polymorphism)."""
        role = row["role"]
        if role == "Admin":
            return Admin(row["user_id"], row["username"], row["is_active"])
        if role == "Lecturer":
            return LecturerUser(row["user_id"], row["username"], row["lecturer_id"], row["is_active"])
        if role == "Student":
            return StudentUser(row["user_id"], row["username"], row["student_id"], row["is_active"])
        raise ValueError(f"Unknown role: {role}")

    @abstractmethod
    def get_role(self):
        pass

    @abstractmethod
    def allowed_tabs(self):
        """Each role sees different screens."""
        pass

    def can_open(self, tab_name):
        return tab_name in self.allowed_tabs()

    def privileges(self):
        """(what this role CAN do, what it CANNOT do). Each subclass gives its own (polymorphism)."""
        return ((), ())

    def __str__(self):
        return f"{self.username} ({self.get_role()})"


class Admin(User):                                       # single inheritance
    def get_role(self):
        return "Admin"

    def allowed_tabs(self):
        return ("Students", "Lecturers", "Courses", "Enrolments", "Exam Timetable",
                "Approve & Publish", "Reports", "Audit Log")

    def privileges(self):
        return (("add, update, delete and search students, lecturers and courses",
                 "enrol students in courses", "schedule exams",
                 "approve and publish results", "view reports and the audit log"),
                ("change a result after it is published",))


class LecturerUser(User):
    def __init__(self, user_id, username, lecturer_id, is_active=True):
        super().__init__(user_id, username, is_active)
        self.lecturer_id = lecturer_id

    def get_role(self):
        return "Lecturer"

    def allowed_tabs(self):
        return ("My Courses", "Mark Entry", "Exam Timetable")

    def privileges(self):
        return (("see only the courses and students you teach",
                 "enter and edit coursework and exam marks (Draft or Submitted)",
                 "submit results to the Exams Office", "see your exam timetable"),
                ("approve or publish results", "change approved or published marks",
                 "add or delete students, lecturers or courses"))


class StudentUser(User):
    def __init__(self, user_id, username, student_id, is_active=True):
        super().__init__(user_id, username, is_active)
        self.student_id = student_id

    def get_role(self):
        return "Student"

    def allowed_tabs(self):
        return ("My Results", "My Enrolments", "Exam Timetable")

    def privileges(self):
        return (("see your own published results, GPA and classification",
                 "download your transcript", "see your profile, enrolled courses and exam timetable"),
                ("see other students' results", "see results that are not yet published",
                 "change any information"))


# ============================================================================
# DATA STRUCTURE: RecordManager (dictionary + list)
# ============================================================================
class RecordManager:
    """
    Keeps many objects in memory.
    - a DICTIONARY gives fast lookup by key (e.g. student number)
    - a LIST is returned for displaying and searching
    """

    def __init__(self, key_function):
        self.__records = {}               # {key: object}
        self.__key_function = key_function

    def add(self, record):
        key = self.__key_function(record)
        if key in self.__records:
            raise KeyError(f"{key} already exists.")
        self.__records[key] = record

    def update(self, old_key, record):
        if old_key not in self.__records:
            raise KeyError(f"{old_key} not found.")
        del self.__records[old_key]
        self.__records[self.__key_function(record)] = record

    def delete(self, key):
        return self.__records.pop(key)

    def get(self, key):
        return self.__records.get(key)

    def all(self):
        return list(self.__records.values())

    def search(self, text):
        text = (text or "").lower().strip()
        if not text:
            return self.all()
        return [r for r in self.__records.values() if text in r.display_info().lower()]

    def display(self):
        return [record.display_info() for record in self.__records.values()]

    def load(self, records):
        self.__records.clear()
        for record in records:
            self.add(record)

    def __len__(self):
        return len(self.__records)

    def __contains__(self, key):
        return key in self.__records

    def __iter__(self):
        return iter(self.__records.values())
