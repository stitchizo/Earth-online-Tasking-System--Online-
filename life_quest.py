"""人生任务系统  运行: python life_quest.py  (导入PDF需: pip install pypdf)"""
import json, os, sys, time, uuid, queue, threading, urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog, font
from datetime import date, datetime, timedelta

# 打包成 EXE 后，数据保存在 EXE 旁边
BASE = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
PATH = os.path.join(os.path.dirname(BASE), "life_data.json")
AREAS = ["主业", "副业", "身体", "人际", "生活"]   # 可自行改名
db = {"tasks": [], "deadlines": [], "log": [], "reviews": [], "key": "", "model": "deepseek-flash"}
if os.path.exists(PATH):
    with open(PATH, encoding="utf-8") as f:
        db.update(json.load(f))

def save():
    with open(PATH + ".tmp", "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    os.replace(PATH + ".tmp", PATH)

def today(): return date.today().isoformat()
def left(d): return (date.fromisoformat(d) - date.today()).days
def new(**kw): return dict(id=uuid.uuid4().hex[:8], **kw)

def score(key, area, pts, text, on=True):
    db["log"] = [x for x in db["log"] if x["key"] != key]
    if on:
        db["log"].append({"key": key, "date": today(), "area": area, "pts": pts, "text": text})

jobs = queue.Queue()
def ai(prompt, done, as_json=False):
    key = db["key"] or os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        return messagebox.showwarning("提示", "请先在“设置”里填写 DeepSeek API Key")
    body = {"model": db["model"], "messages": [{"role": "user", "content": prompt}]}
    if as_json:
        body["response_format"] = {"type": "json_object"}
    def work():
        try:
            req = urllib.request.Request("https://api.deepseek.com/chat/completions",
                json.dumps(body).encode(), {"Content-Type": "application/json", "Authorization": "Bearer " + key})
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.load(r)["choices"][0]["message"]["content"]
            jobs.put((done, json.loads(out) if as_json else out))
        except Exception as e:
            jobs.put((lambda m: messagebox.showerror("AI 调用失败", m), str(e)))
    status.set("AI 思考中…")
    threading.Thread(target=work, daemon=True).start()

def poll():
    while not jobs.empty():
        fn, val = jobs.get()
        status.set("")
        try: fn(val)
        except Exception as e: messagebox.showerror("结果处理失败", str(e))
        refresh()
    root.after(300, poll)

root = tk.Tk()
root.title("人生任务系统"); root.geometry("520x560"); root.minsize(220, 90)
root.attributes("-topmost", True)
status, points, clock = tk.StringVar(), tk.StringVar(), tk.StringVar(value="25:00")
area_var = tk.StringVar(value=AREAS[0])
style = ttk.Style()
size = [10]
def zoom(step):
    size[0] = max(8, min(20, size[0] + step))
    for n in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkFixedFont"):
        font.nametofont(n).configure(size=size[0])
    style.configure("Treeview", rowheight=size[0] * 2 + 6)

def button(parent, text, cmd):
    ttk.Button(parent, text=text, command=cmd, width=len(text) + 4).pack(side="left", padx=2)

# ---------- 顶栏与迷你模式 ----------
top = ttk.Frame(root); top.pack(fill="x", padx=6, pady=4)
mini = tk.BooleanVar()
def toggle_mini():
    if mini.get():
        tabs.pack_forget(); bar.pack(); root.geometry("300x120")
    else:
        bar.pack_forget(); tabs.pack(fill="both", expand=True); root.geometry("520x560")
ttk.Checkbutton(top, text="迷你", variable=mini, command=toggle_mini).pack(side="right")
button_box = ttk.Frame(top); button_box.pack(side="right")
button(button_box, "A-", lambda: zoom(-1)); button(button_box, "A+", lambda: zoom(1))
ttk.Label(top, textvariable=points).pack(side="left")
bar = ttk.Frame(root)
tabs = ttk.Notebook(root); tabs.pack(fill="both", expand=True)
ttk.Label(root, textvariable=status).pack(side="bottom")

def page(name):
    f = ttk.Frame(tabs, padding=6); tabs.add(f, text=name)
    row = ttk.Frame(f); row.pack(fill="x", pady=(0, 4))
    return f, row

def tree(parent):
    t = ttk.Treeview(parent, show="tree"); t.pack(fill="both", expand=True); return t

# ---------- 今日 ----------
p1, r1 = page("今日")
today_tree = tree(p1)
def add_task():
    name = simpledialog.askstring("新任务", "任务内容（板块用下方选择的）")
    if name:
        daily = messagebox.askyesno("重复", "是否每天重复？")
        db["tasks"].append(new(title=name, area=area_var.get(), daily=daily, done=[])); refresh()
def toggle_task(_=None):
    for iid in today_tree.selection():
        kind, i, *j = iid.split(":")
        if kind == "t":
            t = next(x for x in db["tasks"] if x["id"] == i)
            on = today() not in t["done"]
            t["done"].append(today()) if on else t["done"].remove(today())
            score(f"t{i}{today()}", t["area"], 10, t["title"], on)
        else:
            d = next(x for x in db["deadlines"] if x["id"] == i)
            s = d["stages"][int(j[0])]
            s["done"] = not s["done"]
            score(f"s{i}{j[0]}", d["area"], 15, s["title"], s["done"])
    refresh()
today_tree.bind("<Double-1>", toggle_task)
ttk.Combobox(r1, textvariable=area_var, values=AREAS, state="readonly", width=9).pack(side="left")
button(r1, "添加", add_task); button(r1, "勾选/取消", toggle_task)
def del_task():
    ids = [i.split(":")[1] for i in today_tree.selection() if i.startswith("t:")]
    if ids and messagebox.askyesno("确认", "删除所选任务？"):
        db["tasks"] = [t for t in db["tasks"] if t["id"] not in ids]; refresh()
button(r1, "删除", del_task)

# ---------- 倒计时 ----------
p2, r2 = page("倒计时")
dl_tree = tree(p2)
def add_deadline(title, due, stages=()):
    date.fromisoformat(due)
    db["deadlines"].append(new(title=title, due=due, area=area_var.get(), done=False, warned=[],
        stages=[{"title": s["title"], "date": s["date"], "done": False} for s in stages]))
def manual():
    name = simpledialog.askstring("倒计时", "名称")
    due = name and simpledialog.askstring("倒计时", "截止日期 YYYY-MM-DD")
    if due:
        try: add_deadline(name, due.strip()); refresh()
        except ValueError: messagebox.showerror("错误", "日期格式应为 YYYY-MM-DD")
def import_syllabus():
    p = filedialog.askopenfilename(filetypes=[("课程大纲", "*.pdf *.txt *.md")])
    if not p: return
    try:
        if p.lower().endswith(".pdf"):
            from pypdf import PdfReader
            text = "\n".join(x.extract_text() or "" for x in PdfReader(p).pages)
        else:
            with open(p, encoding="utf-8") as f: text = f.read()
    except Exception as e:
        return messagebox.showerror("读取失败", str(e))
    if not text.strip():
        return messagebox.showerror("读取失败", "没有读到文字（扫描版PDF不支持）")
    def done(res):
        items = res["items"]
        preview = "\n".join(f'{x["due"]}  {x["title"]}' for x in items)
        if messagebox.askyesno("请对照大纲核对日期", preview + "\n\n导入吗？"):
            for x in items: add_deadline(x["title"], x["due"], x.get("stages", []))
    ai(f"今天是{today()}。从课程大纲提取所有作业/考试/项目截止日期，并为每项从今天到截止日划分2-5个阶段任务。"
       "只根据原文，没有明确日期的不要编造。返回JSON: "
       '{"items":[{"title":"课程-事项","due":"YYYY-MM-DD","stages":[{"title":"","date":"YYYY-MM-DD"}]}]}\n\n' + text[:60000], done, True)
def picked():
    s = dl_tree.selection()
    return next((d for d in db["deadlines"] if s and d["id"] == s[0].split(":")[0]), None)
def split():
    d = picked()
    if not d: return messagebox.showinfo("提示", "请先选中一个倒计时")
    def done(res):
        d["stages"] = [{"title": s["title"], "date": s["date"], "done": False} for s in res["stages"]]
        for i in range(30): score(f's{d["id"]}{i}', "", 0, "", False)
    ai(f'今天{today()}，任务“{d["title"]}”截止{d["due"]}。划分3-6个阶段任务。返回JSON: '
       '{"stages":[{"title":"","date":"YYYY-MM-DD"}]}', done, True)
def finish():
    d = picked()
    if d and not d["done"]:
        d["done"] = True; score("d" + d["id"], d["area"], 50, d["title"]); refresh()
def remove():
    d = picked()
    if d and messagebox.askyesno("确认", f'删除“{d["title"]}”？'):
        db["deadlines"].remove(d); refresh()
for label, cmd in (("添加", manual), ("导入大纲", import_syllabus), ("AI拆分", split), ("完成", finish), ("删除", remove)):
    button(r2, label, cmd)

# ---------- 番茄钟 ----------
p3, r3 = page("番茄钟")
pomo = {"end": 0, "work": True}
ttk.Label(p3, textvariable=clock, font=("Helvetica", 48)).pack(pady=20)
def start():
    pomo["end"] = time.time() + (25 if pomo["work"] else 5) * 60
def stop():
    pomo.update(end=0, work=True); clock.set("25:00")
def tick():
    if pomo["end"]:
        s = max(0, round(pomo["end"] - time.time()))
        clock.set(f"{s//60:02}:{s%60:02}")
        if not s:
            pomo["end"] = 0; root.bell()
            if pomo["work"]:
                score(uuid.uuid4().hex, area_var.get(), 5, "番茄钟"); refresh()
            pomo["work"] = not pomo["work"]
            clock.set("25:00" if pomo["work"] else "05:00")
            messagebox.showinfo("番茄钟", "开始下一个专注吧" if pomo["work"] else "完成！+5分，休息5分钟")
    root.after(500, tick)
ttk.Label(bar, textvariable=clock, font=("Helvetica", 24)).pack(side="left", padx=8)
for parent in (r3, bar):
    button(parent, "开始", start); button(parent, "重置", stop)

# ---------- 回顾 ----------
p4, r4 = page("回顾")
out = tk.Text(p4, wrap="word"); out.pack(fill="both", expand=True)
def review(days, name):
    since = (date.today() - timedelta(days=days - 1)).isoformat()
    data = {"完成记录": [x for x in db["log"] if x["date"] >= since],
            "每日任务": [{"title": t["title"], "area": t["area"], "完成天数": sum(d >= since for d in t["done"])} for t in db["tasks"] if t["daily"]],
            "未完成的截止任务": [{"title": d["title"], "due": d["due"]} for d in db["deadlines"] if not d["done"]]}
    def done(text):
        db["reviews"].append({"date": today(), "type": name, "text": text})
    ai(f"今天{today()}。根据数据做{name}回顾：按{'/'.join(AREAS)}五个板块分别打分(0-100)并说明依据，"
       "再给总评和3条下阶段建议。记录不足就直说，不要编造。中文纯文本。\n" + json.dumps(data, ensure_ascii=False), done)
button(r4, "周回顾", lambda: review(7, "每周")); button(r4, "月回顾", lambda: review(30, "每月"))

# ---------- 设置 ----------
p5, r5 = page("设置")
def set_key():
    k = simpledialog.askstring("API Key", "粘贴 DeepSeek API Key（明文保存在本机 life_data.json）", show="*")
    if k: db["key"] = k.strip(); save()
button(r5, "填写 API Key", set_key)
pin = tk.BooleanVar(value=True)
ttk.Checkbutton(p5, text="窗口置顶", variable=pin, command=lambda: root.attributes("-topmost", pin.get())).pack(anchor="w")
ttk.Label(p5, text="透明度").pack(anchor="w")
ttk.Scale(p5, from_=0.4, to=1, value=1, command=lambda v: root.attributes("-alpha", float(v))).pack(fill="x")

def refresh():
    today_tree.delete(*today_tree.get_children()); dl_tree.delete(*dl_tree.get_children())
    for t in db["tasks"]:
        ok = today() in t["done"]
        if t["daily"] or not t["done"] or ok:
            today_tree.insert("", "end", f't:{t["id"]}', text=f'{"☑" if ok else "☐"} [{t["area"]}] {t["title"]}')
    for d in sorted(db["deadlines"], key=lambda d: (d["done"], d["due"])):
        n = left(d["due"])
        when = "已完成" if d["done"] else f"剩 {n} 天" if n >= 0 else f"逾期 {-n} 天"
        dl_tree.insert("", "end", d["id"], text=f'{when} | [{d["area"]}] {d["title"]} ({d["due"]})', open=not d["done"])
        for i, s in enumerate(d["stages"]):
            text = f'{"☑" if s["done"] else "☐"} {s["date"]} {s["title"]}'
            dl_tree.insert(d["id"], "end", f'{d["id"]}:{i}', text=text)
            if not d["done"] and (s["date"] <= today() and not s["done"]):
                today_tree.insert("", "end", f's:{d["id"]}:{i}', text=f'☐ [阶段] {d["title"]}: {s["title"]}')
    total = {a: sum(x["pts"] for x in db["log"] if x["area"] == a) for a in AREAS}
    allpts = sum(total.values())
    points.set(f"Lv.{allpts // 200 + 1}  {allpts}分 | " + " ".join(f"{a}{v}" for a, v in total.items()))
    out.delete("1.0", "end")
    for r in reversed(db["reviews"]):
        out.insert("end", f'【{r["type"]}回顾 {r["date"]}】\n{r["text"]}\n\n')
    save()

def remind():
    msgs = []
    for d in db["deadlines"]:
        n = left(d["due"])
        hit = [t for t in (3, 7, 10) if 0 <= n <= t]
        if not d["done"] and hit and hit[0] not in d["warned"]:
            d["warned"] += hit
            msgs.append(f'“{d["title"]}”还有 {n} 天')
    if msgs:
        save(); messagebox.showwarning("到期提醒", "\n".join(msgs))
    root.after(3600_000, remind)

last = [today()]
def daily_check():
    if last[0] != today() or not last[1:]:
        last[:] = [today(), True]; refresh()
        n = sum(x.startswith("s:") for x in today_tree.get_children()) + sum(today() not in t["done"] and (t["daily"] or not t["done"]) for t in db["tasks"])
        if n: status.set(f"今天还有 {n} 项任务待完成")
    root.after(60_000, daily_check)

zoom(0); daily_check(); poll(); tick(); root.after(800, remind)
root.mainloop()
