"""Automated checks for Campus Enroll. Run from the repository root: python -m unittest -v"""
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app  # noqa: E402


def fresh_db(folder):
    path = Path(folder) / "test.sqlite3"
    app.initialize(path)
    return path


class SchemaConstraints(unittest.TestCase):
    """The database itself must refuse invalid data."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = app.connect(fresh_db(self.tmp.name))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def assertRejected(self, sql, message):
        with self.assertRaises(sqlite3.IntegrityError) as caught:
            self.db.execute(sql)
        self.assertIn(message, str(caught.exception))

    def test_name_is_required(self):
        self.assertRejected("INSERT INTO students (name, email) VALUES (NULL, 'x@example.test')", "NOT NULL")

    def test_email_is_unique(self):
        self.assertRejected("INSERT INTO students (name, email) VALUES ('Copy', 'maya@example.test')", "UNIQUE")

    def test_capacity_must_be_positive(self):
        self.assertRejected("INSERT INTO courses (code, title, capacity) VALUES ('ART100', 'Drawing', 0)", "CHECK")

    def test_enrollment_needs_existing_student(self):
        self.assertRejected("INSERT INTO enrollments (student_id, course_id) VALUES (999, 1)", "FOREIGN KEY")

    def test_same_enrollment_only_once(self):
        self.assertRejected("INSERT INTO enrollments (student_id, course_id) VALUES (1, 1)", "UNIQUE")


class Queries(unittest.TestCase):
    """The catalog query keeps empty courses and counts correctly."""

    def test_catalog_counts(self):
        with tempfile.TemporaryDirectory() as tmp, closing(app.connect(fresh_db(tmp))) as db:
            rows = {r["code"]: (r["enrolled"], r["available"]) for r in db.execute(app.CATALOG_SQL)}
        self.assertEqual(rows, {"DB101": (2, 1), "PY201": (2, 1), "STAT210": (1, 1), "WEB110": (0, 2)})

    def test_roster_for_db101(self):
        with tempfile.TemporaryDirectory() as tmp, closing(app.connect(fresh_db(tmp))) as db:
            names = [r["name"] for r in db.execute(app.ROSTER_SQL, (1,))]
        self.assertEqual(names, ["Leo Martins", "Maya Chen"])

    def test_course_index_is_used(self):
        with tempfile.TemporaryDirectory() as tmp, closing(app.connect(fresh_db(tmp))) as db:
            plan = " ".join(r[3] for r in db.execute(
                "EXPLAIN QUERY PLAN SELECT COUNT(*) FROM enrollments WHERE course_id = 1"))
        self.assertIn("idx_enrollments_course", plan)


class QuietHandler(app.Handler):
    def log_message(self, *args):
        pass


class Api(unittest.TestCase):
    """HTTP behaviour, error cases and the race for the last seat."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        self.server.db_path = fresh_db(self.tmp.name)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def seats(self, code):
        _, data = self.call("GET", "/api/catalog")
        return next(c for c in data["courses"] if c["code"] == code)["available"]

    def test_enroll_duplicate_full_and_withdraw(self):
        self.assertEqual(self.call("POST", "/api/enrollments", {"student_id": 4, "course_id": 1})[0], 201)
        self.assertEqual(self.seats("DB101"), 0)
        self.assertEqual(self.call("POST", "/api/enrollments", {"student_id": 4, "course_id": 1}),
                         (409, {"error": "This student is already enrolled in this course."}))
        self.assertEqual(self.call("POST", "/api/enrollments", {"student_id": 3, "course_id": 1}),
                         (409, {"error": "This course is full."}))
        self.assertEqual(self.call("DELETE", "/api/enrollments", {"student_id": 4, "course_id": 1})[0], 200)
        self.assertEqual(self.seats("DB101"), 1)

    def test_invalid_requests(self):
        self.assertEqual(self.call("POST", "/api/enrollments", {"student_id": 999, "course_id": 1})[0], 404)
        self.assertEqual(self.call("POST", "/api/enrollments", {"student_id": "1 OR 1=1", "course_id": 1})[0], 400)
        self.assertEqual(self.call("GET", "/api/roster?course_id=abc")[0], 400)
        self.assertEqual(self.call("DELETE", "/api/enrollments", {"student_id": 4, "course_id": 1})[0], 404)

    def test_last_seat_race(self):
        for _ in range(5):
            results = []
            barrier = threading.Barrier(2)

            def enroll(student):
                barrier.wait()
                results.append(self.call("POST", "/api/enrollments", {"student_id": student, "course_id": 1})[0])

            threads = [threading.Thread(target=enroll, args=(s,)) for s in (3, 4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(sorted(results), [201, 409])
            self.assertEqual(self.seats("DB101"), 0)
            for student in (3, 4):
                self.call("DELETE", "/api/enrollments", {"student_id": student, "course_id": 1})


if __name__ == "__main__":
    unittest.main()
