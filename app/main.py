
import sqlite3, json, os, csv, sys
from datetime import datetime, date
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop.db") if getattr(sys, 'frozen', False) else "shop.db"
RED="#D32F2F"; WHITE="#FFFFFF"; LIGHT="#F7F7F7"; DARK="#1A1A1A"; GREY="#E8E8E8"

def conn():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init_db():
    c=conn(); cur=c.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS products(code TEXT PRIMARY KEY, name TEXT, buy REAL DEFAULT 0, sell REAL DEFAULT 0, opening INTEGER DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, code TEXT, qty INTEGER, sell_price REAL, total REAL, paid REAL, due REAL, customer TEXT, phone TEXT, consignment TEXT, tracking TEXT, status TEXT DEFAULT 'ACTIVE', source_id TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, code TEXT, qty INTEGER, buy_price REAL, total REAL, supplier TEXT, paid REAL, due REAL, status TEXT DEFAULT 'ACTIVE', source_id TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, category TEXT, amount REAL, note TEXT, status TEXT DEFAULT 'ACTIVE', source_id TEXT UNIQUE)")
    cur.execute("CREATE TABLE IF NOT EXISTS cashbook(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, type TEXT, amount REAL, note TEXT)")
    c.commit(); c.close()

def stock_of(code):
    c=conn(); cur=c.cursor()
    cur.execute("SELECT opening FROM products WHERE code=?", (code,)); r=cur.fetchone()
    opening=r["opening"] if r else 0
    cur.execute("SELECT COALESCE(SUM(qty),0) s FROM purchases WHERE code=? AND status='ACTIVE'", (code,)); pur=cur.fetchone()["s"]
    cur.execute("SELECT COALESCE(SUM(qty),0) s FROM sales WHERE code=? AND status='ACTIVE'", (code,)); sal=cur.fetchone()["s"]
    c.close(); return opening+pur-sal

def totals():
    c=conn(); cur=c.cursor()
    cur.execute("SELECT COALESCE(SUM(total),0) s, COALESCE(SUM(paid),0) p, COALESCE(SUM(due),0) d FROM sales WHERE status='ACTIVE'"); s=cur.fetchone()
    cur.execute("SELECT COALESCE(SUM(total),0) s FROM purchases WHERE status='ACTIVE'"); pu=cur.fetchone()
    cur.execute("SELECT COALESCE(SUM(amount),0) s FROM expenses WHERE status='ACTIVE'"); ex=cur.fetchone()
    # profit = sales total - cost of sold items - expenses
    cur.execute("SELECT s.code, s.qty, p.buy FROM sales s LEFT JOIN products p ON p.code=s.code WHERE s.status='ACTIVE'"); cost=sum((row["qty"] or 0)*(row["buy"] or 0) for row in cur.fetchall())
    c.close()
    sales=s["s"]; profit=sales-cost-ex["s"]
    return {"sales":sales,"purchase":pu["s"],"expense":ex["s"],"due":s["d"],"profit":profit,"cost":cost}

class App(tk.Tk):
    def __init__(self):
        super().__init__(); init_db()
        self.title("Shop Manager"); self.geometry("1100x720"); self.configure(bg=WHITE)
        self._build_top(); self._build_tabs(); self.refresh_all()
    def _build_top(self):
        f=tk.Frame(self, bg=RED, height=62); f.pack(fill="x"); f.pack_propagate(False)
        tk.Label(f, text="SHOP  MANAGER", bg=RED, fg=WHITE, font=("Segoe UI",16,"bold")).pack(side="left", padx=16)
        tk.Button(f, text="Upload Master JSON  (Auto)", bg=WHITE, fg=RED, font=("Segoe UI",10,"bold"), relief="flat", padx=14, pady=6, command=self.upload_json).pack(side="right", padx=8, pady=12)
        tk.Button(f, text="Return by Number", bg=WHITE, fg=RED, font=("Segoe UI",10,"bold"), relief="flat", padx=14, pady=6, command=self.return_flow).pack(side="right", padx=4, pady=12)
        tk.Button(f, text="Backup DB", bg=WHITE, fg=RED, font=("Segoe UI",10,"bold"), relief="flat", padx=14, pady=6, command=self.backup).pack(side="right", padx=4, pady=12)
    def _build_tabs(self):
        style=ttk.Style(); style.theme_use("clam")
        style.configure("TNotebook.Tab", padding=(14,8), font=("Segoe UI",10,"bold"))
        self.nb=ttk.Notebook(self); self.nb.pack(fill="both", expand=True, padx=10, pady=10)
        self.tab_dash=tk.Frame(self.nb, bg=WHITE); self.tab_prod=tk.Frame(self.nb, bg=WHITE)
        self.tab_sales=tk.Frame(self.nb, bg=WHITE); self.tab_pur=tk.Frame(self.nb, bg=WHITE)
        self.tab_exp=tk.Frame(self.nb, bg=WHITE); self.tab_due=tk.Frame(self.nb, bg=WHITE)
        for t,n in [(self.tab_dash,"Dashboard"),(self.tab_prod,"Products"),(self.tab_sales,"Sales"),(self.tab_pur,"Purchase"),(self.tab_exp,"Expenses"),(self.tab_due,"Due & Reports")]:
            self.nb.add(t, text=n)
        self._dash(); self._products(); self._sales(); self._purchase(); self._expenses(); self._due()
    # ---------- helpers ----------
    def tree(self, parent, cols):
        tr=ttk.Treeview(parent, columns=cols, show="headings", height=14)
        for col in cols: tr.heading(col, text=col); tr.column(col, width=130)
        tr.pack(fill="both", expand=True, padx=10, pady=8)
        return tr
    def entry_row(self, parent, labels):
        vals={}
        f=tk.Frame(parent, bg=WHITE); f.pack(fill="x", padx=10, pady=6)
        for i,lab in enumerate(labels):
            tk.Label(f, text=lab, bg=WHITE, font=("Segoe UI",9,"bold")).grid(row=0, column=i*2, padx=4, sticky="w")
            e=tk.Entry(f, width=18); e.grid(row=0, column=i*2+1, padx=4); vals[lab]=e
        return vals
    def btn(self, parent, text, cmd):
        b=tk.Button(parent, text=text, bg=RED, fg=WHITE, font=("Segoe UI",10,"bold"), relief="flat", padx=16, pady=7, command=cmd); b.pack(side="left", padx=6, pady=6); return b
    # ---------- dashboard ----------
    def _dash(self):
        self.dash_labels={}
        f=tk.Frame(self.tab_dash, bg=WHITE); f.pack(fill="x", padx=10, pady=10)
        for i, k in enumerate(["Total Sales","Total Purchase","Total Expenses","Total Profit","Total Due","Stock Value"]):
            box=tk.Frame(f, bg=LIGHT, bd=1, relief="solid"); box.grid(row=0, column=i, padx=5, sticky="ew"); f.columnconfigure(i, weight=1)
            tk.Label(box, text=k, bg=LIGHT, font=("Segoe UI",9,"bold"), fg="#666").pack(pady=(10,0))
            lbl=tk.Label(box, text="0", bg=LIGHT, font=("Segoe UI",16,"bold"), fg=RED); lbl.pack(pady=(0,10)); self.dash_labels[k]=lbl
        tk.Label(self.tab_dash, text="Low Stock Alert (stock <= 5)", bg=WHITE, font=("Segoe UI",11,"bold"), fg=RED).pack(anchor="w", padx=12)
        self.low_tree=self.tree(self.tab_dash, ["Code","Name","Stock"])
        tk.Label(self.tab_dash, text="How it works: Upload Master JSON = auto everything. Delete / Return = stock comes back automatically.", bg=WHITE, fg="#666", font=("Segoe UI",9)).pack(pady=6)
    # ---------- products ----------
    def _products(self):
        v=self.entry_row(self.tab_prod, ["Code","Name","Buy Price","Sell Price","Opening Stock"])
        self.prod_vals=v
        bf=tk.Frame(self.tab_prod, bg=WHITE); bf.pack(fill="x"); self.btn(bf,"Add / Update Product", self.add_product)
        self.prod_tree=self.tree(self.tab_prod, ["Code","Name","Buy","Sell","Stock","Stock Value"])
    def add_product(self):
        try:
            code=self.prod_vals["Code"].get().strip(); name=self.prod_vals["Name"].get().strip()
            buy=float(self.prod_vals["Buy Price"].get() or 0); sell=float(self.prod_vals["Sell Price"].get() or 0); op=int(self.prod_vals["Opening Stock"].get() or 0)
            if not code: return messagebox.showwarning("Missing","Enter product code")
            c=conn(); c.execute("INSERT INTO products(code,name,buy,sell,opening) VALUES(?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET name=excluded.name, buy=excluded.buy, sell=excluded.sell, opening=excluded.opening", (code,name,buy,sell,op)); c.commit(); c.close()
            self.refresh_all(); messagebox.showinfo("Done","Product saved")
        except Exception as e: messagebox.showerror("Error",str(e))
    # ---------- sales ----------
    def _sales(self):
        v=self.entry_row(self.tab_sales, ["Code","Qty","Sell Price","Paid","Customer","Phone"])
        v2=self.entry_row(self.tab_sales, ["Consignment","Tracking"])
        self.sales_vals={**v,**v2}
        bf=tk.Frame(self.tab_sales, bg=WHITE); bf.pack(fill="x"); self.btn(bf,"Add Sale  (Stock - Auto)", self.add_sale); self.btn(bf,"Delete Selected Sale  (Stock + Back)", self.delete_sale)
        tk.Label(self.tab_sales, text="Tip: For return, use top button 'Return by Number' and type phone / consignment only.", bg=WHITE, fg="#666").pack(anchor="w", padx=10)
        self.sales_tree=self.tree(self.tab_sales, ["ID","Date","Code","Qty","Total","Paid","Due","Customer","Phone","Consignment","Status"])
        self.sales_tree.bind("<<TreeviewSelect>>", lambda e: None)
    def add_sale(self):
        try:
            d=datetime.now().strftime("%Y-%m-%d"); code=self.sales_vals["Code"].get().strip(); qty=int(self.sales_vals["Qty"].get() or 0); sell=float(self.sales_vals["Sell Price"].get() or 0)
            paid=float(self.sales_vals["Paid"].get() or 0); cust=self.sales_vals["Customer"].get(); phone=self.sales_vals["Phone"].get(); cons=self.sales_vals["Consignment"].get(); tr=self.sales_vals["Tracking"].get()
            total=qty*sell; due=total-paid
            c=conn(); c.execute("INSERT INTO sales(date,code,qty,sell_price,total,paid,due,customer,phone,consignment,tracking) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (d,code,qty,sell,total,paid,due,cust,phone,cons,tr)); c.commit(); c.close()
            self.refresh_all(); messagebox.showinfo("Done", f"Sale added. Stock {code} reduced by {qty}.")
        except Exception as e: messagebox.showerror("Error",str(e))
    def delete_sale(self):
        sel=self.sales_tree.selection()
        if not sel: return messagebox.showwarning("Select","Select a sale row")
        sid=self.sales_tree.item(sel[0])["values"][0]
        if not messagebox.askyesno("Delete Sale?", "Delete this sale? Stock will come back automatically."): return
        c=conn(); c.execute("UPDATE sales SET status='DELETED' WHERE id=?", (sid,)); c.commit(); c.close(); self.refresh_all()
    # ---------- purchase ----------
    def _purchase(self):
        v=self.entry_row(self.tab_pur, ["Code","Qty","Buy Price","Supplier","Paid"])
        self.pur_vals=v
        bf=tk.Frame(self.tab_pur, bg=WHITE); bf.pack(fill="x"); self.btn(bf,"Add Purchase  (Stock + Auto)", self.add_purchase); self.btn(bf,"Delete Purchase  (Stock - Back)", self.delete_purchase)
        self.pur_tree=self.tree(self.tab_pur, ["ID","Date","Code","Qty","Total","Supplier","Paid","Status"])
    def add_purchase(self):
        try:
            d=datetime.now().strftime("%Y-%m-%d"); code=self.pur_vals["Code"].get().strip(); qty=int(self.pur_vals["Qty"].get() or 0); buy=float(self.pur_vals["Buy Price"].get() or 0); sup=self.pur_vals["Supplier"].get(); paid=float(self.pur_vals["Paid"].get() or 0)
            total=qty*buy
            c=conn(); c.execute("INSERT INTO purchases(date,code,qty,buy_price,total,supplier,paid,due) VALUES(?,?,?,?,?,?,?,?)", (d,code,qty,buy,total,sup,paid,total-paid)); c.commit(); c.close(); self.refresh_all(); messagebox.showinfo("Done","Purchase added. Stock increased.")
        except Exception as e: messagebox.showerror("Error",str(e))
    def delete_purchase(self):
        sel=self.pur_tree.selection()
        if not sel: return
        pid=self.pur_tree.item(sel[0])["values"][0]
        if not messagebox.askyesno("Delete?","Delete purchase? Stock will reduce back."): return
        c=conn(); c.execute("UPDATE purchases SET status='DELETED' WHERE id=?", (pid,)); c.commit(); c.close(); self.refresh_all()
    # ---------- expenses ----------
    def _expenses(self):
        v=self.entry_row(self.tab_exp, ["Category","Amount","Note"])
        self.exp_vals=v
        bf=tk.Frame(self.tab_exp, bg=WHITE); bf.pack(fill="x"); self.btn(bf,"Add Expense", self.add_expense); self.btn(bf,"Delete Expense", self.delete_expense)
        self.exp_tree=self.tree(self.tab_exp, ["ID","Date","Category","Amount","Note"])
    def add_expense(self):
        try:
            d=datetime.now().strftime("%Y-%m-%d"); cat=self.exp_vals["Category"].get(); amt=float(self.exp_vals["Amount"].get() or 0); note=self.exp_vals["Note"].get()
            c=conn(); c.execute("INSERT INTO expenses(date,category,amount,note) VALUES(?,?,?,?)", (d,cat,amt,note)); c.commit(); c.close(); self.refresh_all()
        except Exception as e: messagebox.showerror("Error",str(e))
    def delete_expense(self):
        sel=self.exp_tree.selection()
        if not sel: return
        eid=self.exp_tree.item(sel[0])["values"][0]
        c=conn(); c.execute("UPDATE expenses SET status='DELETED' WHERE id=?", (eid,)); c.commit(); c.close(); self.refresh_all()
    # ---------- due & reports ----------
    def _due(self):
        bf=tk.Frame(self.tab_due, bg=WHITE); bf.pack(fill="x"); self.btn(bf,"Mark Selected Due as Paid", self.mark_paid); self.btn(bf,"Export Sales CSV", self.export_sales); self.btn(bf,"Export Expenses CSV", self.export_exp)
        self.due_tree=self.tree(self.tab_due, ["ID","Customer","Phone","Consignment","Total","Paid","Due","Date"])
    def mark_paid(self):
        sel=self.due_tree.selection()
        if not sel: return
        sid=self.due_tree.item(sel[0])["values"][0]
        c=conn(); c.execute("UPDATE sales SET paid=total, due=0 WHERE id=?", (sid,)); c.commit(); c.close(); self.refresh_all()
    def export_sales(self):
        p=filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if not p: return
        c=conn(); rows=c.execute("SELECT * FROM sales WHERE status='ACTIVE'").fetchall(); c.close()
        with open(p,"w",newline="",encoding="utf-8") as f:
            w=csv.writer(f); w.writerow(["id","date","code","qty","sell_price","total","paid","due","customer","phone","consignment"]); [w.writerow([r["id"],r["date"],r["code"],r["qty"],r["sell_price"],r["total"],r["paid"],r["due"],r["customer"],r["phone"],r["consignment"]]) for r in rows]
        messagebox.showinfo("Done","Sales exported")
    def export_exp(self):
        p=filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV","*.csv")])
        if not p: return
        c=conn(); rows=c.execute("SELECT * FROM expenses WHERE status='ACTIVE'").fetchall(); c.close()
        with open(p,"w",newline="",encoding="utf-8") as f:
            w=csv.writer(f); w.writerow(["id","date","category","amount","note"]); [w.writerow([r["id"],r["date"],r["category"],r["amount"],r["note"]]) for r in rows]
        messagebox.showinfo("Done","Expenses exported")
    # ---------- master json ----------
    def upload_json(self):
        path=filedialog.askopenfilename(filetypes=[("JSON","*.json"),("All","*.*")])
        if not path: return
        try:
            data=json.load(open(path, encoding="utf-8"))
            if isinstance(data, dict): data=data.get("entries") or data.get("data") or []
            counts={"sales":0,"purchase":0,"expense":0,"courier":0,"skipped":0}
            c=conn(); cur=c.cursor()
            for e in data:
                sid=str(e.get("id") or e.get("consignment_id") or "")
                typ=(e.get("type") or "").lower()
                # duplicate check
                if sid:
                    cur.execute("SELECT 1 FROM sales WHERE source_id=? UNION SELECT 1 FROM purchases WHERE source_id=? UNION SELECT 1 FROM expenses WHERE source_id=?", (sid,sid,sid))
                    if cur.fetchone(): counts["skipped"]+=1; continue
                d=(e.get("datetime") or datetime.now().isoformat())[:10]
                code=str(e.get("productName") or e.get("product_code") or e.get("code") or "")
                phone=str(e.get("recipient_phone") or e.get("phone") or "")
                cust=e.get("recipient_name") or e.get("customer") or ""
                cons=str(e.get("consignment_id") or e.get("consignment") or "")
                track=e.get("tracking_code") or e.get("tracking") or ""
                # ensure product exists
                if code:
                    cur.execute("INSERT OR IGNORE INTO products(code,name,buy,sell,opening) VALUES(?,?,?,?,0)", (code, code, float(e.get("buy_price") or 0), float(e.get("sell_price") or e.get("amount") or 0)))
                if typ in ("sale","sales","courier","order"):
                    qty=int(e.get("qty") or 1); sell=float(e.get("sell_price") or e.get("amount") or e.get("total") or 0); paid=float(e.get("paid") or sell*qty); total=qty*sell
                    cur.execute("INSERT INTO sales(date,code,qty,sell_price,total,paid,due,customer,phone,consignment,tracking,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (d,code,qty,sell,total,paid,total-paid,cust,phone,cons,track,sid)); counts["sales"]+=1
                elif typ in ("purchase","buy"):
                    qty=int(e.get("qty") or 1); buy=float(e.get("buy_price") or e.get("amount") or 0); total=qty*buy
                    cur.execute("INSERT INTO purchases(date,code,qty,buy_price,total,supplier,paid,due,source_id) VALUES(?,?,?,?,?,?,?,?,?)", (d,code,qty,buy,total,e.get("supplier") or "",total,0,sid)); counts["purchase"]+=1
                elif typ in ("expense","expenses"):
                    cur.execute("INSERT INTO expenses(date,category,amount,note,source_id) VALUES(?,?,?,?,?)", (d, e.get("category") or "Other", float(e.get("amount") or 0), e.get("note") or "", sid)); counts["expense"]+=1
                else:
                    # unknown type with amount -> treat as sale if product present else expense
                    if code: 
                        qty=int(e.get("qty") or 1); sell=float(e.get("sell_price") or e.get("amount") or 0); total=qty*sell
                        cur.execute("INSERT INTO sales(date,code,qty,sell_price,total,paid,due,customer,phone,consignment,tracking,source_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (d,code,qty,sell,total,total,0,cust,phone,cons,track,sid)); counts["sales"]+=1
                    else: counts["skipped"]+=1
            c.commit(); c.close(); self.refresh_all()
            messagebox.showinfo("Master JSON Imported - AUTO DONE", f"Sales: {counts['sales']}\nPurchase: {counts['purchase']}\nExpense: {counts['expense']}\nSkipped duplicate: {counts['skipped']}\n\nAll inventory / profit / due updated automatically. No extra click needed.")
        except Exception as e: messagebox.showerror("Import Error", str(e))
    # ---------- return ----------
    def return_flow(self):
        num=simpledialog.askstring("Sales Return", "Type ONLY consignment number OR phone OR tracking code:")
        if not num: return
        num=num.strip(); c=conn()
        row=c.execute("SELECT * FROM sales WHERE status='ACTIVE' AND (consignment=? OR phone=? OR tracking=? OR CAST(id AS TEXT)=?)", (num,num,num,num)).fetchone()
        if not row:
            # try partial phone
            row=c.execute("SELECT * FROM sales WHERE status='ACTIVE' AND phone LIKE ?", (f"%{num}%",)).fetchone()
        if not row: c.close(); return messagebox.showwarning("Not Found", "No active sale found for that number.")
        if not messagebox.askyesno("Confirm Return", f"Found:\n{row['date']} | {row['code']} x {row['qty']} | {row['customer']} | {row['phone']}\nConsignment: {row['consignment']}\nTotal: {row['total']}\n\nReturn this sale? Stock will come back."): c.close(); return
        c.execute("UPDATE sales SET status='RETURNED' WHERE id=?", (row["id"],)); c.commit(); c.close(); self.refresh_all()
        messagebox.showinfo("Returned", f"Sale returned. Stock {row['code']} +{row['qty']} back.")
    def backup(self):
        import shutil
        p=filedialog.asksaveasfilename(defaultextension=".db", filetypes=[("DB","*.db")])
        if p: shutil.copy(DB, p); messagebox.showinfo("Backup","Backup saved")
    def refresh_all(self):
        t=totals()
        # stock value
        c=conn(); prods=c.execute("SELECT * FROM products").fetchall(); c.close()
        stock_val=sum(stock_of(p["code"])*(p["buy"] or 0) for p in prods)
        self.dash_labels["Total Sales"].config(text=f"{t['sales']:,.0f}")
        self.dash_labels["Total Purchase"].config(text=f"{t['purchase']:,.0f}")
        self.dash_labels["Total Expenses"].config(text=f"{t['expense']:,.0f}")
        self.dash_labels["Total Profit"].config(text=f"{t['profit']:,.0f}")
        self.dash_labels["Total Due"].config(text=f"{t['due']:,.0f}")
        self.dash_labels["Stock Value"].config(text=f"{stock_val:,.0f}")
        for tr in [self.low_tree]: 
            for i in tr.get_children(): tr.delete(i)
            for p in prods:
                s=stock_of(p["code"])
                if s<=5: tr.insert("", "end", values=(p["code"], p["name"], s))
        for tr in [self.prod_tree]:
            for i in tr.get_children(): tr.delete(i)
            for p in prods: tr.insert("", "end", values=(p["code"], p["name"], p["buy"], p["sell"], stock_of(p["code"]), stock_of(p["code"])*(p["buy"] or 0)))
        c=conn()
        for tr, rows, cols in [(self.sales_tree, c.execute("SELECT * FROM sales ORDER BY id DESC LIMIT 200").fetchall(), None), (self.pur_tree, c.execute("SELECT * FROM purchases ORDER BY id DESC LIMIT 200").fetchall(), None), (self.exp_tree, c.execute("SELECT * FROM expenses ORDER BY id DESC LIMIT 200").fetchall(), None), (self.due_tree, c.execute("SELECT * FROM sales WHERE status='ACTIVE' AND due>0 ORDER BY id DESC").fetchall(), None)]:
            for i in tr.get_children(): tr.delete(i)
            for r in rows:
                if tr==self.sales_tree: tr.insert("", "end", values=(r["id"],r["date"],r["code"],r["qty"],r["total"],r["paid"],r["due"],r["customer"],r["phone"],r["consignment"],r["status"]))
                elif tr==self.pur_tree: tr.insert("", "end", values=(r["id"],r["date"],r["code"],r["qty"],r["total"],r["supplier"],r["paid"],r["status"]))
                elif tr==self.exp_tree: tr.insert("", "end", values=(r["id"],r["date"],r["category"],r["amount"],r["note"]))
                else: tr.insert("", "end", values=(r["id"],r["customer"],r["phone"],r["consignment"],r["total"],r["paid"],r["due"],r["date"]))
        c.close()

if __name__=="__main__":
    App().mainloop()
