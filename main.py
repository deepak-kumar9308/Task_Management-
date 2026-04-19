import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import heapq
from datetime import datetime, timedelta
import db
import json

# ==========================================
#  DSA LOGIC SECTION
# ==========================================

class TaskHeap:
    """
    Priority Queue using a Min-Heap.
    Tasks are sorted by:
    1. Priority (1: High, 2: Medium, 3: Low)
    2. Deadline (earliest first)
    """
    def __init__(self):
        self.heap = []
        self.priority_map = {"High": 1, "Medium": 2, "Low": 3}

    def push(self, task):
        # Format: (priority_val, deadline_str, task_id, task_data)
        p_val = self.priority_map.get(task['priority'], 3)
        deadline = task['deadline'] if task['deadline'] else "9999-12-31"
        heapq.heappush(self.heap, (p_val, deadline, task['id'], task))

    def pop_all(self):
        sorted_tasks = []
        # We work on a copy to keep the heap intact if needed, 
        # but usually we just rebuild it on refresh.
        temp_heap = list(self.heap)
        while temp_heap:
            _, _, _, task = heapq.heappop(temp_heap)
            sorted_tasks.append(task)
        return sorted_tasks

class TaskGraph:
    """
    Graph representation for Task Dependencies (Directed Acyclic Graph).
    """
    def __init__(self, tasks):
        self.adj = {} # task_id -> list of task_ids it depends on
        self.nodes = {t['id']: t for t in tasks}
        
    def add_dependency(self, task_id, depends_on_id):
        if task_id not in self.adj: self.adj[task_id] = []
        self.adj[task_id].append(depends_on_id)

    def has_cycle(self, start_node, visited=None, stack=None):
        if visited is None: visited = set()
        if stack is None: stack = set()
        
        visited.add(start_node)
        stack.add(start_node)
        
        for neighbor in self.adj.get(start_node, []):
            if neighbor not in visited:
                if self.has_cycle(neighbor, visited, stack):
                    return True
            elif neighbor in stack:
                return True
        
        stack.remove(start_node)
        return False

    def topological_sort(self):
        """Returns task IDs in order of dependency execution."""
        visited = set()
        result = []
        
        def dfs(node):
            if node in visited: return
            visited.add(node)
            for neighbor in self.adj.get(node, []):
                dfs(neighbor)
            result.append(node)
            
        for node in self.nodes:
            dfs(node)
        return result

class ActionHistory:
    """
    Undo/Redo System using two Stacks.
    """
    def __init__(self):
        self.undo_stack = []
        self.redo_stack = []

    def log_action(self, action_type, data):
        # action format: {"type": "delete/update", "old_state": {..}, "new_state": {..}}
        self.undo_stack.append({"type": action_type, "data": data})
        self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack: return None
        action = self.undo_stack.pop()
        self.redo_stack.append(action)
        return action

    def redo(self):
        if not self.redo_stack: return None
        action = self.redo_stack.pop()
        self.undo_stack.append(action)
        return action

# ==========================================
#  UI & MAIN APP SECTION
# ==========================================

class TaskSchedulerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Antigravity Task Scheduler Pro")
        self.root.geometry("1100x750")
        self.center_window()
        self.root.configure(bg="#f0f2f5")
        
        db.init_db()
        self.history = ActionHistory()
        
        self.setup_styles()
        self.create_widgets()
        self.refresh_data()
        self.start_reminder_check()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        
        # Colors
        self.colors = {
            "primary": "#4a90e2",
            "secondary": "#2c3e50",
            "success": "#27ae60",
            "danger": "#e74c3c",
            "warning": "#f39c12",
            "bg": "#f0f2f5",
            "card": "#ffffff"
        }
        
        style.configure("TFrame", background=self.colors["bg"])
        style.configure("Card.TFrame", background=self.colors["card"], relief="flat")
        
        style.configure("Header.TLabel", font=("Segoe UI", 18, "bold"), foreground=self.colors["secondary"], background=self.colors["bg"])
        style.configure("SubHeader.TLabel", font=("Segoe UI", 12, "bold"), foreground=self.colors["secondary"], background=self.colors["card"])
        style.configure("Stat.TLabel", font=("Segoe UI", 14, "bold"), foreground=self.colors["primary"], background=self.colors["card"])
        
        style.configure("Action.TButton", font=("Segoe UI", 10, "bold"), padding=10)
        style.map("Action.TButton", background=[("active", self.colors["primary"])])
        
        # Treeview Style
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=30)
        style.configure("Treeview.Heading", font=("Segoe UI", 11, "bold"))

    def center_window(self):
        self.root.update_idletasks()
        width = 1100
        height = 750
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')

    def create_widgets(self):
        # Main Container
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill="both", expand=True)
        
        # HEADER
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill="x", pady=(0, 20))
        ttk.Label(header_frame, text="🚀 Smart Task Scheduler", style="Header.TLabel").pack(side="left")
        
        # Buttons Bar
        btn_bar = ttk.Frame(header_frame)
        btn_bar.pack(side="right")
        ttk.Button(btn_bar, text="Undo", command=self.handle_undo).pack(side="left", padx=5)
        ttk.Button(btn_bar, text="Redo", command=self.handle_redo).pack(side="left", padx=5)
        ttk.Button(btn_bar, text="Seed Data", command=self.seed_sample_data).pack(side="left", padx=5)

        # Content Split: Left (Form) | Right (List & Stats)
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill="both", expand=True)
        
        # --- LEFT PANEL: ADD TASK FORM ---
        left_panel = ttk.Frame(content_frame, width=300)
        left_panel.pack(side="left", fill="y", padx=(0, 20))
        
        form_card = ttk.Frame(left_panel, style="Card.TFrame", padding=20)
        form_card.pack(fill="both", expand=True)
        
        ttk.Label(form_card, text="New Task", style="SubHeader.TLabel").pack(anchor="w", pady=(0, 15))
        
        ttk.Label(form_card, text="Title:", background="white").pack(anchor="w")
        self.entry_title = ttk.Entry(form_card, width=30)
        self.entry_title.pack(fill="x", pady=(0, 10))
        
        ttk.Label(form_card, text="Description:", background="white").pack(anchor="w")
        self.text_desc = tk.Text(form_card, height=4, width=30, font=("Segoe UI", 10))
        self.text_desc.pack(fill="x", pady=(0, 10))
        
        ttk.Label(form_card, text="Priority:", background="white").pack(anchor="w")
        self.combo_priority = ttk.Combobox(form_card, values=["High", "Medium", "Low"], state="readonly")
        self.combo_priority.set("Medium")
        self.combo_priority.pack(fill="x", pady=(0, 10))
        
        ttk.Label(form_card, text="Deadline (YYYY-MM-DD HH:MM):", background="white").pack(anchor="w")
        self.entry_deadline = ttk.Entry(form_card, width=30)
        self.entry_deadline.insert(0, (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d %H:%M"))
        self.entry_deadline.pack(fill="x", pady=(0, 10))
        
        ttk.Label(form_card, text="Depends On (ID):", background="white").pack(anchor="w")
        self.entry_dep = ttk.Entry(form_card, width=30)
        self.entry_dep.pack(fill="x", pady=(0, 20))
        
        ttk.Button(form_card, text="Add Task", style="Action.TButton", command=self.add_task).pack(fill="x")

        # --- RIGHT PANEL: LIST & ANALYTICS ---
        right_panel = ttk.Frame(content_frame)
        right_panel.pack(side="right", fill="both", expand=True)
        
        # Analytics Bar
        stats_frame = ttk.Frame(right_panel, style="Card.TFrame", padding=15)
        stats_frame.pack(fill="x", pady=(0, 20))
        
        self.lbl_total = ttk.Label(stats_frame, text="Total: 0", style="Stat.TLabel")
        self.lbl_total.pack(side="left", padx=20)
        
        self.lbl_pending = ttk.Label(stats_frame, text="Pending: 0", style="Stat.TLabel", foreground=self.colors["warning"])
        self.lbl_pending.pack(side="left", padx=20)
        
        self.lbl_completed = ttk.Label(stats_frame, text="Done: 0", style="Stat.TLabel", foreground=self.colors["success"])
        self.lbl_completed.pack(side="left", padx=20)
        
        # Search Bar
        search_frame = ttk.Frame(right_panel)
        search_frame.pack(fill="x", pady=(0, 10))
        ttk.Label(search_frame, text="🔍 Search: ").pack(side="left")
        self.entry_search = ttk.Entry(search_frame)
        self.entry_search.pack(side="left", fill="x", expand=True, padx=5)
        self.entry_search.bind("<KeyRelease>", lambda e: self.refresh_ui())
        
        # Task Table (Treeview)
        table_frame = ttk.Frame(right_panel, style="Card.TFrame")
        table_frame.pack(fill="both", expand=True)
        
        columns = ("id", "title", "priority", "deadline", "status", "deps")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        
        self.tree.heading("id", text="ID")
        self.tree.heading("title", text="Title")
        self.tree.heading("priority", text="Priority")
        self.tree.heading("deadline", text="Deadline")
        self.tree.heading("status", text="Status")
        self.tree.heading("deps", text="Depends On")
        
        self.tree.column("id", width=40)
        self.tree.column("title", width=200)
        self.tree.column("priority", width=80)
        self.tree.column("deadline", width=150)
        self.tree.column("status", width=100)
        self.tree.column("deps", width=80)
        
        self.tree.pack(fill="both", expand=True, side="left")
        
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        
        # Context Menu
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Mark as Completed", command=self.mark_completed)
        self.menu.add_command(label="Delete Task", command=self.delete_task)
        self.tree.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.menu.post(event.x_root, event.y_root)

    def refresh_data(self):
        """Syncs DB data with internal DSA structures and refreshes UI."""
        self.raw_tasks = db.get_all_tasks()
        self.deps_map = db.get_dependencies_map()
        
        # Update Heap
        self.heap = TaskHeap()
        for task in self.raw_tasks:
            if task['status'] == 'Pending':
                self.heap.push(task)
        
        # Update Graph for cycle checks later
        self.graph = TaskGraph(self.raw_tasks)
        for tid, d_list in self.deps_map.items():
            for did in d_list:
                self.graph.add_dependency(tid, did)
                
        self.refresh_ui()

    def refresh_ui(self):
        # Clear tree
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        search_query = self.entry_search.get().lower()
        
        # In-memory sorting and filtering
        # We use the heap to get the 'Smart Order' for pending tasks
        sorted_pending = self.heap.pop_all()
        completed = [t for t in self.raw_tasks if t['status'] == 'Completed']
        
        display_list = sorted_pending + completed
        
        total = len(self.raw_tasks)
        pending_count = 0
        done_count = 0
        
        for t in display_list:
            if search_query and search_query not in t['title'].lower():
                continue
                
            status = t['status']
            if status == 'Pending': pending_count += 1
            else: done_count += 1
            
            # Format depends on
            deps = self.deps_map.get(t['id'], [])
            deps_str = ", ".join(map(str, deps)) if deps else "-"
            
            # Check Deadline for coloring
            tag = ""
            if status == 'Pending' and t['deadline']:
                try:
                    dl = datetime.strptime(t['deadline'], "%Y-%m-%d %H:%M")
                    if dl < datetime.now():
                        tag = "overdue"
                except: pass
            if status == 'Completed':
                tag = "completed"
                
            self.tree.insert("", "end", values=(t['id'], t['title'], t['priority'], t['deadline'], status, deps_str), tags=(tag,))

        self.tree.tag_configure("overdue", foreground="white", background=self.colors["danger"])
        self.tree.tag_configure("completed", foreground="white", background=self.colors["success"])
        
        self.lbl_total.config(text=f"Total: {total}")
        self.lbl_pending.config(text=f"Pending: {pending_count}")
        self.lbl_completed.config(text=f"Done: {done_count}")

    def add_task(self):
        try:
            title = self.entry_title.get()
            desc = self.text_desc.get("1.0", "end-1c")
            priority = self.combo_priority.get()
            deadline = self.entry_deadline.get()
            dep_id_str = self.entry_dep.get()
            
            if not title:
                messagebox.showwarning("Input Error", "Title is mandatory!")
                return
                
            # Validation for deadline
            try:
                if deadline: datetime.strptime(deadline, "%Y-%m-%d %H:%M")
            except Exception as e:
                messagebox.showerror("Format Error", f"Use YYYY-MM-DD HH:MM for deadline\nError: {e}")
                return

            # DB Add
            new_id = db.add_task(title, desc, priority, deadline)
            print(f"Added task ID: {new_id}")
            
            # CRITICAL: We MUST refresh raw_tasks so the dependency logic knows this ID exists
            self.raw_tasks = db.get_all_tasks()

            # Handle Dependency
            if dep_id_str:
                try:
                    dep_id = int(dep_id_str)
                    # Check if dep exists in the newly updated tasks list
                    if not any(t['id'] == dep_id for t in self.raw_tasks):
                        messagebox.showerror("Error", f"Dependency Task ID {dep_id} not found.")
                    else:
                        # Circular Dependency Check
                        temp_graph = TaskGraph(self.raw_tasks)
                        # Rebuild current state and check
                        curr_deps = db.get_dependencies_map()
                        for tid, d_list in curr_deps.items():
                            for did in d_list: temp_graph.add_dependency(tid, did)
                            
                        temp_graph.add_dependency(new_id, dep_id)
                        if temp_graph.has_cycle(new_id):
                            messagebox.showerror("Circular Dependency", "Circular dependency detected! Action blocked.")
                        else:
                            db.add_dependency(new_id, dep_id)
                except ValueError:
                    messagebox.showwarning("Dependency Error", "Dependency ID must be a number.")

            self.entry_title.delete(0, "end")
            self.text_desc.delete("1.0", "end")
            self.entry_dep.delete(0, "end")
            
            self.history.log_action("add", {"id": new_id})
            self.refresh_data()
        except Exception as e:
            print(f"Logic Error in add_task: {e}")
            messagebox.showerror("App Error", f"Something went wrong while adding task:\n{e}")
            self.refresh_data()

    def mark_completed(self):
        try:
            selected = self.tree.selection()
            if not selected: return
            
            item = self.tree.item(selected[0])
            task_id = item['values'][0]
            
            # Logical check: are dependencies done?
            deps = self.deps_map.get(task_id, [])
            for did in deps:
                dep_task = next((t for t in self.raw_tasks if t['id'] == did), None)
                if dep_task and dep_task['status'] == 'Pending':
                    messagebox.showwarning("Missing Dependency", f"Cannot complete! Depends on Task #{did} which is pending.")
                    return

            db.update_task_status(task_id, 'Completed')
            self.history.log_action("status", {"id": task_id, "old": "Pending", "new": "Completed"})
            self.refresh_data()
        except Exception as e:
            messagebox.showerror("App Error", f"Failed to update status: {e}")

    def delete_task(self):
        selected = self.tree.selection()
        if not selected: return
        
        item = self.tree.item(selected[0])
        task_id = item['values'][0]
        
        # Store for undo
        task_to_del = next(t for t in self.raw_tasks if t['id'] == task_id)
        
        db.delete_task(task_id)
        self.history.log_action("delete", task_to_del)
        self.refresh_data()

    def handle_undo(self):
        action = self.history.undo()
        if not action:
            messagebox.showinfo("Undo", "Nothing to undo!")
            return
            
        data = action['data']
        if action['type'] == "delete":
            db.add_task(data['title'], data['description'], data['priority'], data['deadline'])
        elif action['type'] == "status":
            db.update_task_status(data['id'], data['old'])
        
        self.refresh_data()

    def handle_redo(self):
        action = self.history.redo()
        if not action:
            messagebox.showinfo("Redo", "Nothing to redo!")
            return
            
        data = action['data']
        if action['type'] == "delete":
            db.delete_task(data['id'])
        elif action['type'] == "status":
            db.update_task_status(data['id'], data['new'])
            
        self.refresh_data()

    def seed_sample_data(self):
        db.clear_db()
        id1 = db.add_task("Final Project Submission", "Submit DAA project files", "High", (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M"))
        id2 = db.add_task("Research Algorithms", "Read about Heaps and Graphs", "Medium", (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d %H:%M"))
        id3 = db.add_task("Design UI", "Sketch layout for app", "Low", (datetime.now() - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M"))
        id4 = db.add_task("Buy Coffee", "Need caffeine for coding", "High", (datetime.now() + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M"))
        
        db.add_dependency(id1, id2) # Submission depends on Research
        
        self.refresh_data()
        messagebox.showinfo("Success", "Sample data loaded!")

    def start_reminder_check(self):
        """Background loop to check for near deadlines (Reminders)."""
        now = datetime.now()
        for t in self.raw_tasks:
            if t['status'] == 'Pending' and t['deadline']:
                try:
                    dl = datetime.strptime(t['deadline'], "%Y-%m-%d %H:%M")
                    diff = dl - now
                    # If within 15 minutes and not already alerted (simplified)
                    if 0 < diff.total_seconds() < 900: 
                         # We could use a set to track shown alerts, but for simplicity:
                         pass 
                except: pass
        
        # Check every 60 seconds
        self.root.after(60000, self.start_reminder_check)

if __name__ == "__main__":
    root = tk.Tk()
    app = TaskSchedulerApp(root)
    root.mainloop()
