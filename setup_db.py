"""Create the tables. With --import-excel, also load students from 24bcsdata/*.xlsx."""
import argparse
import glob
import os
import secrets

import pandas as pd

import config

ACCOUNTS_FILE = config.BASE_DIR / "student_logins.local.csv"


def create_tables(cur):
    cur.execute("""CREATE TABLE IF NOT EXISTS student_details (
        roll_no VARCHAR(20) PRIMARY KEY, name VARCHAR(100) NOT NULL, email VARCHAR(255),
        fathers_name VARCHAR(100), class_id VARCHAR(20))""")
    cur.execute("""CREATE TABLE IF NOT EXISTS login_student (
        username VARCHAR(20) PRIMARY KEY, password VARCHAR(255) NOT NULL)""")
    # Studen_dashboard.py reads columns by position: keep this order
    days = ", ".join(f"`{d}` INT DEFAULT 0" for d in range(1, 32))
    for subject in config.SUBJECTS:
        cur.execute(f"""CREATE TABLE IF NOT EXISTS `{subject}` (
            roll_no VARCHAR(20) PRIMARY KEY, name VARCHAR(100), class_id VARCHAR(20),
            mentor_name VARCHAR(100) DEFAULT '')""")
        for month in config.MONTHS:
            cur.execute(f"""CREATE TABLE IF NOT EXISTS `{config.attendance_table(subject, month)}` (
                roll_no VARCHAR(20) PRIMARY KEY, name VARCHAR(100), fathers_name VARCHAR(100),
                {days}, total_classes_held INT DEFAULT 0, total_classes_attended INT DEFAULT 0)""")


def import_excel(cur):
    students = {}
    for path in glob.glob(os.path.join(config.DATA_DIR, "*.xlsx")):
        for row in pd.read_excel(path, dtype=str).itertuples():
            students[row.roll_no] = (row.roll_no, row.name, row.fathers_name)
    logins = []
    for roll_no, name, father in students.values():
        cur.execute("INSERT IGNORE INTO student_details (roll_no, name, fathers_name, class_id) "
                    "VALUES (%s, %s, %s, %s)", (roll_no, name, father, config.CLASS_ID))
        password = secrets.token_urlsafe(8)
        cur.execute("INSERT IGNORE INTO login_student VALUES (%s, %s)", (roll_no, password))
        if cur.rowcount:
            logins.append(f"{roll_no},{password}\n")
        for subject in config.SUBJECTS:
            cur.execute(f"INSERT IGNORE INTO `{subject}` (roll_no, name, class_id) VALUES (%s, %s, %s)",
                        (roll_no, name, config.CLASS_ID))
            for month in config.MONTHS:
                cur.execute(f"INSERT IGNORE INTO `{config.attendance_table(subject, month)}` "
                            "(roll_no, name, fathers_name) VALUES (%s, %s, %s)", (roll_no, name, father))
    if logins:
        with open(ACCOUNTS_FILE, "a", encoding="utf-8") as f:
            f.writelines(logins)
    print(f"✅ {len(students)} students found, {len(logins)} new dashboard logins in {ACCOUNTS_FILE.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import-excel", action="store_true")
    args = parser.parse_args()
    db = config.connect_db()
    cur = db.cursor()
    create_tables(cur)
    print("✅ Tables ready.")
    if args.import_excel:
        import_excel(cur)
    db.commit()
    db.close()
