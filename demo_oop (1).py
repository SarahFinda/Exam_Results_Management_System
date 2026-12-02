"""
demo_oop.py
Shows every OOP concept used in the project WITHOUT the GUI or the database.
Run it in VS Code and copy the output into your report ("example usage: sample input/output").
"""

from datetime import date, time

from models import (
    GRADE_SCALE, Admin, Course, Exam, GradeCalculator, Lecturer, LecturerUser, Person,
    RecordManager, Result, Student, StudentUser,
)


def heading(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


heading("1. CLASSES AND OBJECTS (creating objects)")
s1 = Student("BIT25001", "Andrew", "Dyfan", "M", "andrew.dyfan1@students.luct-demo.sl", 1, 2025,
             middle_name="John", date_of_birth=date(2005, 12, 6), programme_code="BIT")
s2 = Student("BIT25002", "Sarah", "Squire", "F", "sarah.squire2@students.luct-demo.sl", 1, 2025,
             middle_name="Finda", programme_code="BIT")
lec = Lecturer("LUCT-ST-009", "Fatmata", "Sankoh", "fatmata.sankoh@staff.luct-demo.sl", 1,
               title="Ms", faculty_name="Faculty of ICT")
course = Course("PROG211", "Object-Oriented Programming 1", 4, 3, 1)
exam = Exam(12, date(2027, 1, 18), time(13, 0), "Main Hall", 180)
print(s1)
print(s2)
print(lec)
print(course)
print(exam)
print("Exam time slot (a tuple):", exam.time_slot)

heading("2. INSTANCE, CLASS AND STATIC METHODS")
print("Instance method  s1.is_active()               ->", s1.is_active())
print("Class method     Person.total_created()       ->", Person.total_created(), "people created")
print("Static method    Person.is_valid_email('abc') ->", Person.is_valid_email("abc"))
print("Static method    GradeCalculator.grade_for(65) ->", GradeCalculator.grade_for(65))
row = {"student_no": "BSE25001", "first_name": "Samuel", "last_name": "Mattia", "gender": "M",
       "email": "samuel.mattia1@students.luct-demo.sl", "programme_id": 2, "enrolment_year": 2025,
       "programme_code": "BSE"}
print("Class method     Student.from_db_row(row)     ->", Student.from_db_row(row))

heading("3. ENCAPSULATION (private attributes + @property)")
r = Result(enrolment_id=1, coursework_mark=35, exam_mark=48)
print(r)
print("Total (read-only property):", r.total, "| grade:", r.grade, "| grade point:", r.grade_point)
for bad in (55, -3):
    try:
        r.coursework_mark = bad                # goes through the setter
    except ValueError as error:
        print(f"Setting coursework to {bad} was refused: {error}")
try:
    s1.email = "not-an-email"
except ValueError as error:
    print("Setting a bad email was refused:", error)
print("Trying to read the private attribute directly: hasattr(r, '__coursework_mark') ->",
      hasattr(r, "__coursework_mark"))

heading("4. DATA STRUCTURES (dictionary + list + tuple)")
students = RecordManager(lambda s: s.student_no)       # dictionary inside
students.add(s1)
students.add(s2)
print("Number of students:", len(students))
print("Find by key 'BIT25002':", students.get("BIT25002"))
print("Search 'andrew':", [s.student_no for s in students.search("andrew")])
s2.phone = "+232 76 111222"
students.update("BIT25002", s2)
print("All records (list):")
for line in students.display():
    print("   ", line)
students.delete("BIT25002")
print("After delete:", len(students), "student(s)")
print("Grade scale is a TUPLE (cannot be changed):", GRADE_SCALE[0])
try:
    GRADE_SCALE[0] = ("A+", 90, 100, 4.0, "Excellent")
except TypeError as error:
    print("Changing the tuple was refused:", error)

heading("5. INHERITANCE")
print("Single:       Admin is a subclass of User ->", Admin.__mro__[1].__name__)
print("Hierarchical: Student and Lecturer both inherit from Person ->",
      issubclass(Student, Person), issubclass(Lecturer, Person))
print("Multiple:     Student inherits from", [c.__name__ for c in Student.__bases__])
print("super():      Student.__init__ calls super().__init__(), so s1.full_name =", s1.full_name)
print("Mixin method from ExportableMixin -> s1.to_csv_row():", s1.to_csv_row()[:4], "...")

heading("6. POLYMORPHISM AND ABSTRACT CLASSES")
people = [s1, lec]
for person in people:                 # same method name, different behaviour
    print(f"{person.get_role():<9} ->", person.display_info())
users = [Admin(6, "exams.officer"), LecturerUser(16, "fatmata.sankoh", 1009),
         StudentUser(1, "andrew.dyfan", 905001001)]
for user in users:
    print(f"{str(user):<28} sees tabs: {', '.join(user.allowed_tabs())}")
try:
    Person("A", "B", "a@b.com")
except TypeError as error:
    print("Creating a Person directly is refused (abstract class):", error)

heading("7. GPA CALCULATION")
marks = [(Result(1, 35, 48), 4), (Result(2, 28, 35), 3), (Result(3, 20, 25), 3)]
for result, credits in marks:
    print(f"   {result.total:>5} -> {result.grade} ({result.grade_point}) x {credits} credits")
cgpa = GradeCalculator.gpa([(res.grade_point, credits) for res, credits in marks])
print("CGPA:", cgpa, "->", GradeCalculator.classification(cgpa))
