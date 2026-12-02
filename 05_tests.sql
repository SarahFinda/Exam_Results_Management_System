-- =====================================================================
--  Digital Exam & Results Management System
--  File 05: Database testing
--  Run after files 01-04. Every test is run inside ONE transaction that is
--  ROLLED BACK at the end, so your data is NOT changed.
--  The final SELECT shows a PASS/FAIL table: screenshot it for your report
--  and GitHub ("database testing results").
-- =====================================================================

BEGIN;

CREATE TEMP TABLE test_results (
    test_no   SERIAL,
    category  VARCHAR(20),
    test_name VARCHAR(120),
    outcome   VARCHAR(4),
    detail    TEXT
) ON COMMIT DROP;

-- Helper: the statement SHOULD be rejected by the database
CREATE FUNCTION pg_temp.expect_error(p_cat TEXT, p_name TEXT, p_sql TEXT) RETURNS VOID AS $$
BEGIN
    EXECUTE p_sql;
    INSERT INTO test_results (category, test_name, outcome, detail)
    VALUES (p_cat, p_name, 'FAIL', 'Statement was accepted but should have been rejected');
EXCEPTION WHEN OTHERS THEN
    INSERT INTO test_results (category, test_name, outcome, detail)
    VALUES (p_cat, p_name, 'PASS', 'Rejected: ' || SQLERRM);
END;
$$ LANGUAGE plpgsql;

-- Helper: the statement SHOULD succeed
CREATE FUNCTION pg_temp.expect_ok(p_cat TEXT, p_name TEXT, p_sql TEXT) RETURNS VOID AS $$
BEGIN
    EXECUTE p_sql;
    INSERT INTO test_results (category, test_name, outcome, detail)
    VALUES (p_cat, p_name, 'PASS', 'Statement succeeded');
EXCEPTION WHEN OTHERS THEN
    INSERT INTO test_results (category, test_name, outcome, detail)
    VALUES (p_cat, p_name, 'FAIL', SQLERRM);
END;
$$ LANGUAGE plpgsql;

-- Helper: a condition SHOULD be true
CREATE FUNCTION pg_temp.expect_true(p_cat TEXT, p_name TEXT, p_condition BOOLEAN, p_detail TEXT)
RETURNS VOID AS $$
    INSERT INTO test_results (category, test_name, outcome, detail)
    VALUES (p_cat, p_name, CASE WHEN p_condition THEN 'PASS' ELSE 'FAIL' END, p_detail);
$$ LANGUAGE sql;


-- ---------------------------------------------------------------------
-- 1. CONSTRAINTS (keys, CHECK, UNIQUE, NOT NULL, FOREIGN KEY)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('Constraint', 'Coursework mark above 40 is rejected',
  $q$UPDATE results SET coursework_mark = 45 WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Draft')$q$);
SELECT pg_temp.expect_error('Constraint', 'Negative exam mark is rejected',
  $q$UPDATE results SET exam_mark = -5 WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Draft')$q$);
SELECT pg_temp.expect_error('Constraint', 'Duplicate student number is rejected',
  $q$INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
     VALUES ('BIT25001','Test','User','M','test.user@students.luct-demo.sl',1,2025)$q$);
SELECT pg_temp.expect_error('Constraint', 'Invalid email address is rejected',
  $q$INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
     VALUES ('BIT26999','Test','User','M','not-an-email',1,2026)$q$);
SELECT pg_temp.expect_error('Constraint', 'Invalid gender value is rejected',
  $q$INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
     VALUES ('BIT26998','Test','User','X','t.u@students.luct-demo.sl',1,2026)$q$);
SELECT pg_temp.expect_error('Constraint', 'Missing first name (NOT NULL) is rejected',
  $q$INSERT INTO students (student_no, last_name, gender, email, programme_id, enrolment_year)
     VALUES ('BIT26997','User','M','t.u2@students.luct-demo.sl',1,2026)$q$);
SELECT pg_temp.expect_error('Foreign key', 'Student on a programme that does not exist is rejected',
  $q$INSERT INTO students (student_no, first_name, last_name, gender, email, programme_id, enrolment_year)
     VALUES ('BIT26996','Test','User','M','t.u3@students.luct-demo.sl',999,2026)$q$);
SELECT pg_temp.expect_error('Foreign key', 'Deleting a faculty that has programmes is blocked',
  $q$DELETE FROM faculties WHERE faculty_id = 1$q$);
SELECT pg_temp.expect_error('Constraint', 'Enrolling the same student twice is rejected',
  $q$INSERT INTO enrolments (student_id, offering_id) VALUES (905001001, 1)$q$);
SELECT pg_temp.expect_error('Constraint', 'Same course offered twice in one semester is rejected',
  $q$INSERT INTO course_offerings (course_id, semester_id, lecturer_id) VALUES (1, 1, 2)$q$);
SELECT pg_temp.expect_error('Constraint', 'Semester ending before it starts is rejected',
  $q$INSERT INTO semesters (academic_year, term, start_date, end_date) VALUES ('2027/2028','Semester 1','2027-09-01','2027-08-01')$q$);
SELECT pg_temp.expect_error('Constraint', 'Admin account linked to a student is rejected',
  $q$INSERT INTO users (username, password, role, student_id) VALUES ('wrong.role','Wrong2026','Admin',905001001)$q$);
SELECT pg_temp.expect_error('Constraint', 'Approving a result with no approver is rejected',
  $q$UPDATE results SET status = 'Approved' WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Submitted')$q$);

-- ---------------------------------------------------------------------
-- 2. TRIGGERS
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('Trigger', 'Editing a PUBLISHED result is blocked',
  $q$UPDATE results SET exam_mark = 60 WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Published')$q$);
SELECT pg_temp.expect_error('Trigger', 'Deleting a PUBLISHED result is blocked',
  $q$DELETE FROM results WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Published')$q$);
SELECT pg_temp.expect_error('Trigger', 'Jumping from Draft straight to Published is blocked',
  $q$UPDATE results SET status='Published', exam_mark=30, approved_by=6 WHERE result_id = (SELECT MIN(result_id) FROM results WHERE status='Draft')$q$);
SELECT pg_temp.expect_error('Trigger', 'A Suspended student cannot be enrolled',
  $q$INSERT INTO enrolments (student_id, offering_id)
     SELECT s.student_id, co.offering_id FROM students s, course_offerings co
     JOIN courses c ON c.course_id = co.course_id
     WHERE s.status = 'Suspended' AND c.course_code = 'SEC210' LIMIT 1$q$);

DO $$
DECLARE
    v_before INT;  v_after INT;
    v_rid INT;     v_old TIMESTAMP;  v_new TIMESTAMP;
BEGIN
    SELECT MIN(result_id) INTO v_rid FROM results WHERE status = 'Draft';
    SELECT updated_at INTO v_old FROM results WHERE result_id = v_rid;
    SELECT COUNT(*) INTO v_before FROM audit_log WHERE record_id = v_rid AND action = 'UPDATE';

    UPDATE results SET exam_mark = 35 WHERE result_id = v_rid;

    SELECT COUNT(*) INTO v_after FROM audit_log WHERE record_id = v_rid AND action = 'UPDATE';
    SELECT updated_at INTO v_new FROM results WHERE result_id = v_rid;

    PERFORM pg_temp.expect_true('Trigger', 'Audit log records every change to a result',
            v_after = v_before + 1, format('audit rows for result %s: %s -> %s', v_rid, v_before, v_after));
    PERFORM pg_temp.expect_true('Trigger', 'updated_at is refreshed automatically on update',
            v_new > v_old, format('%s -> %s', v_old, v_new));
END $$;

DO $$
BEGIN
    UPDATE semesters SET is_current = TRUE WHERE academic_year = '2026/2027' AND term = 'Semester 2';
    PERFORM pg_temp.expect_true('Trigger', 'Only one semester can be current at a time',
            (SELECT COUNT(*) FROM semesters WHERE is_current) = 1,
            'current semesters = ' || (SELECT COUNT(*) FROM semesters WHERE is_current));
END $$;

-- ---------------------------------------------------------------------
-- 3. FUNCTIONS
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_true('Function', 'fn_get_grade: 72 = A, 40 = D, 39.9 = F',
       fn_get_grade(72) = 'A' AND fn_get_grade(40) = 'D' AND fn_get_grade(39.9) = 'F',
       format('72=%s, 40=%s, 39.9=%s', fn_get_grade(72), fn_get_grade(40), fn_get_grade(39.9)));
SELECT pg_temp.expect_true('Function', 'fn_get_grade_point: 65 = 3.00',
       fn_get_grade_point(65) = 3.00, 'result = ' || fn_get_grade_point(65));
SELECT pg_temp.expect_true('Function', 'fn_student_gpa is always between 0 and 4',
       (SELECT bool_and(fn_student_gpa(student_id) BETWEEN 0 AND 4) FROM students),
       'checked for all students');
SELECT pg_temp.expect_true('Function', 'fn_student_gpa matches a manual calculation for BIT25001',
       fn_student_gpa(905001001) = (SELECT ROUND(SUM(grade_point * credit_hours) / SUM(credit_hours), 2)
                            FROM vw_published_transcript WHERE student_id = 905001001),
       'fn = ' || fn_student_gpa(905001001));
SELECT pg_temp.expect_true('Function', 'fn_classification: 3.70 = First Class, 1.50 = Probation',
       fn_classification(3.70) = 'First Class' AND fn_classification(1.50) = 'Probation',
       fn_classification(3.70) || ' / ' || fn_classification(1.50));

-- ---------------------------------------------------------------------
-- 4. STORED PROCEDURES
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_ok('Procedure', 'sp_enrol_student enrols a valid student',
  $q$INSERT INTO course_offerings (course_id, semester_id, lecturer_id)
       SELECT course_id, 4, 1009 FROM courses WHERE course_code = 'SCM3017';
     CALL sp_enrol_student('BIT25001', 'SCM3017', 4)$q$);
SELECT pg_temp.expect_error('Procedure', 'sp_enrol_student rejects a student who does not exist',
  $q$CALL sp_enrol_student('XXX99999', 'PROG211', 3)$q$);
SELECT pg_temp.expect_error('Procedure', 'sp_enrol_student rejects a course not offered that semester',
  $q$CALL sp_enrol_student('BIT25001', 'MGT101', 3)$q$);
SELECT pg_temp.expect_ok('Procedure', 'sp_record_marks inserts or updates marks',
  format('CALL sp_record_marks(%s, 30, 45)',
         (SELECT MIN(e.enrolment_id) FROM enrolments e
          LEFT JOIN results r ON r.enrolment_id = e.enrolment_id
          WHERE r.result_id IS NULL)));
SELECT pg_temp.expect_error('Procedure', 'sp_approve_results rejects a non-Admin user',
  $q$CALL sp_approve_results(14, 8)$q$);   -- user 8 = a Lecturer
SELECT pg_temp.expect_error('Procedure', 'sp_publish_results fails when nothing is approved',
  $q$CALL sp_publish_results(13)$q$);
SELECT pg_temp.expect_ok('Procedure', 'Full workflow: submit -> approve -> publish',
  $q$CALL sp_approve_results(14, 6); CALL sp_publish_results(14)$q$);

-- ---------------------------------------------------------------------
-- 5. VIEWS
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_true('View', 'vw_published_transcript shows ONLY published results',
       (SELECT COUNT(*) FROM vw_published_transcript) = (SELECT COUNT(*) FROM results WHERE status='Published'),
       (SELECT COUNT(*) FROM vw_published_transcript) || ' rows');
SELECT pg_temp.expect_true('View', 'vw_result_details total = coursework + exam',
       NOT EXISTS (SELECT 1 FROM vw_result_details WHERE total_mark <> coursework_mark + exam_mark),
       'checked every row');
SELECT pg_temp.expect_true('View', 'vw_student_details has one row per student',
       (SELECT COUNT(*) FROM vw_student_details) = (SELECT COUNT(*) FROM students),
       (SELECT COUNT(*) FROM vw_student_details) || ' students');

-- ---------------------------------------------------------------------
-- 6. TRANSACTION ATOMICITY (all-or-nothing)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('Transaction', 'Two inserts where the 2nd fails: the 1st is undone too',
  $q$INSERT INTO lecturers (staff_no, first_name, last_name, email, faculty_id)
       VALUES ('LUCT-ST-900','Atomic','Test','atomic.test@staff.luct-demo.sl',1);
     INSERT INTO lecturers (staff_no, first_name, last_name, email, faculty_id)
       VALUES ('LUCT-ST-901','Bad','Faculty','bad.faculty@staff.luct-demo.sl',999)$q$);
SELECT pg_temp.expect_true('Transaction', '...and the first lecturer was NOT saved',
       NOT EXISTS (SELECT 1 FROM lecturers WHERE staff_no = 'LUCT-ST-900'), 'LUCT-ST-900 not found');

-- ---------------------------------------------------------------------
-- 7. INDEXES
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_true('Index', 'All 9 custom indexes exist',
       (SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' AND indexname LIKE 'idx_%') = 9,
       (SELECT COUNT(*) FROM pg_indexes WHERE schemaname='public' AND indexname LIKE 'idx_%') || ' found');


-- =====================================================================
-- TEST REPORT  (screenshot this)
-- =====================================================================
SELECT test_no, category, test_name, outcome, detail FROM test_results ORDER BY test_no;

SELECT COUNT(*)                                  AS total_tests,
       COUNT(*) FILTER (WHERE outcome = 'PASS')  AS passed,
       COUNT(*) FILTER (WHERE outcome = 'FAIL')  AS failed
FROM   test_results;

ROLLBACK;   -- undo every change the tests made
