"""Native, local-only desktop dashboard."""
import time
import tkinter as tk
from tkinter import ttk
import brain,storage,worker

db=brain.init(storage.connect())
root=tk.Tk()
root.title("RelayVault   /   Память проектов")
root.geometry("1060x690")
root.minsize(890,560)
bg="#101922"
fg="#edf4f5"
mint="#67dfc8"
root.configure(bg=bg)
style=ttk.Style()
style.theme_use("clam")
style.configure("Treeview",rowheight=31,background="#172635",fieldbackground="#172635",foreground=fg,font=("Segoe UI",10),borderwidth=0)
style.map("Treeview",background=[("selected","#226660")])
style.configure("Treeview.Heading",background="#25394b",foreground=fg,font=("Segoe UI",10,"bold"))
style.configure("TButton",background="#26565b",foreground=fg,padding=7,borderwidth=0)
style.map("TButton",background=[("active","#28776e")])
def label(size,color=fg):
    item=tk.Label(root,bg=bg,fg=color,font=("Segoe UI",size),anchor="w")
    item.pack(fill="x",padx=24,pady=4)
    return item
label(21,mint).configure(text="RelayVault    /    Память проектов")
health=label(11)
usage=label(11)
clients=label(10,mint)
bar=tk.Frame(root,bg=bg)
bar.pack(fill="x",padx=24,pady=10)
search=tk.StringVar()
entry=ttk.Entry(bar,textvariable=search,width=35)
entry.pack(side="left",ipady=6)
def toggle():
    with db: brain.put(db,"pause",int(brain.get(db,"pause")!="1"))
    refresh()
def budget(v):
    with db: brain.put(db,"limit",v)
    refresh()
pause=ttk.Button(bar,command=toggle)
pause.pack(side="right",padx=4)
limit=tk.StringVar(value=brain.get(db,"limit","0.25"))
ttk.OptionMenu(bar,limit,limit.get(),"0","0.05","0.10","0.25","0.50","1.00",command=budget).pack(side="right")
tk.Label(bar,text="Лимит сводок, $ / сутки",bg=bg,fg=fg).pack(side="right",padx=8)
tabs=ttk.Notebook(root)
tabs.pack(fill="both",expand=True,padx=24)
def table(title,columns,widths):
    frame=ttk.Frame(tabs)
    tabs.add(frame,text="  "+title+"  ")
    t=ttk.Treeview(frame,columns=columns,show="headings",height=7)
    for c,w in zip(columns,widths):
        t.heading(c,text=c)
        t.column(c,width=w)
    scroll=ttk.Scrollbar(frame,command=t.yview)
    t.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    t.pack(fill="both",expand=True)
    return t
notes=table("Память",("№","Время UTC","Клиент","Проект","Содержание"),(45,150,95,160,490))
files=table("Код",("Проект","Файл","Символы"),(230,320,380))
calls=table("Savant",("Время UTC","Статус","Вход","Выход","Оценка, $"),(240,240,120,120,140))
detail=tk.Text(root,height=9,wrap="word",bg="#172635",fg=fg,relief="flat",padx=12,pady=9,font=("Segoe UI",10))
detail.pack(fill="x",padx=24,pady=12)
def show(text):
    detail.configure(state="normal")
    detail.delete("1.0","end")
    detail.insert("end",text)
    detail.configure(state="disabled")
show("Поиск по тексту, пути и именам функций. Выберите запись, чтобы увидеть исходный текст и сводку Savant.")
def selected(_):
    if not notes.selection(): return
    row=db.execute("SELECT n.project,n.body,c.summary FROM notes n LEFT JOIN cards c ON n.id=c.id WHERE n.id=?",(notes.selection()[0],)).fetchone()
    if row: show(row[0]+"\n\n"+("Savant   /   "+row[2]+"\n\n" if row[2] else "")+row[1])
notes.bind("<<TreeviewSelect>>",selected)
def fill(table,rows):
    values=[tuple(str(v).replace("\n"," ") for v in r) for r in rows]
    if getattr(table,"last",None)==values: return
    table.last=values
    table.delete(*table.get_children())
    for i,r in enumerate(values): table.insert("","end",iid=r[0] if table==notes else str(i),values=r)
def refresh(*_):
    live=time.time()-float(brain.get(db,"heartbeat","0"))<6
    stopped=brain.get(db,"pause")=="1"
    pause.configure(text="Возобновить" if stopped else "Пауза")
    stats=[db.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("notes","cards","jobs","files")]
    held=db.execute("SELECT COUNT(*) FROM jobs WHERE tries>=3").fetchone()[0]
    health.configure(text=("Фоновый процесс активен" if live else "Процесс недоступен")+"   /   "+brain.get(db,"encoder","…")+("   /   Пауза" if stopped else "")+"      •      Записей %s    Сводок %s    В очереди %s    Файлов %s"%tuple(stats)+(f"    Отложено {held}" if held else ""))
    usage.configure(text="Сводки за сегодня, UTC      %s запросов     %s входных     %s выходных токенов     ≈ $%.5f"%tuple(worker.total(db)))
    events=dict(db.execute("SELECT client,datetime(seen,'unixepoch','localtime') FROM events"))
    clients.configure(text="Последние события      "+"      ".join(c+"  "+events.get(c,"—") for c in ("codex","antigravity","opencode")))
    q="%"+search.get().strip()+"%"
    fill(notes,db.execute("SELECT n.id,n.created,n.source,n.project,substr(coalesce(c.summary,n.body),1,140) FROM notes n LEFT JOIN cards c ON n.id=c.id WHERE n.project LIKE ? OR n.body LIKE ? OR c.summary LIKE ? ORDER BY n.id DESC LIMIT 300",(q,q,q)))
    fill(files,db.execute("SELECT project,path,symbols FROM files WHERE path LIKE ? OR project LIKE ? OR symbols LIKE ? ORDER BY modified DESC LIMIT 300",(q,q,q)))
    fill(calls,db.execute("SELECT datetime(ts,'unixepoch'),status,pin,pout,printf('%.6f',dollars) FROM calls ORDER BY id DESC LIMIT 100"))
def tick():
    refresh()
    root.after(3000,tick)
search.trace_add("write",refresh)
tick()
if __name__=="__main__": root.mainloop()
