-- =====================================================================
--  Digital Exam & Results Management System
--  File 03: SQL queries (Task 3 - SQL Development)
--  Run after 01_schema.sql and 02_seed.sql.
--  Tip for the presentation: highlight ONE query in pgAdmin and press F5
--  to run only that query.
-- =====================================================================


-- =====================================================================
-- PART A - CRUD OPERATIONS (Create, Read, Update, Delete)
-- =====================================================================

-- A1. CREATE: register a new student
INSERT INTO students (student_no, first_name, last_name, gender, date_of_birth,
                      email, phone, programme_id, enrolment_year)
VALUES ('BIT26001', 'Kadiatu', 'Fornah', 'F', '2006-04-12',
        'kadiatu.fornah@students.luct-demo.sl', '+232 76 551203', 1, 2026)
RETURNING student_id, student_no, first_name, last_name;

-- A2. READ: list all students (newest first)
SELECT student_id, student_no, first_name, last_name, gender, email, status
FROM   students
ORDER  BY student_id DESC;

-- A3. READ: find one student by student number
SELECT * FROM students WHERE student_no = 'BIT26001';

-- A4. UPDATE: change the new student's phone number
UPDATE students
SET    phone = '+232 77 908112'
WHERE  student_no = 'BIT26001'
RETURNING student_no, phone;

-- A5. DELETE: remove the new student
DELETE FROM students
WHERE  student_no = 'BIT26001'
RETURNING student_no, first_name, last_name;

-- A6. CREATE: add a new course
INSERT INTO courses (course_code, course_title, credit_hours, semester_level, programme_id)
VALUES ('PROG311', 'Object-Oriented Programming 2', 4, 4, 1)
RETURNING *;

-- A7. UPDATE: change its credit hours
UPDATE courses SET credit_hours = 3 WHERE course_code = 'PROG311' RETURNING *;

-- A8. DELETE: remove it
DELETE FROM courses WHERE course_code = 'PROG311' RETURNING course_code;

-- A9. UPDATE: a lecturer enters the exam mark for a Draft result
UPDATE results
SET    exam_mark = 41.5, updated_at = CURRENT_TIMESTAMP
WHERE  result_id = (SELECT MIN(result_id) FROM results WHERE status = 'Draft')
RETURNING result_id, coursework_mark, exam_mark, status;


-- =====================================================================
-- PART B - SEARCHING, FILTERING AND SORTING
-- =====================================================================

-- B1. Search students by part of their name (case-insensitive)
SELECT student_no, first_name, last_name
FROM   students
WHERE  first_name ILIKE '%mar%' OR last_name ILIKE '%mar%';

-- B2. Female students on the BIT programme
SELECT s.student_no, s.first_name, s.last_name
FROM   students s
JOIN   programmes p ON p.programme_id = s.programme_id
WHERE  s.gender = 'F' AND p.programme_code = 'BIT'
ORDER  BY s.last_name;

-- B3. Courses worth 4 credit hours, sorted by code
SELECT course_code, course_title, credit_hours
FROM   courses
WHERE  credit_hours = 4
ORDER  BY course_code;

-- B4. Students who are not Active
SELECT student_no, first_name, last_name, status
FROM   students
WHERE  status <> 'Active';


-- =====================================================================
-- PART C - JOINS (combining tables)
-- =====================================================================

-- C1. Students with their programme and faculty (3-table INNER JOIN)
SELECT s.student_no,
       concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS student_name,
       p.programme_name,
       f.faculty_name
FROM   students   s
JOIN   programmes p ON p.programme_id = s.programme_id
JOIN   faculties  f ON f.faculty_id   = p.faculty_id
ORDER  BY p.programme_code, s.student_no;

-- C2. Who teaches what this semester (4-table JOIN)
SELECT c.course_code, c.course_title,
       l.title || ' ' || l.first_name || ' ' || l.last_name AS lecturer,
       sm.academic_year, sm.term
FROM   course_offerings co
JOIN   courses   c  ON c.course_id    = co.course_id
JOIN   lecturers l  ON l.lecturer_id  = co.lecturer_id
JOIN   semesters sm ON sm.semester_id = co.semester_id
WHERE  sm.is_current = TRUE
ORDER  BY c.course_code;

-- C3. Exam timetable for the current semester
SELECT e.exam_date, e.start_time, e.duration_mins, e.venue,
       c.course_code, c.course_title
FROM   exams e
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses   c  ON c.course_id    = co.course_id
JOIN   semesters sm ON sm.semester_id = co.semester_id
WHERE  sm.is_current = TRUE
ORDER  BY e.exam_date, e.start_time;

-- C4. Result sheet for one course: total and grade (JOIN with grade_scale)
SELECT s.student_no,
       s.first_name || ' ' || s.last_name           AS student_name,
       r.coursework_mark, r.exam_mark,
       (r.coursework_mark + r.exam_mark)             AS total,
       g.letter AS grade, g.remark, r.status
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
LEFT JOIN grade_scale g    ON (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
WHERE  c.course_code = 'PROG111'
ORDER  BY total DESC;

-- C5. LEFT JOIN: every enrolment this semester, even if no result yet
--     (shows Database Systems students still waiting for marks)
SELECT c.course_code, s.student_no, COALESCE(r.status, 'No result yet') AS result_status
FROM   enrolments e
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
JOIN   semesters sm        ON sm.semester_id = co.semester_id
LEFT JOIN results r        ON r.enrolment_id = e.enrolment_id
WHERE  sm.is_current = TRUE AND c.course_code = 'DCOMP114';

-- C6. Lecturers and the number of courses they teach (LEFT JOIN keeps lecturers with none)
SELECT l.staff_no, l.first_name || ' ' || l.last_name AS lecturer,
       COUNT(co.offering_id) AS courses_taught
FROM   lecturers l
LEFT JOIN course_offerings co ON co.lecturer_id = l.lecturer_id
GROUP  BY l.lecturer_id
ORDER  BY courses_taught DESC, lecturer;


-- =====================================================================
-- PART D - AGGREGATES AND GROUP BY (statistics)
-- =====================================================================

-- D1. Number of students per programme
SELECT p.programme_code, p.programme_name, COUNT(s.student_id) AS total_students
FROM   programmes p
LEFT JOIN students s ON s.programme_id = p.programme_id
GROUP  BY p.programme_id
ORDER  BY total_students DESC;

-- D2. Average, highest and lowest total mark per course (published results)
SELECT c.course_code, c.course_title,
       COUNT(*)                                        AS students,
       ROUND(AVG(r.coursework_mark + r.exam_mark), 2)  AS average_mark,
       MAX(r.coursework_mark + r.exam_mark)            AS highest,
       MIN(r.coursework_mark + r.exam_mark)            AS lowest
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
WHERE  r.status = 'Published'
GROUP  BY c.course_code, c.course_title
ORDER  BY average_mark DESC;

-- D3. Pass rate per course (pass = total of 40 or more)
SELECT c.course_code,
       COUNT(*) AS students,
       SUM(CASE WHEN r.coursework_mark + r.exam_mark >= 40 THEN 1 ELSE 0 END) AS passed,
       SUM(CASE WHEN r.coursework_mark + r.exam_mark <  40 THEN 1 ELSE 0 END) AS failed,
       ROUND(100.0 * SUM(CASE WHEN r.coursework_mark + r.exam_mark >= 40 THEN 1 ELSE 0 END)
             / COUNT(*), 1) AS pass_rate_percent
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
WHERE  r.status = 'Published'
GROUP  BY c.course_code
ORDER  BY pass_rate_percent;

-- D4. Grade distribution (how many A, B, C, D, F)
SELECT g.letter, g.remark, COUNT(r.result_id) AS number_of_results
FROM   grade_scale g
LEFT JOIN results r
       ON r.status = 'Published'
      AND (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
GROUP  BY g.letter, g.remark, g.grade_point
ORDER  BY g.grade_point DESC;

-- D5. HAVING: courses where the average is below 55
SELECT c.course_code, ROUND(AVG(r.coursework_mark + r.exam_mark), 2) AS average_mark
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
WHERE  r.status = 'Published'
GROUP  BY c.course_code
HAVING AVG(r.coursework_mark + r.exam_mark) < 55;

-- D6. Results waiting at each stage of the workflow
SELECT status, COUNT(*) AS total FROM results GROUP BY status ORDER BY total DESC;


-- =====================================================================
-- PART E - SUBQUERIES
-- =====================================================================

-- E1. Courses that have never been offered in any semester
SELECT course_code, course_title
FROM   courses
WHERE  course_id NOT IN (SELECT course_id FROM course_offerings);

-- E2. Students who scored above the average total in PROG111
SELECT s.student_no, s.first_name, s.last_name,
       r.coursework_mark + r.exam_mark AS total
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
WHERE  c.course_code = 'PROG111'
  AND  r.coursework_mark + r.exam_mark > (
         SELECT AVG(r2.coursework_mark + r2.exam_mark)
         FROM   results r2
         JOIN   enrolments e2        ON e2.enrolment_id = r2.enrolment_id
         JOIN   course_offerings co2 ON co2.offering_id = e2.offering_id
         JOIN   courses c2           ON c2.course_id    = co2.course_id
         WHERE  c2.course_code = 'PROG111')
ORDER  BY total DESC;

-- E3. Students who have failed at least one course (EXISTS)
SELECT s.student_no, s.first_name, s.last_name
FROM   students s
WHERE  EXISTS (
         SELECT 1
         FROM   enrolments e
         JOIN   results r ON r.enrolment_id = e.enrolment_id
         WHERE  e.student_id = s.student_id
           AND  r.status = 'Published'
           AND  r.coursework_mark + r.exam_mark < 40)
ORDER  BY s.student_no;

-- E4. Lecturers who are not teaching anything this semester
SELECT staff_no, first_name, last_name
FROM   lecturers
WHERE  lecturer_id NOT IN (
         SELECT co.lecturer_id
         FROM   course_offerings co
         JOIN   semesters sm ON sm.semester_id = co.semester_id
         WHERE  sm.is_current = TRUE);


-- =====================================================================
-- PART F - TRANSCRIPT, GPA AND RANKING
-- =====================================================================

-- F1. Transcript for one student (published results only)
SELECT sm.academic_year, sm.term, c.course_code, c.course_title, c.credit_hours,
       r.coursework_mark + r.exam_mark AS total, g.letter AS grade, g.grade_point
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
JOIN   semesters sm        ON sm.semester_id = co.semester_id
JOIN   grade_scale g       ON (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
WHERE  s.student_no = 'BIT25001' AND r.status = 'Published'
ORDER  BY sm.start_date, c.course_code;

-- F2. Cumulative GPA of every student (weighted by credit hours)
--     GPA = SUM(grade_point x credit_hours) / SUM(credit_hours)
SELECT s.student_no,
       s.first_name || ' ' || s.last_name AS student_name,
       p.programme_code,
       SUM(c.credit_hours)                                      AS credits,
       ROUND(SUM(g.grade_point * c.credit_hours) / SUM(c.credit_hours), 2) AS cgpa
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   programmes p        ON p.programme_id = s.programme_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
JOIN   grade_scale g       ON (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
WHERE  r.status = 'Published'
GROUP  BY s.student_id, p.programme_code
ORDER  BY cgpa DESC;

-- F3. Rank students within each course (window function RANK)
SELECT c.course_code, s.student_no,
       r.coursework_mark + r.exam_mark AS total,
       RANK() OVER (PARTITION BY c.course_code
                    ORDER BY r.coursework_mark + r.exam_mark DESC) AS position
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
WHERE  r.status = 'Published'
ORDER  BY c.course_code, position;

-- F4. Best student in each programme (CTE + window function)
WITH gpa AS (
    SELECT s.student_id, s.student_no, s.first_name || ' ' || s.last_name AS student_name,
           p.programme_code,
           ROUND(SUM(g.grade_point * c.credit_hours) / SUM(c.credit_hours), 2) AS cgpa
    FROM   results r
    JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
    JOIN   students s          ON s.student_id   = e.student_id
    JOIN   programmes p        ON p.programme_id = s.programme_id
    JOIN   course_offerings co ON co.offering_id = e.offering_id
    JOIN   courses c           ON c.course_id    = co.course_id
    JOIN   grade_scale g       ON (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
    WHERE  r.status = 'Published'
    GROUP  BY s.student_id, p.programme_code
)
SELECT programme_code, student_no, student_name, cgpa
FROM  (SELECT *, RANK() OVER (PARTITION BY programme_code ORDER BY cgpa DESC) AS rnk FROM gpa) t
WHERE  rnk = 1;

-- F5. Students on academic probation (CGPA below 2.00)
SELECT * FROM (
    SELECT s.student_no, s.first_name || ' ' || s.last_name AS student_name,
           ROUND(SUM(g.grade_point * c.credit_hours) / SUM(c.credit_hours), 2) AS cgpa
    FROM   results r
    JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
    JOIN   students s          ON s.student_id   = e.student_id
    JOIN   course_offerings co ON co.offering_id = e.offering_id
    JOIN   courses c           ON c.course_id    = co.course_id
    JOIN   grade_scale g       ON (r.coursework_mark + r.exam_mark) BETWEEN g.min_mark AND g.max_mark
    WHERE  r.status = 'Published'
    GROUP  BY s.student_id
) t
WHERE cgpa < 2.00
ORDER BY cgpa;
