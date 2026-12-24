from config import SUBJECTS, attendance_table, connect_db

# MySQL connection config
db = connect_db()
cursor = db.cursor()

def enter_new_student():
    print("\nEnter New Student Details:")
    roll_no = input("Roll No: ")
    name = input("Name: ")
    email = input("Email: ")
    fathers_name = input("Father's Name: ")
    class_id = input("Class ID: ")

    query = "INSERT INTO student_details (roll_no, name, email, fathers_name, class_id) VALUES (%s, %s, %s, %s, %s)"
    values = (roll_no, name, email, fathers_name, class_id)
    cursor.execute(query, values)
    db.commit()
    print("✅ Student added successfully.")

def update_subject_table():
    subject = input("\nEnter subject code (e.g., 24bcs301): ")
    
    # Check if table exists
    cursor.execute("SHOW TABLES LIKE %s", (subject,))
    if cursor.fetchone():
        mode = input("Do you want to update 'specific' or 'all' entries? ").lower()

        if mode == "specific":
            while True:
                roll_no = input("Enter Roll No (or type 'done' to finish): ")
                if roll_no.lower() == 'done':
                    break
                cursor.execute("SELECT roll_no, name, class_id FROM student_details WHERE roll_no = %s", (roll_no,))
                student = cursor.fetchone()
                if student:
                    mentor = input("Enter Mentor Name: ")
                    insert_query = f"INSERT INTO {subject} (roll_no, name, class_id, mentor_name) VALUES (%s, %s, %s, %s)"
                    cursor.execute(insert_query, student + (mentor,))
                    db.commit()
                    print(f"✅ Added {roll_no} to {subject}.")
                else:
                    print("❌ Roll number not found in student_details.")

        elif mode == "all":
            # Fetch existing roll numbers in subject table
            cursor.execute(f"SELECT roll_no FROM {subject}")
            existing_rolls = {row[0] for row in cursor.fetchall()}

            # Fetch all students from student_details
            cursor.execute("SELECT roll_no, name, class_id FROM student_details")
            students = cursor.fetchall()

            new_entries = []

            for student in students:
                if student[0] not in existing_rolls:
                    # Insert new record with empty mentor_name
                    insert_query = f"INSERT INTO {subject} (roll_no, name, class_id, mentor_name) VALUES (%s, %s, %s, '')"
                    cursor.execute(insert_query, student)
                    new_entries.append(student[0])  # Store roll_no for mentor update

            db.commit()
            print(f"✅ Inserted {len(new_entries)} new students to {subject}.")

            # Now ask mentor names only for new roll numbers
            for roll_no in new_entries:
                mentor = input(f"Enter Mentor Name for {roll_no}: ")
                update_query = f"UPDATE {subject} SET mentor_name = %s WHERE roll_no = %s"
                cursor.execute(update_query, (mentor, roll_no))
            db.commit()
            print("✅ Mentor names updated for new entries.")
        else:
            print("❌ Invalid mode.")
    else:
        print("❌ Table does not exist.")


def refresh_attendance_entry():
    print("\nRefreshing Attendance Table...")
    # Copy each subject's students into this month's attendance table
    for subject in SUBJECTS:
        att_table = attendance_table(subject)
        cursor.execute(f"""
            INSERT IGNORE INTO {att_table} (roll_no, name, fathers_name)
            SELECT s.roll_no, s.name, s.fathers_name
            FROM {subject} c JOIN student_details s ON s.roll_no = c.roll_no
        """)
        print(f"✅ {att_table}: {cursor.rowcount} new student(s) added.")
    db.commit()

def main():
    while True:
        print("\n--- Admin Panel ---")
        print("1. Enter New Student")
        print("2. Update Subject Table")
        print("3. Refresh Attendance Entry")
        print("4. Exit")

        choice = input("Choose an option (1-4): ")

        if choice == "1":
            enter_new_student()
        elif choice == "2":
            update_subject_table()
        elif choice == "3":
            refresh_attendance_entry()
        elif choice == "4":
            print("Exiting admin panel.")
            break
        else:
            print("❌ Invalid option. Try again.")

if __name__ == "__main__":
    main()
