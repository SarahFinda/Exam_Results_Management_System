"""
main.py  -  START THE APPLICATION FROM THIS FILE (open it in VS Code and press the Run button).

Digital Exam & Results Management System (PyQt6 + PostgreSQL)
- Login screen: checks the username and password in the users table.
- After login, each role sees its own tabs (Admin, Lecturer, Student).
- Every tab is a class. CrudTab is a parent class; StudentTab, LecturerTab and
  CourseTab inherit from it and override its methods (inheritance + polymorphism in the GUI).
"""

import sys
from datetime import date

from PyQt6.QtCore import QDate, Qt, QTime
from PyQt6.QtGui import QAction, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateEdit, QDoubleSpinBox,
    QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTabWidget, QTimeEdit, QVBoxLayout, QWidget,
)

from database import Database
from models import (
    GENDERS, LECTURER_TITLES, STUDENT_STATUSES, Admin, Course, Exam, GradeCalculator,
    Lecturer, Result, Student,
)
from services import ExamResultsService

APP_TITLE = "Digital Exam & Results Management System"


STYLE = """
QWidget { font-size: 11pt; }
QMainWindow, QWidget#login { background: #f4f6f9; }
QGroupBox { font-weight: bold; border: 1px solid #b8c2cc; border-radius: 6px; margin-top: 10px; padding-top: 8px; background: white; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #1f4e79; }
QPushButton { background: #1f4e79; color: white; border-radius: 5px; padding: 6px 14px; }
QPushButton:hover { background: #2e6aa3; }
QPushButton:focus { border: 2px solid #f2a900; }
QPushButton#danger { background: #a4262c; }
QPushButton#secondary { background: #5c6b7a; }
QHeaderView::section { background: #1f4e79; color: white; padding: 4px; font-weight: bold; }
QTableWidget { background: white; alternate-background-color: #eef3f8; gridline-color: #d0d7de; }
QLabel#title { font-size: 18pt; font-weight: bold; color: #1f4e79; }
QLabel#big { font-size: 14pt; font-weight: bold; color: #1f4e79; }
QTabBar::tab { padding: 8px 14px; }
QTabBar::tab:selected { background: #1f4e79; color: white; }
"""


# ============================================================================
# Small helper functions used by every screen
# ============================================================================
FRIENDLY_ERRORS = (
    ("violates foreign key constraint", "delete",
     "This record is still being used by other records (for example courses, enrolments or results), "
     "so it cannot be deleted."),
    ("violates foreign key constraint", "", "The selected item does not exist in the database."),
    ("duplicate key value", "", "This record already exists (a number, code, email or username is already used)."),
    ("violates check constraint", "", "A value is outside the allowed range."),
)


def show_error(parent, error):
    """Show a clear, friendly error message. Database errors get a plain-English explanation."""
    message = Database.error_message(error) if hasattr(error, "pgerror") else str(error)
    for pattern, must_contain, friendly in FRIENDLY_ERRORS:
        if pattern in message and must_contain in message:
            message = f"{friendly}\n\nDatabase message: {message}"
            break
    QMessageBox.warning(parent, "Could not complete the action", message)


def show_info(parent, message):
    QMessageBox.information(parent, APP_TITLE, message)


def confirm(parent, question):
    answer = QMessageBox.question(parent, "Please confirm", question,
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


def text(value):
    if value is None:
        return ""
    if hasattr(value, "strftime") and hasattr(value, "hour") and not hasattr(value, "year"):
        return value.strftime("%H:%M")              # TIME values
    if hasattr(value, "strftime") and hasattr(value, "hour"):
        return value.strftime("%Y-%m-%d %H:%M")     # TIMESTAMP values
    return str(value)


def make_table():
    table = QTableWidget()
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setStretchLastSection(True)
    return table


def fill_table(table, headers, rows):
    """rows = list of lists. Fills a QTableWidget."""
    table.setSortingEnabled(False)
    table.clear()
    table.setColumnCount(len(headers))
    table.setRowCount(len(rows))
    table.setHorizontalHeaderLabels([h.replace("_", " ").title() for h in headers])
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(text(value))
            if isinstance(value, (int, float)) or type(value).__name__ == "Decimal":
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(r, c, item)
    table.resizeColumnsToContents()
    table.setSortingEnabled(True)


def fill_table_from_dicts(table, rows, empty_headers=("No data",)):
    headers = list(rows[0].keys()) if rows else list(empty_headers)
    fill_table(table, headers, [list(r.values()) for r in rows])


def export_table(parent, table, suggested_name):
    """Export whatever is shown in a table to a CSV file."""
    path, _ = QFileDialog.getSaveFileName(parent, "Export to CSV", f"{suggested_name}.csv", "CSV files (*.csv)")
    if not path:
        return
    headers = [table.horizontalHeaderItem(c).text() for c in range(table.columnCount())]
    rows = [[table.item(r, c).text() if table.item(r, c) else "" for c in range(table.columnCount())]
            for r in range(table.rowCount())]
    count = ExamResultsService.export_csv(path, headers, rows)
    show_info(parent, f"{count} rows exported to\n{path}")


def selected_row(table):
    rows = table.selectionModel().selectedRows()
    return rows[0].row() if rows else None


def combo_value(combo):
    return combo.currentData()


def set_combo_value(combo, value):
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)


# ============================================================================
# LOGIN WINDOW
# ============================================================================
class LoginWindow(QWidget):
    """
    Login screen. Choose the role to open (Admin, Lecturer or Student), then type the username and password.
    - A Lecturer or Student account opens its own screens.
    - The Admin / team account (e.g. team.work) can open ANY role and choose which lecturer or student to view.
    """

    def __init__(self, service):
        super().__init__()
        self.service = service
        self.main_window = None
        self.setObjectName("login")
        self.setWindowTitle(f"{APP_TITLE} - Login")
        self.setMinimumWidth(580)

        title = QLabel("Digital Exam & Results\nManagement System")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("Limkokwing University of Creative Technology, Sierra Leone")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.role = QComboBox()
        self.role.addItems(ExamResultsService.ROLES)          # Admin, Lecturer, Student
        self.role.setAccessibleName("Log in as")
        self.role.currentIndexChanged.connect(self.role_changed)

        self.username = QLineEdit()
        self.username.setPlaceholderText("e.g. team.work")
        self.username.setAccessibleName("Username")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setAccessibleName("Password")
        self.show_password = QCheckBox("Show password")
        self.show_password.toggled.connect(lambda on: self.password.setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))

        self.person_label = QLabel("View as:")
        self.person = QComboBox()
        self.person.setAccessibleName("Which lecturer or student")

        form = QFormLayout()
        form.addRow("&Log in as:", self.role)
        form.addRow("&Username:", self.username)
        form.addRow("&Password:", self.password)
        form.addRow("", self.show_password)
        form.addRow(self.person_label, self.person)

        login_button = QPushButton("Log in")
        login_button.setDefault(True)
        login_button.clicked.connect(self.do_login)
        self.password.returnPressed.connect(self.do_login)
        self.username.returnPressed.connect(self.password.setFocus)

        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: #5c6b7a; font-size: 9pt;")

        box = QGroupBox("Sign in")
        box_layout = QVBoxLayout(box)
        box_layout.addLayout(form)
        box_layout.addWidget(login_button)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(box)
        layout.addWidget(self.hint)
        self.role_changed()

    def role_changed(self):
        role = self.role.currentText()
        needs_person = role in ("Lecturer", "Student")
        self.person_label.setVisible(needs_person)
        self.person.setVisible(needs_person)
        self.person.clear()
        if needs_person:
            self.person_label.setText(f"View as ({role.lower()}):")
            try:
                for p in self.service.people(role):
                    self.person.addItem(p["label"], p["id"])
            except Exception as error:
                show_error(self, error)
            self.hint.setText(f"Team / admin account (e.g. team.work): choose which {role.lower()} to view as. "
                              f"A {role.lower()}'s own account ignores this list and opens their own screens.")
        else:
            self.hint.setText("Admin: full control of students, lecturers, courses, enrolments, exams, "
                              "approving and publishing results. To switch role, click Log out and sign in again.")

    def reset(self):
        """Empty the form so the next person can log in with a different role or account."""
        self.username.clear()
        self.password.clear()
        self.show_password.setChecked(False)
        self.username.setFocus()

    def do_login(self):
        try:
            user = self.service.login_as(self.username.text(), self.password.text(),
                                         self.role.currentText(), combo_value(self.person))
        except Exception as error:
            show_error(self, error)
            return
        self.main_window = MainWindow(self.service, user, self)
        self.main_window.show()
        self.reset()
        self.hide()


# ============================================================================
# MAIN WINDOW: builds the tabs the logged-in user is allowed to see
# ============================================================================
class MainWindow(QMainWindow):
    def __init__(self, service, user, login_window):
        super().__init__()
        self.service = service
        self.user = user
        self.login_window = login_window
        self.setWindowTitle(f"{APP_TITLE} - {user}")
        self.resize(1250, 760)

        header = QLabel(f"Welcome, {service.display_name(user)}  -  role: {user.get_role()}")
        header.setObjectName("big")
        can, cannot = user.privileges()                     # each user class gives its own list
        viewed = f"  (opened by the {user.viewed_by} account)" if user.viewed_by else ""
        rights = QLabel(f"<b>You can:</b> {'; '.join(can)}.<br><b>You cannot:</b> {'; '.join(cannot)}.{viewed}")
        rights.setWordWrap(True)
        rights.setStyleSheet("background: #eef3f8; border: 1px solid #b8c2cc; border-radius: 5px; padding: 6px;")

        # Which class builds which tab
        tab_classes = {
            "Students": StudentTab, "Lecturers": LecturerTab, "Courses": CourseTab,
            "Enrolments": EnrolmentTab, "Exam Timetable": TimetableTab,
            "Approve & Publish": ApprovalTab, "Reports": ReportsTab, "Audit Log": AuditTab,
            "Mark Entry": MarkEntryTab, "My Results": StudentPortalTab,
            "My Courses": LecturerCoursesTab, "My Enrolments": StudentEnrolmentsTab,
        }
        self.tabs = QTabWidget()
        for name in user.allowed_tabs():                    # polymorphism: depends on the user's class
            self.tabs.addTab(tab_classes[name](service, user), name.replace("&", "&&"))
        self.tabs.currentChanged.connect(self.refresh_current)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(header)
        layout.addWidget(rights)
        layout.addWidget(self.tabs)
        self.setCentralWidget(central)

        logout = QAction("Log out / Switch user", self)
        logout.triggered.connect(self.logout)
        refresh = QAction("Refresh (F5)", self)
        refresh.setShortcut("F5")
        refresh.triggered.connect(self.refresh_current)
        toolbar = self.addToolBar("Main")
        toolbar.addAction(refresh)
        toolbar.addAction(logout)
        self.statusBar().showMessage(f"Connected to PostgreSQL  |  logged in as {user.username} ({user.get_role()})")
        self.refresh_current()

    def refresh_current(self, *_):
        widget = self.tabs.currentWidget()
        if widget is not None:
            try:
                widget.refresh()                             # every tab has its own refresh()
            except Exception as error:
                show_error(self, error)

    def logout(self):
        self.login_window.reset()           # clear the old username and password
        self.login_window.show()            # show the login window first ...
        self.login_window.raise_()
        self.login_window.activateWindow()
        self.close()                        # ... then close this window
        self.statusBar().clearMessage()


# ============================================================================
# BASE TAB (parent of all tabs)
# ============================================================================
class BaseTab(QWidget):
    def __init__(self, service, user):
        super().__init__()
        self.service = service
        self.user = user

    def refresh(self):
        """Overridden by each tab (polymorphism)."""
        raise NotImplementedError


# ============================================================================
# CRUD TAB: form + buttons + search + table.  Subclasses fill in the details.
# ============================================================================
class CrudTab(BaseTab):
    entity_name = "record"
    headers = ()

    def __init__(self, service, user):
        super().__init__(service, user)
        self.objects = []
        self.selected = None

        self.form = QFormLayout()
        self.build_form(self.form)

        add_button = QPushButton(f"Add {self.entity_name}")
        update_button = QPushButton("Update selected")
        delete_button = QPushButton("Delete selected")
        delete_button.setObjectName("danger")
        clear_button = QPushButton("Clear form")
        clear_button.setObjectName("secondary")
        add_button.clicked.connect(self.on_add)
        update_button.clicked.connect(self.on_update)
        delete_button.clicked.connect(self.on_delete)
        clear_button.clicked.connect(self.clear_form)

        buttons = QHBoxLayout()
        for b in (add_button, update_button, delete_button, clear_button):
            buttons.addWidget(b)

        form_box = QGroupBox(f"{self.entity_name.title()} details")
        form_layout = QVBoxLayout(form_box)
        form_layout.addLayout(self.form)
        form_layout.addLayout(buttons)
        form_layout.addStretch()

        self.search = QLineEdit()
        self.search.setPlaceholderText(f"Search {self.entity_name}s (type part of a name, number or code)")
        self.search.textChanged.connect(self.show_objects)
        export_button = QPushButton("Export CSV")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(lambda: export_table(self, self.table, f"{self.entity_name}s"))
        self.count_label = QLabel()

        top = QHBoxLayout()
        top.addWidget(self.search)
        top.addWidget(export_button)

        self.table = make_table()
        self.table.itemSelectionChanged.connect(self.on_select)

        list_box = QGroupBox(f"All {self.entity_name}s")
        list_layout = QVBoxLayout(list_box)
        list_layout.addLayout(top)
        list_layout.addWidget(self.table)
        list_layout.addWidget(self.count_label)

        layout = QHBoxLayout(self)
        layout.addWidget(form_box, 2)
        layout.addWidget(list_box, 5)

    # ---- methods every subclass must override ----
    def build_form(self, form): raise NotImplementedError
    def load_objects(self): raise NotImplementedError
    def manager(self): raise NotImplementedError
    def object_to_row(self, obj): raise NotImplementedError
    def object_to_form(self, obj): raise NotImplementedError
    def form_to_object(self): raise NotImplementedError
    def insert(self, obj): raise NotImplementedError
    def update(self, obj): raise NotImplementedError
    def delete(self, obj): raise NotImplementedError
    def describe(self, obj): return obj.display_info()

    # ---- shared behaviour ----
    def refresh(self):
        self.objects = self.load_objects()
        self.show_objects()

    def show_objects(self):
        self.shown = self.manager().search(self.search.text())    # uses the RecordManager dict
        fill_table(self.table, self.headers, [self.object_to_row(o) for o in self.shown])
        self.count_label.setText(f"{len(self.shown)} of {len(self.manager())} {self.entity_name}s shown")

    def on_select(self):
        row = selected_row(self.table)
        if row is None:
            return
        key = self.table.item(row, 0).text()
        obj = self.manager().get(key)
        if obj is not None:
            self.selected = obj
            self.object_to_form(obj)

    def on_add(self):
        try:
            obj = self.form_to_object()          # the class setters validate the data
            self.insert(obj)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        self.clear_form()
        show_info(self, f"Saved: {self.describe(obj)}")

    def on_update(self):
        if self.selected is None:
            show_error(self, ValueError(f"Click a {self.entity_name} in the table first."))
            return
        try:
            obj = self.form_to_object()
            self.copy_id(self.selected, obj)
            self.update(obj)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        show_info(self, f"Updated: {self.describe(obj)}")

    def on_delete(self):
        if self.selected is None:
            show_error(self, ValueError(f"Click a {self.entity_name} in the table first."))
            return
        if not confirm(self, f"Delete {self.describe(self.selected)}?\nThis cannot be undone."):
            return
        try:
            self.delete(self.selected)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        self.clear_form()

    def copy_id(self, old, new):
        new.id = old.id

    def clear_form(self):
        self.selected = None
        self.table.clearSelection()
        for i in range(self.form.rowCount()):
            item = self.form.itemAt(i, QFormLayout.ItemRole.FieldRole)
            widget = item.widget() if item else None
            if isinstance(widget, QLineEdit):
                widget.clear()
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(0)


# ---------------------------------------------------------------- Students
class StudentTab(CrudTab):
    entity_name = "student"
    headers = ("student_no", "full_name", "gender", "date_of_birth", "email", "phone",
               "programme", "year", "status")

    def build_form(self, form):
        self.student_no = QLineEdit()
        self.first_name = QLineEdit()
        self.middle_name = QLineEdit()
        self.middle_name.setPlaceholderText("optional")
        self.last_name = QLineEdit()
        self.gender = QComboBox()
        self.gender.addItem("Male", "M")
        self.gender.addItem("Female", "F")
        self.dob = QDateEdit()
        self.dob.setCalendarPopup(True)
        self.dob.setDisplayFormat("yyyy-MM-dd")
        self.dob.setMinimumDate(QDate(1900, 1, 1))
        self.dob.setSpecialValueText("Not given")      # the minimum date means "no date"
        self.dob.setDate(QDate(1900, 1, 1))
        self.email = QLineEdit()
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("+232 ...")
        self.programme = QComboBox()
        for p in self.service.programmes():
            self.programme.addItem(f"{p['programme_code']} - {p['programme_name']}", p["programme_id"])
        self.year = QSpinBox()
        self.year.setRange(2000, 2100)
        self.year.setValue(date.today().year)
        self.status = QComboBox()
        self.status.addItems(STUDENT_STATUSES)
        for label, widget in (("Student no:", self.student_no), ("First name:", self.first_name),
                              ("Middle name:", self.middle_name), ("Last name:", self.last_name),
                              ("Gender:", self.gender), ("Date of birth:", self.dob),
                              ("Email:", self.email), ("Phone:", self.phone),
                              ("Programme:", self.programme), ("Enrolment year:", self.year),
                              ("Status:", self.status)):
            widget.setAccessibleName(label.rstrip(":"))
            form.addRow(label, widget)

    def manager(self):
        return self.service.students

    def load_objects(self):
        return self.service.load_students()

    def object_to_row(self, s):
        return [s.student_no, s.full_name, s.gender, s.date_of_birth, s.email, s.phone,
                s.programme_code, s.enrolment_year, s.status]

    def object_to_form(self, s):
        self.student_no.setText(s.student_no)
        self.first_name.setText(s.first_name)
        self.middle_name.setText(s.middle_name or "")
        self.last_name.setText(s.last_name)
        set_combo_value(self.gender, s.gender)
        self.dob.setDate(QDate(s.date_of_birth) if s.date_of_birth else self.dob.minimumDate())
        self.email.setText(s.email)
        self.phone.setText(s.phone or "")
        set_combo_value(self.programme, s.programme_id)
        self.year.setValue(s.enrolment_year)
        self.status.setCurrentText(s.status)

    def form_to_object(self):
        dob = None if self.dob.date() == self.dob.minimumDate() else self.dob.date().toPyDate()
        return Student(self.student_no.text(), self.first_name.text(), self.last_name.text(),
                       combo_value(self.gender), self.email.text(), combo_value(self.programme),
                       self.year.value(), middle_name=self.middle_name.text(), date_of_birth=dob,
                       phone=self.phone.text(), status=self.status.currentText(),
                       programme_code=self.programme.currentText().split(" - ")[0])

    def insert(self, s):
        self.service.add_student(s)

    def update(self, s):
        self.service.update_student(s)

    def delete(self, s):
        self.service.delete_student(s.id)

    def clear_form(self):
        super().clear_form()                         # reuse the parent's version, then add more
        self.dob.setDate(self.dob.minimumDate())
        self.year.setValue(date.today().year)


# ---------------------------------------------------------------- Lecturers
class LecturerTab(CrudTab):
    entity_name = "lecturer"
    headers = ("staff_no", "title", "full_name", "email", "phone", "faculty")

    def build_form(self, form):
        self.staff_no = QLineEdit()
        self.staff_no.setPlaceholderText("e.g. LUCT-ST-021")
        self.title = QComboBox()
        self.title.addItem("(none)", None)
        for t in LECTURER_TITLES:
            self.title.addItem(t, t)
        self.first_name = QLineEdit()
        self.middle_name = QLineEdit()
        self.middle_name.setPlaceholderText("optional")
        self.last_name = QLineEdit()
        self.email = QLineEdit()
        self.phone = QLineEdit()
        self.faculty = QComboBox()
        for f in self.service.faculties():
            self.faculty.addItem(f["faculty_name"], f["faculty_id"])
        for label, widget in (("Staff no:", self.staff_no), ("Title:", self.title),
                              ("First name:", self.first_name), ("Middle name:", self.middle_name),
                              ("Last name:", self.last_name), ("Email:", self.email),
                              ("Phone:", self.phone), ("Faculty:", self.faculty)):
            widget.setAccessibleName(label.rstrip(":"))
            form.addRow(label, widget)

    def manager(self):
        return self.service.lecturers

    def load_objects(self):
        return self.service.load_lecturers()

    def object_to_row(self, l):
        return [l.staff_no, l.title, l.full_name, l.email, l.phone, l.faculty_name]

    def object_to_form(self, l):
        self.staff_no.setText(l.staff_no)
        set_combo_value(self.title, l.title)
        self.first_name.setText(l.first_name)
        self.middle_name.setText(l.middle_name or "")
        self.last_name.setText(l.last_name)
        self.email.setText(l.email)
        self.phone.setText(l.phone or "")
        set_combo_value(self.faculty, l.faculty_id)

    def form_to_object(self):
        return Lecturer(self.staff_no.text(), self.first_name.text(), self.last_name.text(),
                        self.email.text(), combo_value(self.faculty), title=combo_value(self.title),
                        middle_name=self.middle_name.text(), phone=self.phone.text(),
                        faculty_name=self.faculty.currentText())

    def insert(self, l):
        self.service.add_lecturer(l)

    def update(self, l):
        self.service.update_lecturer(l)

    def delete(self, l):
        self.service.delete_lecturer(l.id)


# ---------------------------------------------------------------- Courses
class CourseTab(CrudTab):
    entity_name = "course"
    headers = ("course_code", "course_title", "credit_hours", "semester_level", "programme")

    def build_form(self, form):
        self.code = QLineEdit()
        self.code.setPlaceholderText("e.g. PROG311")
        self.course_title = QLineEdit()
        self.credits = QSpinBox()
        self.credits.setRange(1, 6)
        self.credits.setValue(3)
        self.level = QSpinBox()
        self.level.setRange(1, 8)
        self.programme = QComboBox()
        for p in self.service.programmes():
            self.programme.addItem(f"{p['programme_code']} - {p['programme_name']}", p["programme_id"])
        for label, widget in (("Course code:", self.code), ("Course title:", self.course_title),
                              ("Credit hours:", self.credits), ("Semester level:", self.level),
                              ("Programme:", self.programme)):
            widget.setAccessibleName(label.rstrip(":"))
            form.addRow(label, widget)

    def manager(self):
        return self.service.courses

    def load_objects(self):
        return self.service.load_courses()

    def object_to_row(self, c):
        return [c.course_code, c.course_title, c.credit_hours, c.semester_level, c.programme_code]

    def object_to_form(self, c):
        self.code.setText(c.course_code)
        self.course_title.setText(c.course_title)
        self.credits.setValue(c.credit_hours)
        self.level.setValue(c.semester_level)
        set_combo_value(self.programme, c.programme_id)

    def form_to_object(self):
        return Course(self.code.text(), self.course_title.text(), self.credits.value(),
                      self.level.value(), combo_value(self.programme),
                      programme_code=self.programme.currentText().split(" - ")[0])

    def copy_id(self, old, new):
        new.course_id = old.course_id

    def insert(self, c):
        self.service.add_course(c)

    def update(self, c):
        self.service.update_course(c)

    def delete(self, c):
        self.service.delete_course(c.course_id)


# ============================================================================
# ENROLMENTS (Admin) - uses stored procedure sp_enrol_student
# ============================================================================
class EnrolmentTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.semester = QComboBox()
        self.offering = QComboBox()
        self.student = QComboBox()
        self.student.setEditable(True)                 # type to search
        self.semester.currentIndexChanged.connect(self.load_offerings)
        self.offering.currentIndexChanged.connect(self.load_enrolments)

        enrol_button = QPushButton("Enrol student")
        enrol_button.clicked.connect(self.on_enrol)
        remove_button = QPushButton("Remove selected enrolment")
        remove_button.setObjectName("danger")
        remove_button.clicked.connect(self.on_remove)

        form = QFormLayout()
        form.addRow("Semester:", self.semester)
        form.addRow("Course offering:", self.offering)
        form.addRow("Student:", self.student)
        box = QGroupBox("Enrol a student in a course")
        box_layout = QVBoxLayout(box)
        box_layout.addLayout(form)
        row = QHBoxLayout()
        row.addWidget(enrol_button)
        row.addWidget(remove_button)
        box_layout.addLayout(row)
        box_layout.addWidget(QLabel("Note: only Active students can be enrolled (database trigger)."))

        self.table = make_table()
        layout = QVBoxLayout(self)
        layout.addWidget(box)
        layout.addWidget(QLabel("Students enrolled in the selected course offering:"))
        layout.addWidget(self.table)

    def refresh(self):
        current = combo_value(self.semester)
        self.semester.blockSignals(True)
        self.semester.clear()
        for s in self.service.semesters():
            label = f"{s['academic_year']} {s['term']}" + ("  (current)" if s["is_current"] else "")
            self.semester.addItem(label, s["semester_id"])
            if current is None and s["is_current"]:
                current = s["semester_id"]           # open on the current semester
        self.semester.blockSignals(False)
        if current:
            set_combo_value(self.semester, current)
        self.student.clear()
        for s in self.service.load_students():
            if s.is_active():
                self.student.addItem(f"{s.student_no} - {s.full_name}", s.student_no)
        self.load_offerings()

    def load_offerings(self):
        self.offering.blockSignals(True)
        self.offering.clear()
        for o in self.service.offerings(semester_id=combo_value(self.semester)):
            self.offering.addItem(f"{o['course_code']} - {o['course_title']} ({o['lecturer']})",
                                  (o["offering_id"], o["course_code"]))
        self.offering.blockSignals(False)
        self.load_enrolments()

    def load_enrolments(self):
        data = combo_value(self.offering)
        rows = self.service.enrolments_for_offering(data[0]) if data else []
        fill_table_from_dicts(self.table, rows, ("enrolment_id", "student_no", "student_name"))

    def on_enrol(self):
        data = combo_value(self.offering)
        student_no = combo_value(self.student)
        if not data or not student_no:
            show_error(self, ValueError("Choose a course offering and a student."))
            return
        try:
            message = self.service.enrol(student_no, data[1], combo_value(self.semester))
        except Exception as error:
            show_error(self, error)
            return
        self.load_enrolments()
        show_info(self, message.replace("NOTICE:", "").strip())

    def on_remove(self):
        row = selected_row(self.table)
        if row is None:
            show_error(self, ValueError("Click an enrolment in the table first."))
            return
        enrolment_id = int(self.table.item(row, 0).text())
        student = self.table.item(row, 1).text()
        if not confirm(self, f"Remove {student} from this course? Their marks will also be removed."):
            return
        try:
            self.service.remove_enrolment(enrolment_id)
        except Exception as error:
            show_error(self, error)          # e.g. the trigger blocks removing a PUBLISHED result
            return
        self.load_enrolments()


# ============================================================================
# EXAM TIMETABLE (Admin can edit; Lecturers and Students only view their own)
# ============================================================================
class TimetableTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.editable = isinstance(user, Admin)
        self.rows = []
        self.table = make_table()
        export_button = QPushButton("Export CSV")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(lambda: export_table(self, self.table, "exam_timetable"))

        layout = QVBoxLayout(self)
        if self.editable:
            self.offering = QComboBox()
            self.exam_date = QDateEdit(QDate.currentDate())
            self.exam_date.setCalendarPopup(True)
            self.exam_date.setDisplayFormat("yyyy-MM-dd")
            self.start = QTimeEdit(QTime(9, 0))
            self.start.setDisplayFormat("HH:mm")
            self.duration = QSpinBox()
            self.duration.setRange(30, 240)
            self.duration.setSingleStep(30)
            self.duration.setValue(120)
            self.duration.setSuffix(" minutes")
            self.venue = QLineEdit()
            self.venue.setPlaceholderText("e.g. Main Hall")
            form = QFormLayout()
            form.addRow("Course offering:", self.offering)
            form.addRow("Exam date:", self.exam_date)
            form.addRow("Start time:", self.start)
            form.addRow("Duration:", self.duration)
            form.addRow("Venue:", self.venue)
            add_b, upd_b, del_b = QPushButton("Add exam"), QPushButton("Update selected"), QPushButton("Delete selected")
            del_b.setObjectName("danger")
            add_b.clicked.connect(self.on_add)
            upd_b.clicked.connect(self.on_update)
            del_b.clicked.connect(self.on_delete)
            buttons = QHBoxLayout()
            for b in (add_b, upd_b, del_b):
                buttons.addWidget(b)
            box = QGroupBox("Schedule an exam")
            box_layout = QVBoxLayout(box)
            box_layout.addLayout(form)
            box_layout.addLayout(buttons)
            layout.addWidget(box)
            self.table.itemSelectionChanged.connect(self.on_select)
        layout.addWidget(self.table)
        layout.addWidget(export_button)

    def refresh(self):
        if self.editable:
            self.offering.clear()
            for o in self.service.offerings():
                self.offering.addItem(f"{o['course_code']} - {o['academic_year']} {o['term']} ({o['lecturer']})",
                                      o["offering_id"])
        self.rows = self.service.timetable(self.user)
        headers = ["exam_id", "academic_year", "term", "course_code", "course_title", "lecturer",
                   "exam_date", "start_time", "end_time", "duration_mins", "venue", "candidates"]
        fill_table(self.table, headers, [[r[h] for h in headers] for r in self.rows])

    def selected_exam(self):
        row = selected_row(self.table)
        if row is None:
            return None
        exam_id = int(self.table.item(row, 0).text())
        return next(r for r in self.rows if r["exam_id"] == exam_id)

    def on_select(self):
        r = self.selected_exam()
        if r:
            set_combo_value(self.offering, r["offering_id"])
            self.exam_date.setDate(QDate(r["exam_date"]))
            self.start.setTime(QTime(r["start_time"].hour, r["start_time"].minute))
            self.duration.setValue(r["duration_mins"])
            self.venue.setText(r["venue"])

    def form_exam(self):
        return Exam(combo_value(self.offering), self.exam_date.date().toPyDate(),
                    self.start.time().toPyTime(), self.venue.text(), self.duration.value())

    def on_add(self):
        try:
            exam = self.form_exam()
            self.service.add_exam(exam)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        show_info(self, f"Exam scheduled: {exam}")

    def on_update(self):
        r = self.selected_exam()
        if not r:
            show_error(self, ValueError("Click an exam in the table first."))
            return
        try:
            exam = self.form_exam()
            self.service.update_exam(r["exam_id"], exam)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        show_info(self, f"Exam updated: {exam}")

    def on_delete(self):
        r = self.selected_exam()
        if not r or not confirm(self, f"Delete the {r['course_code']} exam on {r['exam_date']}?"):
            return
        try:
            self.service.delete_exam(r["exam_id"])
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()


# ============================================================================
# MARK ENTRY (Lecturer) - stored procedures sp_record_marks and sp_submit_results
# ============================================================================
class MarkEntryTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.rows = []
        self.offering = QComboBox()
        self.offering.currentIndexChanged.connect(self.load_sheet)
        self.table = make_table()
        self.table.itemSelectionChanged.connect(self.on_select)

        self.student_label = QLabel("Click a student in the table")
        self.coursework = QDoubleSpinBox()
        self.coursework.setRange(0, 40)
        self.coursework.setDecimals(1)
        self.coursework.setSuffix(" / 40")
        self.exam = QDoubleSpinBox()
        self.exam.setRange(0, 60)
        self.exam.setDecimals(1)
        self.exam.setSuffix(" / 60")
        self.no_exam = QCheckBox("Exam mark not entered yet")
        self.no_exam.toggled.connect(lambda on: self.exam.setEnabled(not on))
        self.preview = QLabel()
        self.preview.setObjectName("big")
        for w in (self.coursework, self.exam):
            w.valueChanged.connect(self.update_preview)
        self.no_exam.toggled.connect(self.update_preview)

        save_button = QPushButton("Save marks")
        save_button.clicked.connect(self.on_save)
        submit_button = QPushButton("Submit all complete results to the Exams Office")
        submit_button.clicked.connect(self.on_submit)

        form = QFormLayout()
        form.addRow("Student:", self.student_label)
        form.addRow("Coursework:", self.coursework)
        form.addRow("Exam:", self.exam)
        form.addRow("", self.no_exam)
        form.addRow("Total / grade:", self.preview)
        box = QGroupBox("Enter marks")
        box_layout = QVBoxLayout(box)
        box_layout.addLayout(form)
        box_layout.addWidget(save_button)
        box_layout.addWidget(submit_button)
        box_layout.addWidget(QLabel("Approved and Published results are locked by the database."))
        box_layout.addStretch()

        right = QVBoxLayout()
        top = QHBoxLayout()
        top.addWidget(QLabel("My course:"))
        top.addWidget(self.offering, 1)
        right.addLayout(top)
        right.addWidget(self.table)

        layout = QHBoxLayout(self)
        layout.addWidget(box, 2)
        layout.addLayout(right, 5)
        self.update_preview()

    def refresh(self):
        current = combo_value(self.offering)
        self.offering.blockSignals(True)
        self.offering.clear()
        for o in self.service.offerings(lecturer_id=self.user.lecturer_id):
            flag = "  (current)" if o["is_current"] else ""
            self.offering.addItem(f"{o['course_code']} - {o['course_title']} - {o['academic_year']} {o['term']}{flag}",
                                  o["offering_id"])
        self.offering.blockSignals(False)
        if current:
            set_combo_value(self.offering, current)
        self.load_sheet()

    def load_sheet(self):
        offering_id = combo_value(self.offering)
        self.rows = self.service.mark_sheet(offering_id) if offering_id else []
        fill_table_from_dicts(self.table, self.rows, ("enrolment_id", "student_no", "student_name"))
        self.selected = None
        self.student_label.setText("Click a student in the table")

    def on_select(self):
        row = selected_row(self.table)
        if row is None:
            return
        enrolment_id = int(self.table.item(row, 0).text())
        self.selected = next(r for r in self.rows if r["enrolment_id"] == enrolment_id)
        r = self.selected
        self.student_label.setText(f"{r['student_no']} - {r['student_name']} ({r['status']})")
        self.coursework.setValue(float(r["coursework_mark"] or 0))
        self.no_exam.setChecked(r["exam_mark"] is None)
        self.exam.setValue(float(r["exam_mark"] or 0))

    def current_result(self):
        """Builds a Result object; its setters check the marks are in range."""
        exam = None if self.no_exam.isChecked() else self.exam.value()
        enrolment_id = self.selected["enrolment_id"] if getattr(self, "selected", None) else 0
        return Result(enrolment_id, self.coursework.value(), exam)

    def update_preview(self, *_):
        result = self.current_result()
        if result.total is None:
            self.preview.setText("Incomplete")
        else:
            self.preview.setText(f"{result.total:.1f}  ->  {result.grade} "
                                 f"({GradeCalculator.remark_for(result.total)})")

    def on_save(self):
        if not getattr(self, "selected", None):
            show_error(self, ValueError("Click a student in the table first."))
            return
        try:
            result = self.current_result()
            self.service.record_marks(result)
        except Exception as error:
            show_error(self, error)
            return
        self.load_sheet()
        show_info(self, f"Marks saved. {result}")

    def on_submit(self):
        offering_id = combo_value(self.offering)
        if not offering_id or not confirm(self, "Submit all complete results for this course?\n"
                                                "After approval you can no longer change the marks."):
            return
        try:
            message = self.service.submit_results(offering_id)
        except Exception as error:
            show_error(self, error)
            return
        self.load_sheet()
        show_info(self, message.replace("NOTICE:", "").strip())


# ============================================================================
# APPROVE & PUBLISH (Admin) - stored procedures sp_approve_results / sp_publish_results
# ============================================================================
class ApprovalTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.summary = make_table()
        self.summary.itemSelectionChanged.connect(self.load_details)
        self.details = make_table()
        approve_button = QPushButton("Approve submitted results")
        approve_button.clicked.connect(self.on_approve)
        publish_button = QPushButton("Publish approved results to students")
        publish_button.clicked.connect(self.on_publish)
        buttons = QHBoxLayout()
        buttons.addWidget(approve_button)
        buttons.addWidget(publish_button)
        buttons.addStretch()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Workflow: Draft -> Submitted (lecturer) -> Approved -> Published (Exams Office). "
                                "Click a course offering:"))
        layout.addWidget(self.summary, 3)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Results of the selected course offering:"))
        layout.addWidget(self.details, 4)

    def refresh(self):
        fill_table_from_dicts(self.summary, self.service.offering_status_summary())
        self.details.clear()
        self.details.setRowCount(0)

    def selected_offering(self):
        row = selected_row(self.summary)
        return int(self.summary.item(row, 0).text()) if row is not None else None

    def load_details(self):
        offering_id = self.selected_offering()
        if offering_id:
            fill_table_from_dicts(self.details, self.service.result_details(offering_id),
                                  ("student_no", "student_name", "status"))

    def run(self, action):
        offering_id = self.selected_offering()
        if not offering_id:
            show_error(self, ValueError("Click a course offering first."))
            return
        try:
            message = action(offering_id)
        except Exception as error:
            show_error(self, error)
            return
        self.refresh()
        show_info(self, message.replace("NOTICE:", "").strip())

    def on_approve(self):
        if confirm(self, "Approve all submitted results for this course?"):
            self.run(lambda oid: self.service.approve(oid, self.user.user_id))

    def on_publish(self):
        if confirm(self, "Publish all approved results? Students will see them and they become locked."):
            self.run(self.service.publish)


# ============================================================================
# REPORTS (Admin) - views and aggregate queries
# ============================================================================
class ReportsTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.choice = QComboBox()
        self.choice.addItems(ExamResultsService.REPORTS)
        self.choice.currentIndexChanged.connect(self.refresh)
        self.table = make_table()
        export_button = QPushButton("Export CSV")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(lambda: export_table(self, self.table,
                                                           self.choice.currentText().replace(" ", "_").lower()))
        top = QHBoxLayout()
        top.addWidget(QLabel("Report:"))
        top.addWidget(self.choice, 1)
        top.addWidget(export_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.table)

    def refresh(self, *_):
        fill_table_from_dicts(self.table, self.service.report(self.choice.currentText()))


# ============================================================================
# AUDIT LOG (Admin) - filled automatically by the trg_audit_results trigger
# ============================================================================
class AuditTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.table = make_table()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Every change to a result is recorded automatically by a database trigger "
                                "(newest first):"))
        layout.addWidget(self.table)

    def refresh(self):
        fill_table_from_dicts(self.table, self.service.audit_log(),
                              ("log_id", "action", "record_id", "changed_at"))


# ============================================================================
# STUDENT PORTAL - only PUBLISHED results (view vw_published_transcript)
# ============================================================================
class StudentPortalTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.gpa_label = QLabel()
        self.gpa_label.setObjectName("big")
        self.table = make_table()
        export_button = QPushButton("Download my transcript (CSV)")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(lambda: export_table(self, self.table, "my_transcript"))
        layout = QVBoxLayout(self)
        layout.addWidget(self.gpa_label)
        layout.addWidget(QLabel("Your published results (results still being marked or approved are not shown):"))
        layout.addWidget(self.table)
        layout.addWidget(export_button)

    def refresh(self):
        rows = self.service.transcript(self.user.student_id)
        if not rows:   # no published results yet: do not show GPA 0.00 / Probation
            self.gpa_label.setText("No published results yet - your GPA will appear once results are published")
        else:
            cgpa, classification = self.service.gpa(self.user.student_id)
            self.gpa_label.setText(f"Cumulative GPA: {cgpa:.2f}   |   Classification: {classification}")
        fill_table_from_dicts(self.table, rows,
                              ("academic_year", "term", "course_code", "course_title", "credit_hours",
                               "total_mark", "grade", "grade_point", "outcome"))


# ============================================================================
# LECTURER - MY COURSES (summary of every course the lecturer teaches)
# ============================================================================
class LecturerCoursesTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.summary = QLabel()
        self.summary.setObjectName("big")
        self.table = make_table()
        export_button = QPushButton("Export CSV")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(lambda: export_table(self, self.table, "my_courses"))
        layout = QVBoxLayout(self)
        layout.addWidget(self.summary)
        layout.addWidget(QLabel("Your course offerings, how many students each has, and where their results are "
                                "in the workflow (Draft -> Submitted -> Approved -> Published). "
                                "Use the Mark Entry tab to enter marks."))
        layout.addWidget(self.table)
        layout.addWidget(export_button)

    def refresh(self):
        rows = self.service.lecturer_courses(self.user.lecturer_id)
        total = sum(r["students"] for r in rows)
        self.summary.setText(f"You teach {len(rows)} course offering(s) with {total} student enrolment(s)")
        fill_table_from_dicts(self.table, rows, ("course_code", "course_title", "semester"))


# ============================================================================
# STUDENT - MY ENROLMENTS (profile + every course the student is taking)
# ============================================================================
class StudentEnrolmentsTab(BaseTab):
    def __init__(self, service, user):
        super().__init__(service, user)
        self.profile = QLabel()
        self.profile.setWordWrap(True)
        self.profile.setStyleSheet("background: white; border: 1px solid #b8c2cc; border-radius: 5px; padding: 8px;")
        self.table = make_table()
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>My profile</b>"))
        layout.addWidget(self.profile)
        layout.addWidget(QLabel("<b>My courses</b> - grades appear only after results are published"))
        layout.addWidget(self.table)

    def refresh(self):
        p = self.service.student_profile(self.user.student_id)
        self.profile.setText(
            f"<b>{p['full_name']}</b> ({p['student_no']})  |  {p['programme_name']}, {p['faculty_name']}<br>"
            f"Email: {p['email']}  |  Phone: {p['phone'] or '-'}  |  Enrolled: {p['enrolment_year']}  |  "
            f"Status: {p['status']}")
        fill_table_from_dicts(self.table, self.service.student_enrolments(self.user.student_id),
                              ("course_code", "course_title", "result_status"))


# ============================================================================
# START
# ============================================================================
def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setStyleSheet(STYLE)
    try:
        service = ExamResultsService()
        service.db.connect()
    except Exception as error:
        QMessageBox.critical(None, "Cannot connect to the database",
                             f"{error}\n\nCheck that PostgreSQL is running and that db_config.ini "
                             "has the correct password.")
        sys.exit(1)
    login = LoginWindow(service)
    login.show()
    code = app.exec()
    service.db.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
