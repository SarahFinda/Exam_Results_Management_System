"""
test_db_integration.py
Proves that Python is connected to the PostgreSQL database (Task 5 - Frontend/Backend Integration).

Run it from the "app" folder:
    python test_db_integration.py

It tests: connection, reading tables and views, CRUD, a function, a stored procedure,
a trigger, a transaction with ROLLBACK, and a login password check.
It cleans up after itself, so your data stays the same.
"""

import hmac

from database import Database

# The admin login this test checks. Change these two lines if your admin username/password is different.
ADMIN_USERNAME = "team.work"
ADMIN_PASSWORD = "team 2026"

passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}  {detail}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def verify_password(typed_password, saved_password):
    """Check the password typed at login against the one saved in the users table."""
    return hmac.compare_digest(typed_password, saved_password)


db = Database()

print("\n1. CONNECTION")
db.connect()
version = db.fetch_one("SELECT version() AS v")["v"]
check("Connected to PostgreSQL", db.is_connected, version.split(",")[0])

print("\n2. READ (SELECT from tables and views)")
students = db.fetch_all("SELECT * FROM vw_student_details ORDER BY student_no")
check("Read students from view vw_student_details", len(students) > 0, f"{len(students)} students")
timetable = db.fetch_all("SELECT * FROM vw_exam_timetable WHERE is_current ORDER BY exam_date")
check("Read current exam timetable", len(timetable) > 0, f"{len(timetable)} exams")
for row in timetable[:3]:
    print(f"        {row['exam_date']}  {row['course_code']:<9} {row['venue']}")

print("\n3. CREATE / UPDATE / DELETE (parameterised queries)")
new = db.execute(
    """INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
       VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING student_id, student_no""",
    ("TEST0001", "Python", "Tester", "F", "python.tester@students.luct-demo.sl", 1, 2026),
)
check("INSERT a student", new is not None, f"new student_id = {new['student_id']}")

count = db.execute("UPDATE students SET phone = %s WHERE student_no = %s", ("+232 76 000111", "TEST0001"))
check("UPDATE the student", count == 1, "1 row updated")

count = db.execute("DELETE FROM students WHERE student_no = %s", ("TEST0001",))
check("DELETE the student", count == 1, "1 row deleted")

print("\n4. CONSTRAINT protection (bad data is refused)")
try:
    db.execute("UPDATE results SET coursework_mark = %s WHERE result_id = "
               "(SELECT MIN(result_id) FROM results WHERE status = 'Draft')", (55,))
    check("Coursework above 40 refused", False)
except Exception as error:
    check("Coursework above 40 refused", True, Database.error_message(error)[:70])

print("\n5. FUNCTION")
gpa = db.fetch_one("SELECT fn_student_gpa(%s) AS gpa, fn_classification(fn_student_gpa(%s)) AS cls", (905001001, 905001001))
check("fn_student_gpa / fn_classification", gpa["gpa"] is not None, f"student 905001001 CGPA = {gpa['gpa']} ({gpa['cls']})")

print("\n6. STORED PROCEDURE + TRIGGER")
draft = db.fetch_one(
    """SELECT r.result_id, r.enrolment_id, r.coursework_mark FROM results r
       WHERE r.status = 'Draft' ORDER BY r.result_id LIMIT 1""")
if draft:
    before = db.fetch_one("SELECT COUNT(*) AS n FROM audit_log WHERE record_id = %s", (draft["result_id"],))["n"]
    msg = db.call_procedure("sp_record_marks", (draft["enrolment_id"], draft["coursework_mark"], 44))
    after = db.fetch_one("SELECT COUNT(*) AS n FROM audit_log WHERE record_id = %s", (draft["result_id"],))["n"]
    check("CALL sp_record_marks", True, msg)
    check("Audit trigger logged the change", after == before + 1, f"audit rows {before} -> {after}")
    # put the result back the way it was
    db.call_procedure("sp_record_marks", (draft["enrolment_id"], draft["coursework_mark"], None))

try:
    db.execute("UPDATE results SET exam_mark = 60 WHERE status = 'Published' AND result_id = "
               "(SELECT MIN(result_id) FROM results WHERE status = 'Published')")
    check("Published result is protected by trigger", False)
except Exception as error:
    check("Published result is protected by trigger", True, Database.error_message(error))

print("\n7. TRANSACTION (all-or-nothing)")
try:
    with db.transaction() as cur:
        cur.execute("""INSERT INTO lecturers (staff_no, first_name, last_name, email, faculty_id)
                       VALUES (%s, %s, %s, %s, %s)""",
                    ("LUCT-ST-990", "Atomic", "One", "atomic.one@staff.luct-demo.sl", 1))
        cur.execute("""INSERT INTO lecturers (staff_no, first_name, last_name, email, faculty_id)
                       VALUES (%s, %s, %s, %s, %s)""",
                    ("LUCT-ST-991", "Bad", "Faculty", "bad.faculty@staff.luct-demo.sl", 999))
except Exception:
    pass
saved = db.fetch_one("SELECT COUNT(*) AS n FROM lecturers WHERE staff_no = %s", ("LUCT-ST-990",))["n"]
check("Second insert failed, so the first was rolled back", saved == 0, "LUCT-ST-990 not saved")

print("\n8. LOGIN (password check)")
user = db.fetch_one("SELECT username, password, role FROM users WHERE username = %s", (ADMIN_USERNAME,))
if user is None:
    check("Correct password accepted", False, f"no user called '{ADMIN_USERNAME}' - change ADMIN_USERNAME at the top")
    check("Wrong password rejected", False, "skipped")
else:
    check("Correct password accepted", verify_password(ADMIN_PASSWORD, user["password"]),
          f"{user['username']} ({user['role']})")
    check("Wrong password rejected", not verify_password("wrong-password", user["password"]))

db.close()
print(f"\nRESULT: {passed} passed, {failed} failed\n")
