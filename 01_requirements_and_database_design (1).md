# Digital Exam & Results Management System
## Step 1 – Requirements Analysis and Database Design

### 1. Problem statement
Many universities in Sierra Leone still record exam marks on paper and in scattered Excel sheets.
This causes lost scripts, calculation errors, late result release and results that are easy to alter
without trace. Our system gives one secure, central place to manage students, courses, exam
timetables and results, calculate grades automatically, and keep an audit trail of every change.
(SDG 4 – Quality Education; SDG 16 – Strong, accountable institutions.)

### 2. User roles
| Role | What they can do |
|---|---|
| Admin (Exams Officer) | Manage faculties, programmes, courses, semesters, students, lecturers, exam timetable; approve and publish results |
| Lecturer | View the courses they teach, enter/update coursework and exam marks for enrolled students, submit results |
| Student | View their exam timetable and their **published** results / GPA |

### 3. Functional requirements (what the app must do)
1. Add, update, delete, search and list **students**, **lecturers**, **courses**.
2. Assign a lecturer to teach a course in a semester (**course offering**).
3. Enrol students in course offerings.
4. Schedule an **exam** (date, time, venue, duration) for each offering.
5. Enter **coursework (/40)** and **exam (/60)** marks; total and grade calculated automatically.
6. Result workflow: **Draft → Submitted → Approved → Published**.
7. Reports: result sheet per course, student transcript & GPA, pass/fail statistics.
8. Every change to results is recorded in an **audit log**.
9. Export data to CSV (DPG – data portability).

### 4. Business rules
- BR1: A faculty has many programmes; a programme belongs to exactly one faculty.
- BR2: A student is registered on exactly one programme; a programme has many students.
- BR3: A course belongs to one programme; a programme offers many courses.
- BR4: A lecturer belongs to one faculty.
- BR5: A course can be offered once per semester, taught by exactly one lecturer.
- BR6: A student can enrol in a course offering only once.
- BR7: Each course offering has at most one final exam.
- BR8: Each enrolment has at most one result. Coursework is 0–40, exam is 0–60, total 0–100.
- BR9: Grades come from the grade scale (e.g. 70–100 = A). Grades are **calculated, never typed in**.
- BR10: Only **Published** results are visible to students. Published results cannot be edited.
- BR11: Student number, staff number, emails, course codes and usernames must be unique.
- BR12: Every password must be at least 6 characters long. (The sample accounts use demo passwords; a live system would store only password hashes.)
- BR13: Every insert/update/delete on results is written to the audit log.

### 5. Entities and attributes
| Entity | Key attributes |
|---|---|
| faculties | **faculty_id**, faculty_name |
| programmes | **programme_id**, programme_code, programme_name, duration_years, *faculty_id* |
| students | **student_id**, student_no, first_name, middle_name, last_name, gender, date_of_birth, email, phone, *programme_id*, enrolment_year, status, created_at |
| lecturers | **lecturer_id**, staff_no, title, first_name, middle_name, last_name, email, phone, *faculty_id* |
| courses | **course_id**, course_code, course_title, credit_hours, semester_level, *programme_id* |
| semesters | **semester_id**, academic_year, term, start_date, end_date, is_current |
| course_offerings | **offering_id**, *course_id*, *semester_id*, *lecturer_id* |
| enrolments | **enrolment_id**, *student_id*, *offering_id*, enrolled_on |
| exams | **exam_id**, *offering_id*, exam_date, start_time, duration_mins, venue |
| results | **result_id**, *enrolment_id*, coursework_mark, exam_mark, status, *approved_by*, updated_at |
| grade_scale | **grade_id**, letter, min_mark, max_mark, grade_point, remark |
| users | **user_id**, username, password, role, *lecturer_id*, *student_id*, is_active, created_at |
| audit_log | **log_id**, table_name, action, record_id, old_data, new_data, changed_by, changed_at |

**Bold** = primary key, *italic* = foreign key.

### 6. Relationships
| Relationship | Type |
|---|---|
| faculties → programmes | 1 : M |
| faculties → lecturers | 1 : M |
| programmes → students | 1 : M |
| programmes → courses | 1 : M |
| courses / semesters / lecturers → course_offerings | 1 : M each |
| students ↔ course_offerings (resolved by **enrolments**) | M : N |
| course_offerings → exams | 1 : 0..1 |
| enrolments → results | 1 : 0..1 |
| users → results (approved_by) | 1 : M |
| students / lecturers → users | 1 : 0..1 |

### 7. Normalization (UNF → 3NF)

**UNF – a paper result sheet:**
`StudentNo, StudentName, Programme, Faculty, {CourseCode, CourseTitle, Credits, LecturerName,
LecturerEmail, Semester, Coursework, Exam, Total, Grade, GradePoint}`
Problem: the course details repeat for every student (a repeating group).

**1NF – remove repeating groups (one row per student per course):**
`(StudentNo, CourseCode, Semester, StudentName, Programme, Faculty, CourseTitle, Credits,
LecturerName, LecturerEmail, Coursework, Exam, Total, Grade, GradePoint)`
Composite key = StudentNo + CourseCode + Semester. All values are now atomic.

**2NF – remove partial dependencies (attributes that depend on only part of the key):**
- StudentName, Programme, Faculty depend only on StudentNo → **STUDENT**
- CourseTitle, Credits depend only on CourseCode → **COURSE**
- LecturerName, LecturerEmail depend on CourseCode + Semester → **COURSE_OFFERING**
- Coursework, Exam depend on the full key → **ENROLMENT / RESULT**

**3NF – remove transitive dependencies (non-key → non-key):**
- StudentNo → Programme → Faculty → separate **PROGRAMME** and **FACULTY** tables
- Offering → Lecturer → LecturerEmail → separate **LECTURER** table
- Total → Grade → GradePoint → separate **GRADE_SCALE** lookup table. Total and grade are not stored; they are calculated in a view or function, so they can never be inconsistent.
- Semester details (dates, academic year) → separate **SEMESTER** table

Result: 13 tables, all in 3NF (see `database/erd.png`).

### 8. How this maps to the OOP side (preview of Step 3)
| Table | Python class |
|---|---|
| — | `Person` (abstract base class) |
| students | `Student(Person)` |
| lecturers | `Lecturer(Person)` (hierarchical inheritance with Student) |
| courses | `Course` |
| exams | `Exam` |
| results | `Result` (uses `GradeCalculator` static methods) |
| users | `User` with `Admin`/`LecturerUser`/`StudentUser` subclasses + mixins (multiple inheritance) |
