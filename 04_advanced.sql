-- =====================================================================
--  Digital Exam & Results Management System
--  File 04: Advanced PostgreSQL features (Task 4)
--    PART 1  Functions            PART 4  Triggers
--    PART 2  Views                PART 5  Indexes
--    PART 3  Stored procedures    PART 6  Transactions (BEGIN/COMMIT/ROLLBACK)
--  Run after 01_schema.sql and 02_seed.sql.
--  To run it again later, run 02_seed.sql first (the last demo publishes
--  results, and published results are locked by a trigger).
-- =====================================================================


-- =====================================================================
-- PART 1 - FUNCTIONS (return a value; used inside queries and views)
-- =====================================================================

-- F1. Convert a total mark into a grade letter using the grade_scale table
CREATE OR REPLACE FUNCTION fn_get_grade(p_total NUMERIC)
RETURNS VARCHAR AS $$
    SELECT letter
    FROM   grade_scale
    WHERE  p_total BETWEEN min_mark AND max_mark
    LIMIT  1;
$$ LANGUAGE sql STABLE;

-- F2. Convert a total mark into a grade point (4.00 scale)
CREATE OR REPLACE FUNCTION fn_get_grade_point(p_total NUMERIC)
RETURNS NUMERIC AS $$
    SELECT grade_point
    FROM   grade_scale
    WHERE  p_total BETWEEN min_mark AND max_mark
    LIMIT  1;
$$ LANGUAGE sql STABLE;

-- F3. A student's GPA. Pass a semester_id for semester GPA,
--     or leave it NULL for cumulative GPA (CGPA). Published results only.
CREATE OR REPLACE FUNCTION fn_student_gpa(p_student_id INT, p_semester_id INT DEFAULT NULL)
RETURNS NUMERIC AS $$
DECLARE
    v_gpa NUMERIC;
BEGIN
    SELECT ROUND(SUM(fn_get_grade_point(r.coursework_mark + r.exam_mark) * c.credit_hours)
                 / NULLIF(SUM(c.credit_hours), 0), 2)
    INTO   v_gpa
    FROM   results r
    JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
    JOIN   course_offerings co ON co.offering_id = e.offering_id
    JOIN   courses c           ON c.course_id    = co.course_id
    WHERE  e.student_id = p_student_id
      AND  r.status = 'Published'
      AND  (p_semester_id IS NULL OR co.semester_id = p_semester_id);

    RETURN COALESCE(v_gpa, 0.00);
END;
$$ LANGUAGE plpgsql STABLE;

-- F4. Pass rate (%) of one course offering
CREATE OR REPLACE FUNCTION fn_course_pass_rate(p_offering_id INT)
RETURNS NUMERIC AS $$
    SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE r.coursework_mark + r.exam_mark >= 40)
                 / NULLIF(COUNT(*), 0), 1)
    FROM   results r
    JOIN   enrolments e ON e.enrolment_id = r.enrolment_id
    WHERE  e.offering_id = p_offering_id
      AND  r.exam_mark IS NOT NULL;
$$ LANGUAGE sql STABLE;

-- F5. Degree classification from a CGPA
CREATE OR REPLACE FUNCTION fn_classification(p_cgpa NUMERIC)
RETURNS VARCHAR AS $$
BEGIN
    RETURN CASE
        WHEN p_cgpa >= 3.60 THEN 'First Class'
        WHEN p_cgpa >= 3.00 THEN 'Second Class Upper'
        WHEN p_cgpa >= 2.50 THEN 'Second Class Lower'
        WHEN p_cgpa >= 2.00 THEN 'Pass'
        ELSE 'Probation'
    END;
END;
$$ LANGUAGE plpgsql IMMUTABLE;


-- =====================================================================
-- PART 2 - VIEWS (saved queries the Python app reads like tables)
-- =====================================================================

-- V1. Students with programme and faculty names
CREATE OR REPLACE VIEW vw_student_details AS
SELECT s.student_id, s.student_no,
       s.first_name, s.middle_name, s.last_name,
       concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS full_name,
       s.gender, s.date_of_birth, s.email, s.phone, s.enrolment_year, s.status,
       p.programme_code, p.programme_name, f.faculty_name
FROM   students   s
JOIN   programmes p ON p.programme_id = s.programme_id
JOIN   faculties  f ON f.faculty_id   = p.faculty_id;

-- V2. Every result with total, grade and grade point worked out
CREATE OR REPLACE VIEW vw_result_details AS
SELECT r.result_id, r.enrolment_id,
       s.student_id, s.student_no,
       concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS student_name,
       co.offering_id, c.course_code, c.course_title, c.credit_hours,
       sm.semester_id, sm.academic_year, sm.term,
       l.first_name || ' ' || l.last_name AS lecturer,
       r.coursework_mark, r.exam_mark,
       (r.coursework_mark + r.exam_mark)                      AS total_mark,
       fn_get_grade(r.coursework_mark + r.exam_mark)          AS grade,
       fn_get_grade_point(r.coursework_mark + r.exam_mark)    AS grade_point,
       CASE WHEN r.exam_mark IS NULL                       THEN 'Incomplete'
            WHEN r.coursework_mark + r.exam_mark >= 40     THEN 'Pass'
            ELSE 'Fail' END                                   AS outcome,
       r.status, r.updated_at
FROM   results r
JOIN   enrolments e        ON e.enrolment_id = r.enrolment_id
JOIN   students s          ON s.student_id   = e.student_id
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
JOIN   semesters sm        ON sm.semester_id = co.semester_id
JOIN   lecturers l         ON l.lecturer_id  = co.lecturer_id;

-- V3. What a student is allowed to see: published results only (BR10)
CREATE OR REPLACE VIEW vw_published_transcript AS
SELECT student_id, student_no, student_name, academic_year, term,
       course_code, course_title, credit_hours, total_mark, grade, grade_point, outcome
FROM   vw_result_details
WHERE  status = 'Published';

-- V4. Performance summary per course offering
CREATE OR REPLACE VIEW vw_course_performance AS
SELECT offering_id, course_code, course_title, academic_year, term, lecturer,
       COUNT(*)                                      AS students_with_marks,
       ROUND(AVG(total_mark), 2)                     AS average_mark,
       MAX(total_mark)                               AS highest_mark,
       MIN(total_mark)                               AS lowest_mark,
       COUNT(*) FILTER (WHERE outcome = 'Pass')      AS passed,
       COUNT(*) FILTER (WHERE outcome = 'Fail')      AS failed,
       fn_course_pass_rate(offering_id)              AS pass_rate_percent
FROM   vw_result_details
WHERE  exam_mark IS NOT NULL
GROUP  BY offering_id, course_code, course_title, academic_year, term, lecturer;

-- V5. Exam timetable
CREATE OR REPLACE VIEW vw_exam_timetable AS
SELECT e.exam_id, sm.academic_year, sm.term, sm.is_current,
       c.course_code, c.course_title,
       l.title || ' ' || l.first_name || ' ' || l.last_name AS lecturer,
       e.exam_date, e.start_time,
       (e.start_time + make_interval(mins => e.duration_mins))::TIME AS end_time,
       e.duration_mins, e.venue,
       (SELECT COUNT(*) FROM enrolments en WHERE en.offering_id = co.offering_id) AS candidates
FROM   exams e
JOIN   course_offerings co ON co.offering_id = e.offering_id
JOIN   courses c           ON c.course_id    = co.course_id
JOIN   lecturers l         ON l.lecturer_id  = co.lecturer_id
JOIN   semesters sm        ON sm.semester_id = co.semester_id;

-- V6. GPA and classification for every student
CREATE OR REPLACE VIEW vw_student_gpa AS
SELECT s.student_id, s.student_no,
       concat_ws(' ', s.first_name, s.middle_name, s.last_name) AS student_name,
       p.programme_code,
       fn_student_gpa(s.student_id)                      AS cgpa,
       fn_classification(fn_student_gpa(s.student_id))   AS classification
FROM   students s
JOIN   programmes p ON p.programme_id = s.programme_id;


-- =====================================================================
-- PART 3 - STORED PROCEDURES (perform actions; run with CALL)
-- =====================================================================

-- P1. Enrol a student in a course for a semester, with validation
CREATE OR REPLACE PROCEDURE sp_enrol_student(p_student_no VARCHAR,
                                             p_course_code VARCHAR,
                                             p_semester_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_student_id  INT;
    v_status      VARCHAR;
    v_offering_id INT;
BEGIN
    SELECT student_id, status INTO v_student_id, v_status
    FROM   students WHERE student_no = p_student_no;
    IF v_student_id IS NULL THEN
        RAISE EXCEPTION 'Student % does not exist', p_student_no;
    END IF;

    SELECT co.offering_id INTO v_offering_id
    FROM   course_offerings co
    JOIN   courses c ON c.course_id = co.course_id
    WHERE  c.course_code = p_course_code AND co.semester_id = p_semester_id;
    IF v_offering_id IS NULL THEN
        RAISE EXCEPTION 'Course % is not offered in semester %', p_course_code, p_semester_id;
    END IF;

    IF EXISTS (SELECT 1 FROM enrolments
               WHERE student_id = v_student_id AND offering_id = v_offering_id) THEN
        RAISE EXCEPTION 'Student % is already enrolled in %', p_student_no, p_course_code;
    END IF;

    INSERT INTO enrolments (student_id, offering_id) VALUES (v_student_id, v_offering_id);
    RAISE NOTICE 'Student % enrolled in %', p_student_no, p_course_code;
END;
$$;

-- P2. Record (insert or update) a student's marks
CREATE OR REPLACE PROCEDURE sp_record_marks(p_enrolment_id INT,
                                            p_coursework NUMERIC,
                                            p_exam NUMERIC DEFAULT NULL)
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM enrolments WHERE enrolment_id = p_enrolment_id) THEN
        RAISE EXCEPTION 'Enrolment % does not exist', p_enrolment_id;
    END IF;

    INSERT INTO results (enrolment_id, coursework_mark, exam_mark)
    VALUES (p_enrolment_id, p_coursework, p_exam)
    ON CONFLICT (enrolment_id)
    DO UPDATE SET coursework_mark = EXCLUDED.coursework_mark,
                  exam_mark       = EXCLUDED.exam_mark;
    RAISE NOTICE 'Marks saved for enrolment %', p_enrolment_id;
END;
$$;

-- P3. Lecturer submits all complete results of a course offering
CREATE OR REPLACE PROCEDURE sp_submit_results(p_offering_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_count INT;
BEGIN
    UPDATE results r SET status = 'Submitted'
    FROM   enrolments e
    WHERE  e.enrolment_id = r.enrolment_id
      AND  e.offering_id  = p_offering_id
      AND  r.status = 'Draft'
      AND  r.coursework_mark IS NOT NULL AND r.exam_mark IS NOT NULL;
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RAISE NOTICE '% result(s) submitted for offering %', v_count, p_offering_id;
END;
$$;

-- P4. Exams Officer approves submitted results (must be an active Admin)
CREATE OR REPLACE PROCEDURE sp_approve_results(p_offering_id INT, p_admin_user_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_count INT;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM users
                   WHERE user_id = p_admin_user_id AND role = 'Admin' AND is_active) THEN
        RAISE EXCEPTION 'User % is not an active Admin and cannot approve results', p_admin_user_id;
    END IF;

    UPDATE results r SET status = 'Approved', approved_by = p_admin_user_id
    FROM   enrolments e
    WHERE  e.enrolment_id = r.enrolment_id
      AND  e.offering_id  = p_offering_id
      AND  r.status = 'Submitted';
    GET DIAGNOSTICS v_count = ROW_COUNT;
    RAISE NOTICE '% result(s) approved for offering %', v_count, p_offering_id;
END;
$$;

-- P5. Publish approved results so students can see them
CREATE OR REPLACE PROCEDURE sp_publish_results(p_offering_id INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_count INT;
BEGIN
    UPDATE results r SET status = 'Published'
    FROM   enrolments e
    WHERE  e.enrolment_id = r.enrolment_id
      AND  e.offering_id  = p_offering_id
      AND  r.status = 'Approved';
    GET DIAGNOSTICS v_count = ROW_COUNT;
    IF v_count = 0 THEN
        RAISE EXCEPTION 'No approved results to publish for offering %', p_offering_id;
    END IF;
    RAISE NOTICE '% result(s) published for offering %', v_count, p_offering_id;
END;
$$;


-- =====================================================================
-- PART 4 - TRIGGERS (run automatically when data changes)
-- =====================================================================

-- T1. AUDIT TRAIL: record every insert/update/delete on results (BR13)
CREATE OR REPLACE FUNCTION trg_fn_audit_results()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_log (table_name, action, record_id, new_data)
        VALUES ('results', 'INSERT', NEW.result_id, to_jsonb(NEW));
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO audit_log (table_name, action, record_id, old_data, new_data)
        VALUES ('results', 'UPDATE', NEW.result_id, to_jsonb(OLD), to_jsonb(NEW));
        RETURN NEW;
    ELSE
        INSERT INTO audit_log (table_name, action, record_id, old_data)
        VALUES ('results', 'DELETE', OLD.result_id, to_jsonb(OLD));
        RETURN OLD;
    END IF;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_results ON results;
CREATE TRIGGER trg_audit_results
AFTER INSERT OR UPDATE OR DELETE ON results
FOR EACH ROW EXECUTE FUNCTION trg_fn_audit_results();

-- T2. Keep updated_at correct automatically
CREATE OR REPLACE FUNCTION trg_fn_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_results_updated_at ON results;
CREATE TRIGGER trg_results_updated_at
BEFORE UPDATE ON results
FOR EACH ROW EXECUTE FUNCTION trg_fn_set_updated_at();

-- T3. Protect results: published results cannot be changed or deleted (BR10),
--     and the workflow can only move forward one step at a time
CREATE OR REPLACE FUNCTION trg_fn_protect_results()
RETURNS TRIGGER AS $$
DECLARE
    v_order CONSTANT TEXT[] := ARRAY['Draft', 'Submitted', 'Approved', 'Published'];
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status = 'Published' THEN
            RAISE EXCEPTION 'Result % is published and cannot be deleted', OLD.result_id;
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.status = 'Published' THEN
        RAISE EXCEPTION 'Result % is published and cannot be changed', OLD.result_id;
    END IF;

    IF OLD.status IN ('Approved') AND
       (NEW.coursework_mark IS DISTINCT FROM OLD.coursework_mark OR
        NEW.exam_mark       IS DISTINCT FROM OLD.exam_mark) THEN
        RAISE EXCEPTION 'Result % is approved; marks can no longer be edited', OLD.result_id;
    END IF;

    IF array_position(v_order, NEW.status) > array_position(v_order, OLD.status) + 1 THEN
        RAISE EXCEPTION 'Result % cannot jump from % to %', OLD.result_id, OLD.status, NEW.status;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_protect_results ON results;
CREATE TRIGGER trg_protect_results
BEFORE UPDATE OR DELETE ON results
FOR EACH ROW EXECUTE FUNCTION trg_fn_protect_results();

-- T4. Only Active students can be enrolled
CREATE OR REPLACE FUNCTION trg_fn_check_active_student()
RETURNS TRIGGER AS $$
DECLARE
    v_status VARCHAR;
BEGIN
    SELECT status INTO v_status FROM students WHERE student_id = NEW.student_id;
    IF v_status <> 'Active' THEN
        RAISE EXCEPTION 'Student % is % and cannot be enrolled', NEW.student_id, v_status;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_active_student ON enrolments;
CREATE TRIGGER trg_check_active_student
BEFORE INSERT ON enrolments
FOR EACH ROW EXECUTE FUNCTION trg_fn_check_active_student();

-- T5. Only one semester can be the current semester
CREATE OR REPLACE FUNCTION trg_fn_single_current_semester()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.is_current THEN
        UPDATE semesters SET is_current = FALSE
        WHERE  semester_id <> NEW.semester_id AND is_current;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_single_current_semester ON semesters;
CREATE TRIGGER trg_single_current_semester
AFTER INSERT OR UPDATE OF is_current ON semesters
FOR EACH ROW WHEN (NEW.is_current) EXECUTE FUNCTION trg_fn_single_current_semester();


-- =====================================================================
-- PART 5 - INDEXES (make searching and joining faster)
-- Primary keys and UNIQUE columns are indexed automatically.
-- These extra indexes cover the columns we search, filter and join on.
-- =====================================================================
CREATE INDEX IF NOT EXISTS idx_students_name        ON students (last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_students_programme   ON students (programme_id);
CREATE INDEX IF NOT EXISTS idx_courses_programme    ON courses (programme_id);
CREATE INDEX IF NOT EXISTS idx_offerings_semester   ON course_offerings (semester_id);
CREATE INDEX IF NOT EXISTS idx_offerings_lecturer   ON course_offerings (lecturer_id);
CREATE INDEX IF NOT EXISTS idx_enrolments_offering  ON enrolments (offering_id);
CREATE INDEX IF NOT EXISTS idx_results_status       ON results (status);
CREATE INDEX IF NOT EXISTS idx_exams_date           ON exams (exam_date);
CREATE INDEX IF NOT EXISTS idx_audit_record         ON audit_log (table_name, record_id);

-- See the indexes that exist:
SELECT tablename, indexname FROM pg_indexes
WHERE  schemaname = 'public' AND indexname LIKE 'idx_%'
ORDER  BY tablename;

-- See PostgreSQL use an index (look for "Index Scan" or "Bitmap Index Scan"):
SET enable_seqscan = OFF;   -- the sample data is small, so force the planner to show index use
EXPLAIN SELECT * FROM students WHERE last_name = 'Kamara';
RESET enable_seqscan;


-- =====================================================================
-- PART 6 - TRANSACTIONS (BEGIN, COMMIT, ROLLBACK, SAVEPOINT)
-- =====================================================================

-- TX1. COMMIT: register a student AND create the login account together.
--      Both are saved, or neither is.
DELETE FROM students WHERE student_no = 'BSE26001';   -- clean-up so the demo can be re-run

BEGIN;
    INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
    VALUES ('BSE26001', 'Ibrahim', 'Kamara', 'M', 'ibrahim.kamara26@students.luct-demo.sl', 2, 2026);

    INSERT INTO users (username, password, role, student_id)
    VALUES ('ibrahim.kamara26', 'Ibrahim1031', 'Student',
            (SELECT student_id FROM students WHERE student_no = 'BSE26001'));
COMMIT;

SELECT s.student_no, u.username, u.role
FROM   students s JOIN users u ON u.student_id = s.student_id
WHERE  s.student_no = 'BSE26001';              -- 1 row: both inserts were saved

-- TX2. ROLLBACK: a lecturer made a mistake, so the change is cancelled.
BEGIN;
    UPDATE results SET coursework_mark = 0
    WHERE  enrolment_id IN (SELECT enrolment_id FROM enrolments WHERE offering_id = 12);
    SELECT COUNT(*) AS zero_marks_inside_transaction
    FROM   results r JOIN enrolments e ON e.enrolment_id = r.enrolment_id
    WHERE  e.offering_id = 12 AND r.coursework_mark = 0;
ROLLBACK;

SELECT COUNT(*) AS zero_marks_after_rollback   -- 0: nothing was changed
FROM   results r JOIN enrolments e ON e.enrolment_id = r.enrolment_id
WHERE  e.offering_id = 12 AND r.coursework_mark = 0;

-- TX3. SAVEPOINT: keep the good part, undo only the bad part.
SELECT exam_id, venue AS venue_before FROM exams WHERE exam_id IN (13, 14) ORDER BY exam_id;

BEGIN;
    UPDATE exams SET venue = 'Examination Hall 2' WHERE exam_id = 13;  -- good change
    SAVEPOINT before_mistake;
    UPDATE exams SET venue = 'Wrong Room' WHERE exam_id = 14;          -- mistake
    ROLLBACK TO SAVEPOINT before_mistake;                             -- undo only the mistake
COMMIT;

SELECT exam_id, venue AS venue_after FROM exams WHERE exam_id IN (13, 14) ORDER BY exam_id;
-- exam 13 = Examination Hall 2 (kept), exam 14 = same as before (mistake undone)

-- TX4. Full results workflow in one transaction, using the procedures
--      (offering 12 = PROG211, whose results are currently "Submitted")
BEGIN;
    CALL sp_approve_results(12, 6);     -- user 6 = exams.officer (Admin)
    CALL sp_publish_results(12);
COMMIT;

SELECT status, COUNT(*) FROM results r
JOIN   enrolments e ON e.enrolment_id = r.enrolment_id
WHERE  e.offering_id = 12 GROUP BY status;    -- all 12 are now Published

-- The audit trigger recorded every one of those changes:
SELECT log_id, action, record_id,
       old_data->>'status' AS old_status, new_data->>'status' AS new_status, changed_at
FROM   audit_log
ORDER  BY log_id DESC
LIMIT  10;
