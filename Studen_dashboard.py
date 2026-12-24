import tkinter as tk
from tkinter import messagebox, ttk
import config
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import os

# DB CONNECTION
db = config.connect_db()
cursor = db.cursor()

# Constants
months = config.MONTHS
subjects = config.SUBJECTS

root = tk.Tk()
root.title("Student Attendance Viewer")
root.geometry("1200x700")

# Frames
login_frame = tk.Frame(root)
login_frame.pack(pady=50)

tk.Label(login_frame, text="Username (Roll No):").grid(row=0, column=0, padx=10, pady=10)
username_entry = tk.Entry(login_frame)
username_entry.grid(row=0, column=1, padx=10, pady=10)

tk.Label(login_frame, text="Password:").grid(row=1, column=0, padx=10, pady=10)
password_entry = tk.Entry(login_frame, show="*")
password_entry.grid(row=1, column=1, padx=10, pady=10)

tk.Label(login_frame, text="Select Month:").grid(row=2, column=0, padx=10, pady=10)
month_var = tk.StringVar()
month_menu = ttk.Combobox(login_frame, textvariable=month_var, values=months, state="readonly")
month_menu.current(datetime.now().month - 1)
month_menu.grid(row=2, column=1, padx=10, pady=10)

# PDF Export Function
def export_to_pdf(attendance_data, roll_no, month):
    directory = config.PDF_DIR
    os.makedirs(directory, exist_ok=True)
    file_path = os.path.join(directory, f"{roll_no}_{month}.pdf")

    c = canvas.Canvas(file_path, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    y = 750
    c.drawString(50, y, f"Attendance Report for {roll_no} - {month.upper()}")
    y -= 30

    for subj, data in attendance_data.items():
        c.setFont("Helvetica-Bold", 12)
        c.setFillColorRGB(1, 0, 0)
        c.drawString(50, y, f"Subject: {subj}")
        c.setFillColorRGB(0, 0, 0)
        y -= 20

        headers = list(data["dates"].keys())
        values = list(data["dates"].values())

        # Paginate if too many columns
        chunk_size = 6
        for i in range(0, len(headers), chunk_size):
            chunk_headers = headers[i:i+chunk_size]
            chunk_values = values[i:i+chunk_size]

            c.setFont("Helvetica-Bold", 10)
            for j, h in enumerate(chunk_headers):
                c.drawString(50 + j * 80, y, str(h))
            y -= 20

            c.setFont("Helvetica", 10)
            for j, v in enumerate(chunk_values):
                c.drawString(50 + j * 80, y, str(v))
            y -= 30

            if y < 100:
                c.showPage()
                y = 750

        # Totals
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, f"Total Classes Held: {data['total_held']}")
        y -= 20
        c.drawString(50, y, f"Total Classes Attended: {data['total_attended']}")
        y -= 20
        c.drawString(50, y, f"Attendance Percentage: {data['percentage']:.2f}%")
        y -= 40

    c.save()
    messagebox.showinfo("PDF Exported", f"PDF saved as {file_path}")

# Display Attendance
def show_attendance(roll_no, selected_month):
    login_frame.pack_forget()
    notebook = ttk.Notebook(root)
    notebook.pack(expand=True, fill="both")

    attendance_data = {}

    for subj in subjects:
        table_name = f"att_{subj}_{selected_month}"
        try:
            cursor.execute(f"SHOW COLUMNS FROM {table_name}")
            columns = [col[0] for col in cursor.fetchall() if col[0].isdigit()]
        except:
            messagebox.showwarning("Missing Table", f"No table found for {subj} in {selected_month}")
            continue

        display_columns = ["Roll No", "Name"] + columns + ["Total Held", "Total Attended"]
        cursor.execute(f"SELECT * FROM {table_name} WHERE roll_no = %s", (roll_no,))
        result = cursor.fetchone()

        if not result:
            messagebox.showinfo("Info", f"No attendance found for {roll_no} in {subj}")
            continue

        tab = tk.Frame(notebook)
        notebook.add(tab, text=subj)

        # Add scrollable frame
        tree_scroll_x = tk.Scrollbar(tab, orient="horizontal")
        tree_scroll_x.pack(side="bottom", fill="x")

        tree = ttk.Treeview(tab, columns=display_columns, show='headings', xscrollcommand=tree_scroll_x.set)
        tree_scroll_x.config(command=tree.xview)
        tree.pack(expand=True, fill="both")

        for col in display_columns:
            tree.heading(col, text=col)
            tree.column(col, anchor="center", width=80)

        # Collect row data
        row = []
        date_data = {}
        for i, col in enumerate(display_columns):
            if col == "Roll No":
                row.append(result[0])
            elif col == "Name":
                row.append(result[1])
            elif col == "Total Held":
                row.append(result[-2])
            elif col == "Total Attended":
                row.append(result[-1])
            else:
                idx = int(col)
                attendance_val = result[idx + 2]  # offset
                row.append(attendance_val)
                date_data[col] = attendance_val

        tree.insert("", "end", values=row)

        # Calculate and show %
        total_held = result[-2]
        total_attended = result[-1]
        percentage = (total_attended / total_held * 100) if total_held else 0

        bottom_frame = tk.Frame(tab)
        bottom_frame.pack(pady=10)

        tk.Label(bottom_frame, text="Attendance in", font=("Arial", 12)).pack(side="left")
        tk.Label(bottom_frame, text=subj, font=("Arial", 12, "bold"), fg="red").pack(side="left")
        tk.Label(bottom_frame, text=f": {percentage:.2f}%", font=("Arial", 12)).pack(side="left")

        # For PDF export
        attendance_data[subj] = {
            "dates": date_data,
            "total_held": total_held,
            "total_attended": total_attended,
            "percentage": percentage
        }

    # PDF Export Button
    export_btn = tk.Button(root, text="Download PDF", bg="orange", font=("Arial", 12, "bold"),
                           command=lambda: export_to_pdf(attendance_data, roll_no, selected_month))
    export_btn.pack(pady=15)

# Login
def login():
    username = username_entry.get()
    password = password_entry.get()
    selected_month = month_var.get()

    if not username or not password or not selected_month:
        messagebox.showerror("Error", "Please fill all fields.")
        return

    cursor.execute("SELECT password FROM login_student WHERE username = %s", (username,))
    res = cursor.fetchone()

    if res and res[0] == password:
        show_attendance(username, selected_month)
    else:
        messagebox.showerror("Login Failed", "Invalid username or password.")

# Login Button
tk.Button(login_frame, text="Login", command=login, width=25, bg="skyblue", font=("Arial", 11)).grid(row=3, column=0, columnspan=2, pady=20)

root.mainloop()
cursor.close()
db.close()

