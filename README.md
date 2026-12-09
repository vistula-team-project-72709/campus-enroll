# Relational Databases and SQL: Campus Enroll

Team presentation for **Team Project – IT**, Vistula University, topic **B04 – Relational Databases and SQL** (basic track, recording longer than 40 minutes).

Campus Enroll is a small course registration application that we built to explain the relational model and SQL on a real example: tables, primary and foreign keys, constraints, normalization, `SELECT`, `INNER JOIN`, `LEFT JOIN`, `GROUP BY`, `HAVING`, `INSERT`, `UPDATE`, `DELETE`, transactions and indexes.

## Authors and contributions

| Student | Student ID | GitHub | Contribution |
|---|---|---|---|
| Artem Yuhai | 72709 | [vistula-team-project-72709](https://github.com/vistula-team-project-72709) | Presents the first part: the application, the relational model, keys, constraints, normalization, architecture and SQL from `SELECT` to `GROUP BY` and data changes. Slides 1–17. |
| Kyrylo Yun | 71608 | [vistula-team-project-71608](https://github.com/vistula-team-project-71608) | Presents the second part: transactions, indexes, the code walkthrough, the live demonstration, testing, the exercise and conclusions. Slides 18–50. |

Both of us worked on the database design, the queries and the application. The Git history shows the individual commits.

## Links

- GitHub repository: https://github.com/vistula-team-project-72709/campus-enroll
- Teammate repository (Kyrylo Yun, 71608): https://github.com/vistula-team-project-71608/campus-enroll
- YouTube recording: https://www.youtube.com/watch?v=QVOwCowCoWY
- PowerPoint presentation: [presentation.pptx](https://github.com/vistula-team-project-72709/campus-enroll/blob/main/presentation.pptx)
- PDF copy: [presentation.pdf](presentation.pdf)

## Learning objectives

After watching the presentation you should be able to:

- explain rows, columns, schemas, primary keys, foreign keys and composite keys;
- model a many-to-many relationship with a junction table;
- name the common constraints (`NOT NULL`, `UNIQUE`, `CHECK`, `FOREIGN KEY`) and predict which invalid data they reject;
- explain why normalization removes update anomalies (1NF, 2NF, 3NF);
- write `SELECT` queries with `WHERE`, `ORDER BY`, `INNER JOIN`, `LEFT JOIN`, `GROUP BY` and `HAVING`;
- explain why `COUNT(column)` and `COUNT(*)` differ after a `LEFT JOIN`;
- use parameterized `INSERT`, `UPDATE` and `DELETE` statements safely;
- explain how a transaction prevents two requests from taking the same last seat, and what ACID means;
- explain what an index costs and when it helps, and read `EXPLAIN QUERY PLAN`.

## Contents and timestamps

- 00:00 Introduction: team, topic and the last-seat question (Artem, Kyrylo)
- 01:38 Agenda and project overview
- 03:20 The Campus Enroll application
- 05:01 Rows, columns and schemas
- 06:23 The schema and the many-to-many relationship
- 08:08 Primary, foreign and composite keys
- 10:14 Constraints
- 12:06 Normalization (1NF, 2NF, 3NF)
- 14:20 Architecture: browser, Python server, SQLite
- 15:54 CREATE TABLE
- 17:17 SELECT, WHERE, ORDER BY
- 18:46 INNER JOIN: the course roster
- 20:22 LEFT JOIN: keeping empty courses
- 21:33 GROUP BY and COUNT
- 22:54 INSERT, UPDATE, DELETE
- 24:25 Transactions and ACID (Kyrylo)
- 26:49 Indexes
- 28:09 Code walkthrough
- 33:51 Running the application
- 34:19 Live demonstration
- 37:25 Testing: constraints, API, concurrency, query plans
- 40:54 Exercise: HAVING
- 42:31 What we learned and next steps
- 44:08 Summary and references

Total length: 45 minutes.

## Application overview

![Architecture](doc/architecture.png)

The browser (plain HTML, CSS and JavaScript) calls a small Python HTTP server. The server validates every request, runs parameterized SQL through the `sqlite3` driver and returns JSON. The data is stored in one SQLite file, `campus.sqlite3`.

Design decisions:

- **Python standard library only.** Nothing to install, so the demo runs on any computer with Python.
- **SQL text shown in the UI.** The catalog and roster display the exact query that produced them.
- **Capacity is checked in a transaction.** `BEGIN IMMEDIATE` takes the write lock before the seat count, so two simultaneous requests cannot both take the last seat.
- **The database enforces the rules too.** Constraints and the composite primary key reject bad data even if another program writes to the file.

Limitations: no user accounts, local use only, SQLite allows one writer at a time.

## Database

![Database schema](doc/database-schema.png)

| Table | What it stores | Key |
|---|---|---|
| `students` | Student names and unique email addresses | `id` |
| `courses` | Course codes, titles and seat capacities (`CHECK capacity > 0`) | `id` |
| `enrollments` | A student, a course and the enrollment time | `(student_id, course_id)`, two foreign keys |

Files: [`schema.sql`](schema.sql) (tables, keys, constraints and the `idx_enrollments_course` index), [`seed.sql`](seed.sql) (four fictional students, four courses, five enrollments), [`queries.sql`](queries.sql) (the example queries from the presentation and the exercise solution).

Catalog query, which keeps courses with no students:

```sql
SELECT c.id, c.code, c.title, c.capacity,
       COUNT(e.student_id) AS enrolled,
       c.capacity - COUNT(e.student_id) AS available
FROM courses AS c
LEFT JOIN enrollments AS e ON e.course_id = c.id
GROUP BY c.id, c.code, c.title, c.capacity
ORDER BY c.code;
```

## Prerequisites and setup

- Python 3.11 or later (the server uses `sqlite3` error codes added in 3.11)
- A web browser

```powershell
git clone https://github.com/vistula-team-project-72709/campus-enroll.git
cd campus-enroll
python app.py
```

Open http://127.0.0.1:8000. If `python` is unavailable on Windows, use `py app.py`. Stop the server with Ctrl+C.

The first run creates `campus.sqlite3` with the sample data. Changes persist across restarts. Options:

```powershell
python app.py --port 8001                 # another port
python app.py --db presentation.sqlite3   # a fresh database for a demonstration
```

## API

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/api/catalog` | – | 200, courses with `enrolled` and `available`, students, SQL | – |
| GET | `/api/roster?course_id=1` | – | 200, students in the course, SQL | 400 invalid ID, 404 unknown course |
| POST | `/api/enrollments` | `{"student_id": 4, "course_id": 1}` | 201 `Enrollment saved.` | 400 invalid input, 404 unknown student or course, 409 already enrolled, 409 course full |
| DELETE | `/api/enrollments` | `{"student_id": 4, "course_id": 1}` | 200 `Enrollment withdrawn.` | 400, 404 no such enrollment |

```text
$ curl -X POST -H "Content-Type: application/json" -d '{"student_id": 999, "course_id": 1}' http://127.0.0.1:8000/api/enrollments
404 {"error": "Student could not be found."}
```

## Live demonstration

1. Start a fresh database: `python app.py --db presentation.sqlite3`.
2. DB101 shows 2 / 3 and WEB110 shows 0 / 2. Open **View catalog SQL**.
3. Select DB101 in **Course roster**: Leo Martins and Maya Chen. Open **View roster SQL**.
4. Enroll Omar Ali in DB101: DB101 becomes 3 / 3 (Full).
5. Enroll Omar again: duplicate message. Enroll Sara Nowak: course full message.
6. Withdraw Omar: back to the starting state.

| | |
|---|---|
| ![Start](doc/screenshots/01_start.jpg) | ![Catalog SQL](doc/screenshots/02_catalog_sql.jpg) |
| ![Omar enrolled](doc/screenshots/07_omar_enrolled.jpg) | ![Course full](doc/screenshots/09_sara_full.jpg) |

All screenshots: [doc/screenshots](doc/screenshots).

## Verification

```powershell
python -m unittest discover -s tests -v
```

[`tests/test_campus_enroll.py`](tests/test_campus_enroll.py) uses only the standard library and a temporary database. It checks:

- the five constraints (`NOT NULL`, `UNIQUE` email, `CHECK` capacity, `FOREIGN KEY`, composite primary key);
- the catalog counts (WEB110 has 0 students and 2 seats), the DB101 roster and that the course index is used;
- enroll, duplicate, full course and withdraw through the HTTP API;
- invalid requests (404 and 400 responses);
- the race for the last seat: two threads enroll at the same moment, five times; each time exactly one gets 201 and the other 409.

Result on our machine:

```text
Ran 11 tests in 1.6s
OK
```

## Repository structure

```text
campus-enroll/
├── README.md
├── presentation.pptx      # editable slides, speaker notes match the recording
├── presentation.pdf
├── app.py                 # HTTP server, SQL, transactions
├── schema.sql
├── seed.sql
├── queries.sql
├── static/                # index.html, styles.css, app.js
├── tests/                 # automated verification
└── doc/
    ├── architecture.png
    ├── database-schema.png
    └── screenshots/
```

## References

- PostgreSQL Tutorial: https://www.postgresql.org/docs/current/tutorial.html
- SQLite Foreign Key Support: https://www.sqlite.org/foreignkeys.html
- SQLite Transactions: https://www.sqlite.org/lang_transaction.html
- SQLite Query Planner: https://www.sqlite.org/queryplanner.html
- SQLite `EXPLAIN QUERY PLAN`: https://www.sqlite.org/eqp.html
- Python `sqlite3` module: https://docs.python.org/3/library/sqlite3.html
- Python `http.server` module: https://docs.python.org/3/library/http.server.html

The narration was generated with Microsoft neural text-to-speech voices from our own script. All student names and emails in the sample data are fictional.
