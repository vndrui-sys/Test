import json
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk, simpledialog

DATA_FILE = Path.home() / ".task_scheduler_data.json"


def generate_time_options():
    options = []
    for minute in range(0, 24 * 60, 5):
        h = minute // 60
        m = minute % 60
        options.append(f"{h:02d}:{m:02d}")
    return options


TIME_OPTIONS = generate_time_options()


@dataclass
class TaskRef:
    task_id: str
    title: str
    is_subtask: bool


class TaskSchedulerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("个人任务日程管理（Windows 版）")
        self.root.geometry("1200x760")

        self.state = {
            "tasks": [],
            "schedule_fragments": []
        }

        self.node_to_task_id = {}
        self.task_id_to_node = {}
        self.all_task_refs = []

        self.load_state()
        self.build_ui()
        self.refresh_all()

    def build_ui(self):
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        notebook = ttk.Notebook(main)
        notebook.pack(fill=tk.BOTH, expand=True)

        self.task_tab = ttk.Frame(notebook)
        self.schedule_tab = ttk.Frame(notebook)
        notebook.add(self.task_tab, text="任务管理")
        notebook.add(self.schedule_tab, text="日程管理")

        self.build_task_tab()
        self.build_schedule_tab()

    def build_task_tab(self):
        top = ttk.Frame(self.task_tab, padding=8)
        top.pack(fill=tk.X)

        ttk.Label(top, text="大任务名称").grid(row=0, column=0, sticky="w")
        self.root_title_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.root_title_var, width=26).grid(row=1, column=0, padx=(0, 10))

        ttk.Label(top, text="DDL 类型").grid(row=0, column=1, sticky="w")
        self.root_ddl_type_var = tk.StringVar(value="date")
        ddl_type = ttk.Combobox(top, textvariable=self.root_ddl_type_var, state="readonly", width=12)
        ddl_type["values"] = ["date", "long-term"]
        ddl_type.grid(row=1, column=1, padx=(0, 10))

        ttk.Label(top, text="DDL 日期(YYYY-MM-DD)").grid(row=0, column=2, sticky="w")
        self.root_ddl_date_var = tk.StringVar(value=str(date.today()))
        ttk.Entry(top, textvariable=self.root_ddl_date_var, width=16).grid(row=1, column=2, padx=(0, 10))

        ttk.Button(top, text="新建大任务", command=self.create_root_task).grid(row=1, column=3)

        body = ttk.Frame(self.task_tab, padding=8)
        body.pack(fill=tk.BOTH, expand=True)

        self.task_tree = ttk.Treeview(body, columns=("ddl",), show="tree headings")
        self.task_tree.heading("#0", text="任务")
        self.task_tree.heading("ddl", text="DDL")
        self.task_tree.column("#0", width=420)
        self.task_tree.column("ddl", width=240)
        self.task_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.task_tree.bind("<<TreeviewSelect>>", self.on_task_select)

        right = ttk.Frame(body, padding=(10, 0, 0, 0))
        right.pack(side=tk.LEFT, fill=tk.Y)

        self.task_detail_var = tk.StringVar(value="请选择任务")
        ttk.Label(right, textvariable=self.task_detail_var, wraplength=360, justify=tk.LEFT).pack(anchor="w", pady=(0, 8))

        ttk.Button(right, text="添加子任务", command=self.add_subtask).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="重命名任务", command=self.rename_task).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="设置/修改 DDL", command=self.update_task_ddl).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="删除任务", command=self.delete_task).pack(fill=tk.X, pady=4)

        ttk.Separator(right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Label(right, text="规则说明：\n1) 大任务必须有 DDL\n2) 子任务可无 DDL\n3) 子任务允许重复排期", justify=tk.LEFT).pack(anchor="w")

    def build_schedule_tab(self):
        frame = ttk.Frame(self.schedule_tab, padding=8)
        frame.pack(fill=tk.BOTH, expand=True)

        top = ttk.Frame(frame)
        top.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top, text="日期 (YYYY-MM-DD)").grid(row=0, column=0, sticky="w")
        self.schedule_date_var = tk.StringVar(value=str(date.today()))
        ttk.Entry(top, textvariable=self.schedule_date_var, width=16).grid(row=1, column=0, padx=(0, 8))
        ttk.Button(top, text="刷新", command=self.refresh_schedule_fragments).grid(row=1, column=1, padx=(0, 16))

        ttk.Label(top, text="任务").grid(row=0, column=2, sticky="w")
        self.schedule_task_var = tk.StringVar()
        self.task_combo = ttk.Combobox(top, textvariable=self.schedule_task_var, width=40, state="readonly")
        self.task_combo.grid(row=1, column=2, padx=(0, 8))

        ttk.Label(top, text="开始").grid(row=0, column=3, sticky="w")
        self.start_time_var = tk.StringVar(value="09:00")
        self.start_combo = ttk.Combobox(top, textvariable=self.start_time_var, values=TIME_OPTIONS, width=8, state="readonly")
        self.start_combo.grid(row=1, column=3, padx=(0, 8))

        ttk.Label(top, text="结束").grid(row=0, column=4, sticky="w")
        self.end_time_var = tk.StringVar(value="10:00")
        self.end_combo = ttk.Combobox(top, textvariable=self.end_time_var, values=TIME_OPTIONS, width=8, state="readonly")
        self.end_combo.grid(row=1, column=4, padx=(0, 8))

        ttk.Button(top, text="添加到日程", command=self.add_fragment).grid(row=1, column=5)

        middle = ttk.Frame(frame)
        middle.pack(fill=tk.BOTH, expand=True)

        self.fragment_tree = ttk.Treeview(middle, columns=("task", "time", "date"), show="headings")
        self.fragment_tree.heading("task", text="任务")
        self.fragment_tree.heading("time", text="时间段")
        self.fragment_tree.heading("date", text="日期")
        self.fragment_tree.column("task", width=420)
        self.fragment_tree.column("time", width=180)
        self.fragment_tree.column("date", width=120)
        self.fragment_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right = ttk.Frame(middle, padding=(10, 0, 0, 0))
        right.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(right, text="时长调整（最小 5 分钟）").pack(anchor="w")
        ttk.Button(right, text="开始 -5 分钟", command=lambda: self.adjust_fragment("start", -5)).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="开始 +5 分钟", command=lambda: self.adjust_fragment("start", 5)).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="结束 -5 分钟", command=lambda: self.adjust_fragment("end", -5)).pack(fill=tk.X, pady=4)
        ttk.Button(right, text="结束 +5 分钟", command=lambda: self.adjust_fragment("end", 5)).pack(fill=tk.X, pady=4)

        ttk.Separator(right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=10)
        ttk.Button(right, text="删除选中片段", command=self.remove_fragment).pack(fill=tk.X)

        ttk.Label(right, text="说明：\n- 默认 1 小时\n- 可跨时段\n- 子任务可重复添加", justify=tk.LEFT).pack(anchor="w", pady=(10, 0))

    def create_root_task(self):
        title = self.root_title_var.get().strip()
        ddl_type = self.root_ddl_type_var.get().strip() or "date"
        ddl_date = self.root_ddl_date_var.get().strip()

        if not title:
            messagebox.showerror("错误", "请输入大任务名称")
            return

        if ddl_type == "date":
            if not self.is_valid_date(ddl_date):
                messagebox.showerror("错误", "大任务的 DDL 日期格式必须是 YYYY-MM-DD")
                return
        else:
            ddl_date = ""

        task = {
            "id": str(uuid.uuid4()),
            "title": title,
            "ddl_type": ddl_type,
            "ddl_date": ddl_date,
            "children": []
        }
        self.state["tasks"].append(task)
        self.root_title_var.set("")
        self.save_state()
        self.refresh_all()

    def add_subtask(self):
        selected = self.get_selected_task()
        if not selected:
            messagebox.showwarning("提示", "请先选择一个父任务")
            return

        title = simpledialog.askstring("子任务", "请输入子任务名称")
        if not title or not title.strip():
            return

        ddl_type = simpledialog.askstring("子任务 DDL 类型", "输入 date 或 long-term（留空默认无 DDL）")
        ddl_type = (ddl_type or "").strip()
        ddl_date = ""

        if ddl_type == "date":
            ddl_date = simpledialog.askstring("子任务 DDL 日期", "请输入 YYYY-MM-DD") or ""
            if not self.is_valid_date(ddl_date):
                messagebox.showerror("错误", "子任务 DDL 日期格式必须是 YYYY-MM-DD")
                return
        elif ddl_type == "long-term":
            ddl_date = ""
        elif ddl_type == "":
            ddl_type = "none"
            ddl_date = ""
        else:
            messagebox.showerror("错误", "DDL 类型仅支持 date、long-term 或留空")
            return

        selected["children"].append({
            "id": str(uuid.uuid4()),
            "title": title.strip(),
            "ddl_type": ddl_type,
            "ddl_date": ddl_date,
            "children": []
        })
        self.save_state()
        self.refresh_all()

    def rename_task(self):
        selected = self.get_selected_task()
        if not selected:
            messagebox.showwarning("提示", "请先选择任务")
            return

        nxt = simpledialog.askstring("重命名", "请输入新名称", initialvalue=selected["title"])
        if not nxt or not nxt.strip():
            return

        selected["title"] = nxt.strip()
        self.sync_fragment_titles(selected["id"], selected["title"])
        self.save_state()
        self.refresh_all()

    def update_task_ddl(self):
        selected = self.get_selected_task()
        if not selected:
            messagebox.showwarning("提示", "请先选择任务")
            return

        ddl_type = simpledialog.askstring("DDL 类型", "输入 date / long-term / none", initialvalue=selected.get("ddl_type", "none"))
        if ddl_type is None:
            return
        ddl_type = ddl_type.strip()

        if ddl_type == "date":
            ddl_date = simpledialog.askstring("DDL 日期", "请输入 YYYY-MM-DD", initialvalue=selected.get("ddl_date", ""))
            if not ddl_date or not self.is_valid_date(ddl_date):
                messagebox.showerror("错误", "DDL 日期格式必须是 YYYY-MM-DD")
                return
            selected["ddl_type"] = "date"
            selected["ddl_date"] = ddl_date
        elif ddl_type == "long-term":
            selected["ddl_type"] = "long-term"
            selected["ddl_date"] = ""
        elif ddl_type == "none":
            if self.is_root_task(selected["id"]):
                messagebox.showerror("错误", "大任务必须设置 DDL，不能设为 none")
                return
            selected["ddl_type"] = "none"
            selected["ddl_date"] = ""
        else:
            messagebox.showerror("错误", "DDL 类型仅支持 date、long-term、none")
            return

        self.save_state()
        self.refresh_all()

    def delete_task(self):
        selected = self.get_selected_task()
        if not selected:
            messagebox.showwarning("提示", "请先选择任务")
            return

        if not messagebox.askyesno("确认", f"确认删除任务：{selected['title']}？\n会删除其所有子任务与排期片段"):
            return

        ids = self.collect_task_ids(selected)
        self.state["tasks"] = self.remove_task_by_ids(self.state["tasks"], set(ids))
        self.state["schedule_fragments"] = [f for f in self.state["schedule_fragments"] if f["task_id"] not in ids]
        self.save_state()
        self.refresh_all()

    def add_fragment(self):
        task_ref = self.find_task_ref_by_label(self.schedule_task_var.get())
        if not task_ref:
            messagebox.showerror("错误", "请选择任务")
            return

        day = self.schedule_date_var.get().strip()
        if not self.is_valid_date(day):
            messagebox.showerror("错误", "日期格式必须是 YYYY-MM-DD")
            return

        start = self.time_to_minute(self.start_time_var.get())
        end = self.time_to_minute(self.end_time_var.get())

        if start is None or end is None or end <= start:
            messagebox.showerror("错误", "结束时间必须晚于开始时间")
            return

        fragment = {
            "id": str(uuid.uuid4()),
            "task_id": task_ref.task_id,
            "task_title": task_ref.title,
            "date": day,
            "start": start,
            "end": end
        }

        self.state["schedule_fragments"].append(fragment)
        self.save_state()
        self.refresh_schedule_fragments()

    def adjust_fragment(self, edge: str, delta: int):
        item_id = self.get_selected_fragment_id()
        if not item_id:
            messagebox.showwarning("提示", "请先选择一个排期片段")
            return

        frag = self.find_fragment_by_id(item_id)
        if not frag:
            return

        if edge == "start":
            new_start = frag["start"] + delta
            if new_start < 0 or new_start >= frag["end"]:
                return
            frag["start"] = new_start
        else:
            new_end = frag["end"] + delta
            if new_end > 24 * 60 or new_end <= frag["start"]:
                return
            frag["end"] = new_end

        if frag["end"] - frag["start"] < 5:
            return

        self.save_state()
        self.refresh_schedule_fragments()

    def remove_fragment(self):
        item_id = self.get_selected_fragment_id()
        if not item_id:
            messagebox.showwarning("提示", "请先选择一个排期片段")
            return

        self.state["schedule_fragments"] = [f for f in self.state["schedule_fragments"] if f["id"] != item_id]
        self.save_state()
        self.refresh_schedule_fragments()

    def refresh_all(self):
        self.refresh_task_tree()
        self.refresh_task_refs()
        self.refresh_schedule_fragments()

    def refresh_task_tree(self):
        self.task_tree.delete(*self.task_tree.get_children())
        self.node_to_task_id = {}
        self.task_id_to_node = {}

        for task in self.state["tasks"]:
            self.insert_task_node("", task)

        self.task_detail_var.set("请选择任务")

    def insert_task_node(self, parent_node, task):
        ddl = self.format_ddl(task)
        node_id = self.task_tree.insert(parent_node, tk.END, text=task["title"], values=(ddl,))
        self.node_to_task_id[node_id] = task["id"]
        self.task_id_to_node[task["id"]] = node_id
        for child in task.get("children", []):
            self.insert_task_node(node_id, child)

    def refresh_task_refs(self):
        refs = []
        self.collect_task_refs(self.state["tasks"], refs, is_sub=False)
        self.all_task_refs = refs
        labels = [self.task_ref_label(ref) for ref in refs]
        self.task_combo["values"] = labels
        if labels and self.schedule_task_var.get() not in labels:
            self.schedule_task_var.set(labels[0])

    def refresh_schedule_fragments(self):
        self.fragment_tree.delete(*self.fragment_tree.get_children())
        day = self.schedule_date_var.get().strip()

        fragments = [f for f in self.state["schedule_fragments"] if f["date"] == day]
        fragments.sort(key=lambda x: (x["start"], x["end"], x["task_title"]))

        for frag in fragments:
            time_range = f"{self.minute_to_time(frag['start'])} - {self.minute_to_time(frag['end'])}"
            self.fragment_tree.insert("", tk.END, iid=frag["id"], values=(frag["task_title"], time_range, frag["date"]))

    def on_task_select(self, _event=None):
        selected = self.get_selected_task()
        if not selected:
            self.task_detail_var.set("请选择任务")
            return

        self.task_detail_var.set(
            f"任务：{selected['title']}\nDDL：{self.format_ddl(selected)}\nID：{selected['id']}"
        )

    def get_selected_task(self):
        nodes = self.task_tree.selection()
        if not nodes:
            return None
        task_id = self.node_to_task_id.get(nodes[0])
        if not task_id:
            return None
        return self.find_task_by_id(task_id, self.state["tasks"])

    def get_selected_fragment_id(self):
        selected = self.fragment_tree.selection()
        return selected[0] if selected else None

    def find_task_by_id(self, task_id, tasks):
        for task in tasks:
            if task["id"] == task_id:
                return task
            found = self.find_task_by_id(task_id, task.get("children", []))
            if found:
                return found
        return None

    def collect_task_ids(self, task, out=None):
        out = out or []
        out.append(task["id"])
        for child in task.get("children", []):
            self.collect_task_ids(child, out)
        return out

    def remove_task_by_ids(self, tasks, id_set):
        result = []
        for t in tasks:
            if t["id"] in id_set:
                continue
            t["children"] = self.remove_task_by_ids(t.get("children", []), id_set)
            result.append(t)
        return result

    def sync_fragment_titles(self, task_id, title):
        for frag in self.state["schedule_fragments"]:
            if frag["task_id"] == task_id:
                frag["task_title"] = title

    def find_fragment_by_id(self, fragment_id):
        for frag in self.state["schedule_fragments"]:
            if frag["id"] == fragment_id:
                return frag
        return None

    def collect_task_refs(self, tasks, refs, is_sub):
        for t in tasks:
            refs.append(TaskRef(task_id=t["id"], title=t["title"], is_subtask=is_sub))
            self.collect_task_refs(t.get("children", []), refs, is_sub=True)

    def task_ref_label(self, ref: TaskRef):
        return f"{'[子任务]' if ref.is_subtask else '[大任务]'} {ref.title} ({ref.task_id[:8]})"

    def find_task_ref_by_label(self, label):
        for ref in self.all_task_refs:
            if self.task_ref_label(ref) == label:
                return ref
        return None

    def is_root_task(self, task_id):
        return any(t["id"] == task_id for t in self.state["tasks"])

    def format_ddl(self, task):
        ddl_type = task.get("ddl_type", "none")
        ddl_date = task.get("ddl_date", "")
        if ddl_type == "date":
            return f"date: {ddl_date}"
        if ddl_type == "long-term":
            return "long-term"
        return "none"

    def time_to_minute(self, tstr):
        try:
            h, m = tstr.split(":")
            h = int(h)
            m = int(m)
        except Exception:
            return None
        val = h * 60 + m
        return val if 0 <= val <= 24 * 60 else None

    def minute_to_time(self, minute):
        h = minute // 60
        m = minute % 60
        return f"{h:02d}:{m:02d}"

    def is_valid_date(self, s):
        try:
            datetime.strptime(s, "%Y-%m-%d")
            return True
        except Exception:
            return False

    def load_state(self):
        if not DATA_FILE.exists():
            return
        try:
            self.state = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            self.state.setdefault("tasks", [])
            self.state.setdefault("schedule_fragments", [])
        except Exception:
            messagebox.showwarning("警告", f"读取数据失败，已使用空数据。\n文件：{DATA_FILE}")
            self.state = {"tasks": [], "schedule_fragments": []}

    def save_state(self):
        DATA_FILE.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")
    app = TaskSchedulerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
