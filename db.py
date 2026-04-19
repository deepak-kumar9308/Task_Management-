import sqlite3
import os

DB_NAME = "tasks_db.sqlite"

def get_connection():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create tasks table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        priority TEXT NOT NULL,
        deadline TEXT,
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Create dependencies table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dependencies (
        task_id INTEGER,
        depends_on_id INTEGER,
        PRIMARY KEY (task_id, depends_on_id),
        FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
        FOREIGN KEY (depends_on_id) REFERENCES tasks(id) ON DELETE CASCADE
    )
    """)
    
    conn.commit()
    conn.close()

def add_task(title, description, priority, deadline):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO tasks (title, description, priority, deadline)
        VALUES (?, ?, ?, ?)
    """, (title, description, priority, deadline))
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id

def get_all_tasks():
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks ORDER BY created_at DESC")
    tasks = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tasks

def update_task_status(task_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    conn.commit()
    conn.close()

def delete_task(task_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    cursor.execute("DELETE FROM dependencies WHERE task_id = ? OR depends_on_id = ?", (task_id, task_id))
    conn.commit()
    conn.close()

def add_dependency(task_id, depends_on_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO dependencies (task_id, depends_on_id) VALUES (?, ?)", (task_id, depends_on_id))
        conn.commit()
    except sqlite3.IntegrityError:
        pass # Already exists
    conn.close()

def get_dependencies_map():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT task_id, depends_on_id FROM dependencies")
    deps = cursor.fetchall()
    conn.close()
    
    adj = {}
    for tid, did in deps:
        if tid not in adj: adj[tid] = []
        adj[tid].append(did)
    return adj

def clear_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS dependencies")
    cursor.execute("DROP TABLE IF EXISTS tasks")
    conn.commit()
    conn.close()
    init_db()
