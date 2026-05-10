"""Demo/Test: SQLite-Datenbank + CLI-Aufrufe."""

from sqlalchemy import create_engine, text


def create_demo_db(path: str = "demo.db"):
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS company (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                founded_year INTEGER
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS department (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                company_id INTEGER REFERENCES company(id)
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS employee (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                department_id INTEGER REFERENCES department(id),
                salary REAL
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS project (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                budget REAL
            )
        """))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS employee_project (
                employee_id INTEGER REFERENCES employee(id),
                project_id INTEGER REFERENCES project(id),
                role TEXT,
                PRIMARY KEY (employee_id, project_id)
            )
        """))
        conn.execute(text("INSERT OR IGNORE INTO company (id, name, founded_year) VALUES (1, 'Acme Corp', 1990)"))
        conn.execute(text("INSERT OR IGNORE INTO department (id, name, company_id) VALUES (1, 'Engineering', 1), (2, 'Sales', 1)"))
        conn.execute(text("INSERT OR IGNORE INTO employee (id, name, email, department_id, salary) VALUES (1, 'Alice', 'alice@acme.com', 1, 90000), (2, 'Bob', 'bob@acme.com', 1, 85000), (3, 'Charlie', 'charlie@acme.com', 2, 75000)"))
        conn.execute(text("INSERT OR IGNORE INTO project (id, title, budget) VALUES (1, 'Apollo', 500000), (2, 'Zeus', 300000)"))
        conn.execute(text("INSERT OR IGNORE INTO employee_project (employee_id, project_id, role) VALUES (1, 1, 'Lead'), (2, 1, 'Dev'), (1, 2, 'Advisor')"))
    print(f"Demo-DB erstellt: {path}")


if __name__ == "__main__":
    create_demo_db()
