import sqlite3
import sys
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import ttk, messagebox, filedialog


DEMO = "--demo" in sys.argv
path = Path(__file__).with_name("study.db")
if DEMO:
    db = sqlite3.connect(":memory:")
else:
    db = sqlite3.connect(path)

db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")

db.execute("""
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE
    )
""")

db.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        subject_id INTEGER NOT NULL REFERENCES subjects(id),
        due TEXT NOT NULL,
        priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 3),
        note TEXT NOT NULL,
        done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
    )
""")

LEVELS = ["Низкий", "Средний", "Высокий"]
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
DAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def save_task(title, subject, due, priority, note, task_id=None):
    subject = " ".join(subject.split())
    title = title.strip()
    if not title or not subject:
        raise ValueError("Заполните название задания и предмет.")
    if subject.casefold() == "все предметы":
        raise ValueError("Это название используется в фильтре. Уточните предмет.")
    if len(title) > 120 or len(subject) > 45:
        raise ValueError("Допустимо до 120 символов в названии и до 45 в предмете.")

    try:
        deadline = datetime.strptime(due.strip(), "%d.%m.%Y").date()
    except ValueError:
        raise ValueError("Укажите реальную дату в формате ДД.ММ.ГГГГ.")
    if not 1900 <= deadline.year <= 9998:
        raise ValueError("Укажите год от 1900 до 9998.")

    with db:
        for row in db.execute("SELECT name FROM subjects"):
            if row["name"].casefold() == subject.casefold():
                subject = row["name"]
                break

        db.execute("INSERT OR IGNORE INTO subjects(name) VALUES (?)", (subject,))
        result = db.execute("SELECT id FROM subjects WHERE name = ?", (subject,))
        subject_id = result.fetchone()["id"]

        values = (title, subject_id, deadline.isoformat(), priority, note.strip())
        if task_id is None:
            cursor = db.execute("""
                INSERT INTO tasks(title, subject_id, due, priority, note)
                VALUES (?, ?, ?, ?, ?)
            """, values)
            return cursor.lastrowid

        db.execute("""
            UPDATE tasks SET title=?, subject_id=?, due=?, priority=?, note=?
            WHERE id=?
        """, values + (task_id,))
        return task_id


def read_tasks():
    return db.execute("""
        SELECT tasks.*, subjects.name AS subject
        FROM tasks JOIN subjects ON tasks.subject_id = subjects.id
        ORDER BY done, due, priority DESC, tasks.id DESC
    """).fetchall()


def load_demo():
    examples = [
        ("Спроектировать схему БД", "Базы данных", -2, 3, "Связать таблицы и указать ключи."),
        ("Сдать лабораторную № 4", "Физика", 0, 3, "Приложить таблицу измерений."),
        ("Подготовить диалог", "Английский", 0, 2, "Тема — собеседование."),
        ("Написать тесты для проекта", "Информатика", 1, 3, "Проверить пустой ввод."),
        ("Решить задачи 12–16", "Математика", 2, 2, "Страница 57."),
        ("Подготовить презентацию", "Базы данных", 3, 1, "Показать пример JOIN."),
        ("Составить конспект", "Физика", 5, 1, "Раздел 3."),
        ("Сдать практическую № 2", "Информатика", -1, 2, ""),
        ("Повторить производные", "Математика", 0, 2, "")
    ]
    for title, subject, offset, level, note in examples:
        due = date.today() + timedelta(days=offset)
        number = save_task(title, subject, due.strftime("%d.%m.%Y"), level, note)
        if number >= 8:
            db.execute("UPDATE tasks SET done=1 WHERE id=?", (number,))
    db.commit()


BG, INK, MUTED = "#F2F4F7", "#233142", "#506178"
PANEL, BLUE, GREEN, RED = "#E1E8F0", "#31669F", "#206845", "#A23239"
WHITE = "#FFFFFF"
FONT = ("Segoe UI", -14)
BOLD = ("Segoe UI", -14, "bold")


def label(parent, text, font=FONT, color=INK):
    return tk.Label(parent, text=text, font=font, fg=color, bg=parent["bg"], bd=0)


def button(parent, text, action, bg=WHITE, fg=INK):
    return tk.Button(parent, text=text, command=action, bg=bg, fg=fg, font=BOLD,
                     activebackground="#DBE3FF", activeforeground=INK,
                     bd=0, relief="flat", padx=13, pady=9, cursor="hand2",
                     highlightthickness=0, disabledforeground="#64728C")


def popup(title):
    box = tk.Toplevel(root, bg=WHITE, padx=24, pady=19)
    box.title(title)
    box.transient(root)
    box.resizable(False, False)
    box.grab_set()
    box.bind("<Escape>", lambda event: box.destroy())
    label(box, title, ("Segoe UI", -22, "bold")).pack(anchor="w", pady=(0, 6))
    return box


def center(box):
    box.update_idletasks()
    x = root.winfo_rootx() + (root.winfo_width() - box.winfo_reqwidth()) // 2
    y = root.winfo_rooty() + (root.winfo_height() - box.winfo_reqheight()) // 2
    box.geometry(f"+{max(0, x)}+{max(0, y)}")


records = {}
view = "Все задания"
day_filter = None
monday = date.today() - timedelta(days=date.today().weekday())


def status(row):
    if row["done"]:
        return "Выполнено"
    today = date.today().isoformat()
    if row["due"] < today:
        return "Просрочено"
    if row["due"] == today:
        return "Сегодня"
    return "В работе"


def refresh(event=None):
    records.clear()
    rows = read_tasks()
    for row in rows:
        records[row["id"]] = row

    names = sorted({row["subject"] for row in rows})
    subject_filter["values"] = ["Все предметы"] + names
    if subject_filter.get() not in names:
        subject_filter.current(0)

    counts = {"Все задания": len(rows), "В работе": 0, "Сегодня": 0,
              "Просрочено": 0, "Выполнено": 0}
    for row in rows:
        if not row["done"]:
            counts["В работе"] += 1
        state = status(row)
        if state != "В работе":
            counts[state] += 1

    for name, widget in menu.items():
        active = name == view and day_filter is None
        widget.config(text=f"{name}  ({counts[name]})", bg=BLUE if active else PANEL,
                      fg=WHITE if active else INK)

    sunday = monday + timedelta(days=6)
    start_month = "" if monday.month == sunday.month else " " + MONTHS[monday.month - 1]
    week_title.config(text=f"{monday.day}{start_month} — {sunday.day} {MONTHS[sunday.month-1]} {sunday.year}")
    for i, widget in enumerate(days):
        day = monday + timedelta(days=i)
        total = sum(1 for r in rows if r["due"] == day.isoformat() and not r["done"])
        background, color = WHITE, INK
        if day == date.today():
            background, color = "#DCE9F9", BLUE
        if day == day_filter:
            background, color = BLUE, WHITE
        widget.config(text=f"{DAYS[i]}   {day:%d}\nОсталось: {total}", bg=background, fg=color)

    for item in table.get_children():
        table.delete(item)
    title = view
    if day_filter:
        title = f"Задания на {day_filter.day} {MONTHS[day_filter.month-1]}"
    heading.config(text=title)

    query = search.get().strip().casefold()
    for row in rows:
        state = status(row)
        if view == "В работе" and row["done"]:
            continue
        if view not in ("Все задания", "В работе") and state != view:
            continue
        if day_filter and row["due"] != day_filter.isoformat():
            continue
        if subject_filter.current() > 0 and row["subject"] != subject_filter.get():
            continue
        if level_filter.current() > 0 and row["priority"] != level_filter.current():
            continue
        text = row["title"] + " " + row["subject"] + " " + row["note"]
        if query not in text.casefold():
            continue

        due = date.fromisoformat(row["due"]).strftime("%d.%m.%Y")
        level = LEVELS[row["priority"] - 1]
        table.insert("", "end", iid=str(row["id"]), tags=(state,),
                     values=(row["title"], row["subject"], due, level, state))

    visible = len(table.get_children())
    summary.config(text=f"Показано {visible} из {len(rows)}")
    empty.place_forget()
    if not visible:
        message = "По этим условиям заданий нет. Сбросьте фильтры."
        if not rows:
            message = "Нажмите «Добавить задание», чтобы начать."
        empty.config(text=message)
        empty.place(relx=0.5, rely=0.55, anchor="center")
    selection_changed()


def choose_view(name="Все задания", day=None):
    global view, day_filter
    view, day_filter = name, day
    search.delete(0, "end")
    subject_filter.current(0)
    level_filter.current(0)
    refresh()


def move_week(offset):
    global monday
    if offset == 0:
        monday = date.today() - timedelta(days=date.today().weekday())
    else:
        monday += timedelta(weeks=offset)
    if day_filter:
        choose_view()
    else:
        refresh()


def selected():
    ids = table.selection()
    if ids:
        return records.get(int(ids[0]))
    return None


def selection_changed(event=None):
    row = selected()
    for widget in actions:
        widget.config(state="normal" if row else "disabled")
    finish.config(text="Вернуть в работу" if row and row["done"] else "Выполнить")
    if row and row["done"]:
        postpone.config(state="disabled")


def editor(row=None):
    box = popup("Изменить задание" if row else "Новое задание")
    label(box, "Название").pack(anchor="w", pady=(8, 4))
    title = ttk.Entry(box, width=48)
    title.pack(fill="x")

    label(box, "Предмет (можно ввести новый)", color=MUTED).pack(anchor="w", pady=(12, 4))
    names = db.execute("SELECT name FROM subjects ORDER BY name").fetchall()
    subject = ttk.Combobox(box, values=[r["name"] for r in names])
    subject.pack(fill="x")

    line = tk.Frame(box, bg=WHITE)
    line.pack(fill="x", pady=12)
    label(line, "Срок (ДД.ММ.ГГГГ)").grid(row=0, column=0, sticky="w")
    label(line, "Приоритет").grid(row=0, column=1, sticky="w")
    due = ttk.Entry(line, width=21)
    due.grid(row=1, column=0, padx=(0, 18), pady=4)
    level = ttk.Combobox(line, values=LEVELS, state="readonly", width=18)
    level.grid(row=1, column=1)

    label(box, "Заметка", color=MUTED).pack(anchor="w", pady=(0, 4))
    note = tk.Text(box, width=46, height=4, wrap="word", font=FONT,
                   bg=BG, fg=INK, bd=0, padx=9, pady=8, undo=True)
    note.pack(fill="x")

    task_id = None
    if row is None:
        initial_day = day_filter or date.today()
        due.insert(0, initial_day.strftime("%d.%m.%Y"))
        level.current(1)
        if subject_filter.current() > 0:
            subject.set(subject_filter.get())
    else:
        task_id = row["id"]
        title.insert(0, row["title"])
        subject.set(row["subject"])
        due.insert(0, date.fromisoformat(row["due"]).strftime("%d.%m.%Y"))
        level.current(row["priority"] - 1)
        note.insert("1.0", row["note"])

    def submit(event=None):
        try:
            number = save_task(title.get(), subject.get(), due.get(), level.current() + 1,
                               note.get("1.0", "end-1c"), task_id)
        except (ValueError, sqlite3.Error) as error:
            messagebox.showwarning("Не удалось сохранить", str(error), parent=box)
            return
        box.destroy()
        choose_view()
        table.selection_set(str(number))
        table.see(str(number))

    controls = tk.Frame(box, bg=WHITE)
    controls.pack(fill="x", pady=(16, 0))
    button(controls, "Сохранить", submit, BLUE, WHITE).pack(side="right")
    button(controls, "Отмена", box.destroy, BG).pack(side="right", padx=10)
    box.bind("<Control-Return>", submit)
    title.focus_set()
    center(box)


def edit_selected(event=None):
    row = selected()
    if row and (event is None or table.identify_row(event.y)):
        editor(row)


def change(action):
    row = selected()
    if row is None:
        return
    number = row["id"]
    with db:
        if action == "done":
            db.execute("UPDATE tasks SET done=1-done WHERE id=?", (number,))
        elif action == "later":
            day = max(date.today(), date.fromisoformat(row["due"])) + timedelta(days=1)
            if day.year > 9998:
                messagebox.showwarning("Срок", "Выберите более раннюю дату.")
                return
            db.execute("UPDATE tasks SET due=? WHERE id=?", (day.isoformat(), number))
        elif action == "delete":
            if not messagebox.askyesno("Удалить задание?", row["title"]):
                return
            db.execute("DELETE FROM tasks WHERE id=?", (number,))
    refresh()


def report():
    rows = db.execute("""
        SELECT subjects.name, COUNT(*) AS total, SUM(done) AS ready,
               SUM(CASE WHEN done=0 AND due < ? THEN 1 ELSE 0 END) AS late
        FROM tasks JOIN subjects ON tasks.subject_id = subjects.id
        GROUP BY subjects.id ORDER BY total DESC, subjects.name
    """, (date.today().isoformat(),)).fetchall()

    box = popup("Отчёт по предметам")
    label(box, "В отчёт входят все задания", color=MUTED).pack(anchor="w")
    area = tk.Frame(box, bg=WHITE)
    area.pack(fill="both", pady=16)
    columns = ("Предмет", "Всего", "Готово", "Просрочено", "Прогресс")
    grid = ttk.Treeview(area, show="headings", columns=columns, height=7)
    for name, width in zip(columns, [225, 75, 85, 125, 100]):
        grid.heading(name, text=name)
        grid.column(name, width=width, anchor="center")
    scroll = ttk.Scrollbar(area, command=grid.yview)
    grid.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    grid.pack(side="left")
    for row in rows:
        percent = round(row["ready"] * 100 / row["total"])
        grid.insert("", "end", values=(row["name"], row["total"], row["ready"],
                                       row["late"], f"{percent}%"))
    if not rows:
        label(box, "Пока нет заданий для отчёта.", color=MUTED).pack(side="left")
    button(box, "Закрыть", box.destroy, BLUE, WHITE).pack(side="right")
    center(box)


def backup():
    name = filedialog.asksaveasfilename(title="Копия базы", defaultextension=".db",
                                        initialfile=f"study_{date.today()}.db",
                                        filetypes=[("База SQLite", "*.db")])
    if not name:
        return
    if Path(name).resolve() == path.resolve() or Path(name).suffix.lower() != ".db":
        messagebox.showwarning("Копия базы", "Выберите другое имя с расширением .db.")
        return
    try:
        copy = sqlite3.connect(name)
        try:
            db.backup(copy)
        finally:
            copy.close()
    except sqlite3.Error as error:
        messagebox.showerror("Ошибка копирования", str(error))
        return
    messagebox.showinfo("Копия готова", f"Файл сохранён\n{name}")


seconds = 25 * 60
timer_job = None


def tick():
    global seconds, timer_job
    seconds -= 1
    minutes, rest = divmod(seconds, 60)
    clock.config(text=f"{minutes:02d}:{rest:02d}")
    if seconds == 0:
        reset_timer()
        messagebox.showinfo("Таймер занятий", "25 минут прошли. Пора сделать перерыв!")
    else:
        timer_job = root.after(1000, tick)


def pause_start():
    global timer_job
    if timer_job is None:
        timer_job = root.after(1000, tick)
        start.config(text="Пауза")
    else:
        root.after_cancel(timer_job)
        timer_job = None
        start.config(text="Дальше")


def reset_timer():
    global seconds, timer_job
    if timer_job is not None:
        root.after_cancel(timer_job)
    timer_job = None
    seconds = 25 * 60
    clock.config(text="25:00")
    start.config(text="Старт")


if DEMO:
    load_demo()

root = tk.Tk()
root.title("Учебный планировщик" + ("  |  ДЕМО" if DEMO else ""))
root.configure(bg=BG)
root.geometry(f"{min(1130, root.winfo_screenwidth()-40)}x{min(720, root.winfo_screenheight()-95)}")
root.minsize(940, 600)
root.option_add("*Font", FONT)
root.option_add("*TCombobox*Listbox.font", FONT)

style = ttk.Style()
style.theme_use("clam")
style.configure(".", font=FONT, bordercolor="#D9E1EF", lightcolor=WHITE, darkcolor=WHITE)
style.configure("Vertical.TScrollbar", background="#CFDAEB", troughcolor="#F1F4FA",
                borderwidth=0, arrowsize=12, arrowcolor=MUTED)
style.configure("TEntry", padding=8, fieldbackground=WHITE, bordercolor="#D6DFEE")
style.configure("TCombobox", padding=7, arrowsize=13, bordercolor="#D6DFEE")
style.map("TCombobox", fieldbackground=[("readonly", WHITE)],
          selectbackground=[("readonly", WHITE)], selectforeground=[("readonly", INK)])
style.configure("Treeview", font=FONT, rowheight=39, background=WHITE,
                fieldbackground=WHITE, foreground=INK, borderwidth=0)
style.configure("Treeview.Heading", font=("Segoe UI", -13, "bold"), padding=9,
                background="#E5EBF6", foreground=MUTED, relief="flat")
style.map("Treeview", background=[("selected", "#DCE6FF")],
          foreground=[("selected", "#173A9D")])

sidebar = tk.Frame(root, bg=PANEL, width=208)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

label(sidebar, "Учебный\nпланировщик", ("Segoe UI", -20, "bold")).pack(pady=18)

menu = {}
for name in ["Все задания", "В работе", "Сегодня", "Просрочено", "Выполнено"]:
    item = button(sidebar, name, lambda n=name: choose_view(n), PANEL, INK)
    item.config(anchor="w")
    item.pack(fill="x", padx=12, pady=1)
    menu[name] = item

tk.Frame(sidebar, bg="#B8C6D4", height=1).pack(fill="x", padx=22, pady=12)
for text, action in [("Отчёт по предметам", report), ("Копия базы", backup)]:
    tool = button(sidebar, text, action, PANEL, INK)
    tool.config(anchor="w", font=FONT)
    tool.pack(fill="x", padx=12)

focus = tk.Frame(sidebar, bg="#F4F7FA", padx=12, pady=12)
focus.pack(side="bottom", fill="x", padx=14, pady=17)
label(focus, "Таймер занятий", FONT, MUTED).pack()
clock = label(focus, "25:00", ("Segoe UI", -27, "bold"), INK)
clock.pack(pady=(1, 9))
start = button(focus, "Старт", pause_start, BLUE, WHITE)
start.config(padx=9, pady=6)
start.pack(side="left", fill="x", expand=True)
reset = button(focus, "Сброс", reset_timer, "#F4F7FA", INK)
reset.config(padx=7, pady=6)
reset.pack(side="right")

main = tk.Frame(root, bg=BG, padx=20, pady=18)
main.pack(side="left", fill="both", expand=True)
top = tk.Frame(main, bg=BG)
top.pack(fill="x")
heading = label(top, "", ("Segoe UI", -23, "bold"))
heading.pack(side="left")
if DEMO:
    label(top, "Демо", ("Segoe UI", -12, "bold"), BLUE).pack(side="left", padx=12)
new = button(top, "Добавить задание", editor, BLUE, WHITE)
new.pack(side="right")

week_line = tk.Frame(main, bg=BG)
week_line.pack(fill="x", pady=(10, 7))
week_title = label(week_line, "", BOLD)
week_title.pack(side="left")

for text, offset in [("›", 1), ("Эта неделя", 0), ("‹", -1)]:
    arrow = button(week_line, text, lambda n=offset: move_week(n), BG, BLUE)
    arrow.config(pady=3, padx=9)
    arrow.pack(side="right")

week = tk.Frame(main, bg=BG)
week.pack(fill="x")
days = []
for i in range(7):
    week.columnconfigure(i, weight=1, uniform="day")
    day_btn = button(week, "", lambda n=i: choose_view(day=monday + timedelta(days=n)))
    day_btn.config(font=("Segoe UI", -13, "bold"), padx=1, pady=11)
    day_btn.grid(row=0, column=i, padx=3, sticky="ew")
    days.append(day_btn)

filters = tk.Frame(main, bg=BG)
filters.pack(fill="x", pady=(17, 12))
label(filters, "Поиск", BOLD, MUTED).pack(side="left", padx=(0, 8))
search = ttk.Entry(filters, width=12)
search.pack(side="left", fill="x", expand=True)
query_var = tk.StringVar()
search.config(textvariable=query_var)
query_var.trace_add("write", lambda *args: refresh())
subject_filter = ttk.Combobox(filters, width=17, state="readonly", values=["Все предметы"])
level_filter = ttk.Combobox(filters, width=15, state="readonly", values=["Приоритет"] + LEVELS)
for combo in [subject_filter, level_filter]:
    combo.current(0)
    combo.pack(side="left", padx=(8, 0))
    combo.bind("<<ComboboxSelected>>", refresh)
button(filters, "Сбросить", choose_view, BG, BLUE).pack(side="left")

footer = tk.Frame(main, bg=BG)
footer.pack(side="bottom", fill="x", pady=(12, 0))
finish = button(footer, "Выполнить", lambda: change("done"), "#D2F2E9", GREEN)
finish.pack(side="left")
edit = button(footer, "Изменить", edit_selected)
edit.pack(side="left", padx=8)
postpone = button(footer, "+1 день", lambda: change("later"))
postpone.pack(side="left")
remove = button(footer, "Удалить", lambda: change("delete"), "#FDE6E9", RED)
remove.pack(side="right")
actions = [finish, edit, postpone, remove]
summary = label(footer, "", FONT, MUTED)
summary.pack(side="right", padx=14)

area = tk.Frame(main, bg=WHITE)
area.pack(fill="both", expand=True)
columns = ["Задание", "Предмет", "Срок", "Приоритет", "Статус"]
table = ttk.Treeview(area, show="headings", columns=columns, selectmode="browse")
for name, width in zip(columns, [237, 141, 103, 105, 117]):
    align = "w" if name in ("Задание", "Предмет") else "center"
    table.heading(name, text=name, anchor=align)
    table.column(name, width=width, minwidth=min(width, 120), anchor=align,
                 stretch=name in ("Задание", "Предмет"))
table.tag_configure("Просрочено", background="#FFF0F0", foreground=RED)
table.tag_configure("Сегодня", background="#FFFAED", foreground="#91540B")
table.tag_configure("Выполнено", background="#EFF8F3", foreground=GREEN)

scroll = ttk.Scrollbar(area, orient="vertical", command=table.yview)
table.configure(yscrollcommand=scroll.set)
scroll.pack(side="right", fill="y")
table.pack(side="left", fill="both", expand=True)
empty = label(area, "", FONT, MUTED)
table.bind("<<TreeviewSelect>>", selection_changed)
table.bind("<Double-1>", edit_selected)
root.bind("<Control-n>", lambda event: editor())
root.bind("<Control-f>", lambda event: search.focus_set())


def check_date(previous):
    today = date.today()
    if previous != today:
        refresh()
    root.after(30000, check_date, today)


refresh()
check_date(date.today())
root.mainloop()
db.close()
