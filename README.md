# Digital Exam & Results Management System

Courses: PROG211 Object-Oriented Programming 1 (Group Project) and DCOMP114 Database Systems (Final Project)
University: Limkokwing University of Creative Technology, Sierra Leone
Group members: _Andrew John Dyfan (905005589)_, _Mohamed Benjamin Bangura (905005880)_, _Sarah Finda Squire (905005550)_, _Edward Bangura (905005249)_, _Mariam Dolly Mans Khanu (905006011)
Technology: Python 3, PyQt6 (GUI), PostgreSQL 14+ (database), psycopg2 (connection)
Licence: MIT (open source, see `LICENSE`)

# 1. The problem we solve

Many universities in Sierra Leone still record exam marks on paper and in spreadsheets. Scripts get lost,
totals are added up wrongly, results are released late, and marks can be changed without anyone knowing.

This system gives the university **one secure place** to manage students, lecturers, courses, enrolments,
the exam timetable and results. Grades and GPA are **calculated automatically**, results follow an
approval workflow (**Draft → Submitted → Approved → Published**), and **every change is recorded** in an audit log.
It supports **SDG 4 (Quality Education)** and **SDG 16 (Strong, accountable institutions)**.

## 2. Who uses it

| Role | Login example | What they can do |
|---|---|---|
| Admin (Exams Officer) | `exams.officer` / `Exams2026` | Manage students, lecturers, courses, enrolments and the exam timetable; approve and publish results; reports; audit log |
| Lecturer | `yeabu.koroma` / `Yeabu1010` | Enter coursework (/40) and exam (/60) marks for their courses and submit them |
| Student | `andrew.dyfan` / `Andrew1001` | See their own **published** results, CGPA, classification and exam timetable; download their transcript |

All 30 demo accounts are in `database/02_seed.sql`. All people in the sample data are fictional
(apart from the group members' names) and the email domain `luct-demo.sl` is not real.

## 3. How to run it (VS Code)

1. Install **PostgreSQL** with **pgAdmin 4**, **Python 3** and **VS Code** (with the Python extension).
2. In pgAdmin create a database called `exam_results_db`. Open the Query Tool and run, in this order:
   `database/01_schema.sql`, `database/02_seed.sql`, `database/04_advanced.sql`.
3. In VS Code: **File → Open Folder** and choose this project folder.
4. Open `install_packages.py` and press **Run** (▶). It installs PyQt6 and psycopg2.
5. Open `db_config.ini`, type your PostgreSQL password after `password =` and save.
6. Open `main.py` and press **Run** (▶). The login window opens.

Optional checks: run `test_db_integration.py` (expected `RESULT: 14 passed, 0 failed`) and
`demo_oop.py` (prints every OOP concept). Run `database/05_tests.sql` in pgAdmin for the 38 database tests.

## 4. Example usage (sample input / output)

**Login** – input `exams.officer` / `Exams2026` → the Admin window opens with 8 tabs.
Wrong password → message *"Wrong username or password."*

**Add a student** (Students tab) – input: `BIT26050`, `Fatu`, `Kamara`, Female, `fatu.k@students.luct-demo.sl`, BIT, 2026 → Add student
Output: *"Saved: [Student] BIT26050 - Fatu Kamara (BIT, Active)"* and the student appears in the table.
Bad email `bad-email` → *"'bad-email' is not a valid email address."* (refused by the `Student` class setter)

**Enter marks** (Lecturer, Mark Entry tab) – coursework `30`, exam `45` → Save marks
Output: *"Marks saved. [Result] enrolment 131: 30.0 + 45.0 = 75.0 -> A (Pass, Draft)"*

**Approve and publish** (Admin) – Approve → *"1 result(s) approved for offering 13"*; Publish → *"1 result(s) published for offering 13"*

**Change a published mark** → *"Result 119 is published and cannot be changed"* (blocked by a database trigger)

**Student portal** – `andrew.dyfan` sees *"Cumulative GPA: 3.89 | Classification: First Class"* and the transcript.

Output of `demo_oop.py` (part):
```
[Student] BIT25001 - Andrew John Dyfan (BIT, Active)
Setting coursework to 55 was refused: Coursework mark must be between 0 and 40.
Multiple:     Student inherits from ['Person', 'ExportableMixin']
Creating a Person directly is refused (abstract class): Can't instantiate abstract class Person ...
CGPA: 2.8 -> Second Class Lower
```

## 5. OOP concepts (PROG211)

| Requirement | Where in the code |
|---|---|
| At least 4 classes, objects | `models.py`: `Person`, `Student`, `Lecturer`, `Course`, `Exam`, `Result`, `User`, `Admin`, `LecturerUser`, `StudentUser`, `RecordManager`, `GradeCalculator` |
| Instance / class / static methods | `Student.is_active()`; `Student.from_db_row()`, `Person.total_created()` (`@classmethod`); `Person.is_valid_email()`, `Result.is_valid_mark()`, `GradeCalculator.*` (`@staticmethod`) |
| Data structures | `RecordManager` stores objects in a **dictionary** and returns **lists** (add, update, delete, search, display); fixed values are **tuples** (`GRADE_SCALE`, `GENDERS`, `RESULT_WORKFLOW`) |
| Encapsulation | Private attributes (`self.__coursework_mark`, `self.__email` …) with `@property` getters and validating setters |
| Inheritance | Single: `Admin(User)`. Hierarchical: `Student(Person)` and `Lecturer(Person)`. Multiple: `Student(Person, ExportableMixin)`. `super().__init__()` in every subclass. GUI: `StudentTab`, `LecturerTab`, `CourseTab` inherit from `CrudTab` |
| Polymorphism | `display_info()` and `get_role()` overridden in `Student`/`Lecturer`; `allowed_tabs()` gives each user type different screens; every tab overrides `refresh()` |
| Abstract base classes | `Person(ABC)` and `User(ABC)` with `@abstractmethod` |
| GUI (PyQt6) | `main.py`: forms for adding/updating, tables for displaying, buttons for CRUD, search, CSV export |
| Database integration | `database.py` (psycopg2, parameterised queries, transactions) and `services.py` |

## 6. Database (DCOMP114)

| Item | File |
|---|---|
| Physical model (ERD) | `database/erd.png` (source `database/erd.dot`) |
| Create tables (13 tables, 3NF, PK/FK/UNIQUE/CHECK/NOT NULL/DEFAULT) | `database/01_schema.sql` |
| Sample data (30 students, 20 lecturers, 24 courses, 226 enrolments, 214 results, 30 users) | `database/02_seed.sql` |
| SQL queries (CRUD, search, JOINs, GROUP BY/HAVING, subqueries, CTEs, window functions, GPA) | `database/03_queries.sql` |
| 5 functions, 6 views, 5 stored procedures, 5 triggers, 9 indexes, 4 transaction demos | `database/04_advanced.sql` |
| 38 automated database tests | `database/05_tests.sql` → results in `docs/database_test_results.txt` |
| Python ↔ PostgreSQL test (14 tests) | `test_db_integration.py` → results in `docs/python_integration_test_results.txt` |
| Requirements, business rules, normalisation (UNF → 3NF) | `docs/01_requirements_and_database_design.md` |

### How the database supports the application

| Screen | Database objects used |
|---|---|
| Login | `users` table (password checked with `hmac.compare_digest`) |
| Students / Lecturers / Courses (Add, Update, Delete, Search) | `students`, `lecturers`, `courses`, `programmes`, `faculties` |
| Enrolments | `sp_enrol_student`, trigger `trg_check_active_student` |
| Exam Timetable | `exams`, `vw_exam_timetable` |
| Mark Entry (Lecturer) | `sp_record_marks`, `sp_submit_results`, `fn_get_grade`, triggers `trg_protect_results`, `trg_audit_results` |
| Approve & Publish (Admin) | `sp_approve_results`, `sp_publish_results`, `vw_result_details` |
| My Results (Student) | `vw_published_transcript`, `fn_student_gpa`, `fn_classification` |
| Reports | `vw_course_performance`, `vw_student_gpa`, grade distribution query |
| Audit Log | `audit_log` (filled by trigger) |

All SQL from Python uses `%s` placeholders (no SQL injection). Changes are committed only when they succeed;
otherwise they are rolled back.

## 7. Digital Public Goods (DPG) alignment

| DPG standard | How this project meets it |
|---|---|
| 1. Relevance to the SDGs | SDG 4 (fair, timely, accurate results) and SDG 16 (transparent, accountable records with an audit trail) |
| 2. Open licence | MIT licence (`LICENSE`) |
| 3. Clear ownership | Group members and university named in this README |
| 4. Platform independence | Open-source tools only: Python, PyQt6, PostgreSQL, psycopg2. Runs on Windows, macOS and Linux |
| 5. Documentation | This README, code comments, design document, test results |
| 6. Data extraction | Every table can be exported to CSV ("Export CSV" buttons); students can download their transcript |
| 7. Privacy and applicable laws | Sample data is fictional; students see only their own published results; the database password is kept in `db_config.ini`, which is never uploaded (`.gitignore`); every result change is audited. In a live system passwords would be stored as hashes |
| 8. Standards and best practices | Normalised (3NF) relational design, parameterised SQL, role-based access, automated tests |
| 9. Do no harm | Results are locked after publishing and cannot be secretly changed; role-based screens stop students and lecturers seeing what they should not; clear error messages; accessible design (11 pt text, high-contrast colours, keyboard navigation, labelled fields) |

## 8. Project files

```
├── main.py                  START HERE: the PyQt6 application
├── models.py                OOP classes
├── services.py              connects the screens and classes to the database
├── database.py              PostgreSQL connection class (psycopg2)
├── demo_oop.py              prints every OOP concept (sample output)
├── test_db_integration.py   proves Python is connected to PostgreSQL (14 tests)
├── install_packages.py      installs PyQt6 and psycopg2
├── db_config.ini            your database password (NOT uploaded to GitHub)
├── requirements.txt
├── LICENSE
├── README.md
├── database/                01_schema.sql ... 05_tests.sql, erd.png, erd.dot
└── docs/                    design document, test results, screenshots/
```
