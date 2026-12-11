#!/usr/bin/env python3
"""Standalone local-first application. Data is stored in a SQLite file beside this script."""
import sqlite3, os, sys, re
from datetime import datetime, date
from pathlib import Path

APP_NAME = 'Inventory Management System'
APP_KIND = 'inventory'
FIELDS = ['SKU', 'Product name', 'Quantity', 'Unit price', 'Reorder level']
DB_PATH = Path(__file__).with_name(APP_KIND + ".db")

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""")
    return conn

def encode(values):
    import json
    return json.dumps(values, ensure_ascii=False)

def decode(raw):
    import json
    return json.loads(raw)

def prompt_required(label):
    while True:
        value = input(label + ": ").strip()
        if value: return value
        print("This field is required.")

def collect(existing=None):
    existing = existing or {}
    values = {}
    for field in FIELDS:
        old = str(existing.get(field, ""))
        value = input(f"{field} [{old}]: ").strip()
        values[field] = value if value else old
        if not values[field]:
            print(f"{field} cannot be empty.")
            return collect(existing)
    return values

def add_record():
    values = collect()
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as db:
        db.execute("INSERT INTO records(data,created_at,updated_at) VALUES(?,?,?)",
                   (encode(values), now, now))
    print("Record saved.")

def fetch_records():
    with connect() as db:
        rows = db.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
    return [(r["id"], decode(r["data"])) for r in rows]

def show_records(records=None):
    records = fetch_records() if records is None else records
    if not records:
        print("No records found."); return
    for rid, item in records:
        print(f"\n#{rid}")
        for key, value in item.items(): print(f"  {key}: {value}")

def search_records():
    term = input("Search text: ").strip().casefold()
    if not term: print("Enter a search term."); return
    matches = [(i,d) for i,d in fetch_records()
               if term in " ".join(map(str,d.values())).casefold()]
    show_records(matches)

def edit_record():
    try: rid = int(input("Record ID to edit: "))
    except ValueError: print("ID must be a number."); return
    with connect() as db:
        row = db.execute("SELECT * FROM records WHERE id=?", (rid,)).fetchone()
        if not row: print("Record not found."); return
        values = collect(decode(row["data"]))
        db.execute("UPDATE records SET data=?,updated_at=? WHERE id=?",
                   (encode(values), datetime.now().isoformat(timespec="seconds"), rid))
    print("Record updated.")

def delete_record():
    try: rid = int(input("Record ID to delete: "))
    except ValueError: print("ID must be a number."); return
    confirm = input(f"Delete record #{rid}? Type YES: ")
    if confirm != "YES": print("Cancelled."); return
    with connect() as db:
        cur = db.execute("DELETE FROM records WHERE id=?", (rid,))
    print("Deleted." if cur.rowcount else "Record not found.")

def numeric(value):
    try: return float(str(value).replace(",","").replace("$",""))
    except (ValueError, TypeError): return 0.0

def report():
    rows = fetch_records()
    print(f"\nTotal records: {len(rows)}")
    if APP_KIND in ("expense","finance","budget"):
        amounts = [numeric(d.get("Amount",d.get("Actual amount",0))) for _,d in rows]
        print(f"Total recorded amount: {sum(amounts):,.2f}")
    elif APP_KIND == "inventory":
        qty = sum(numeric(d.get("Quantity",0)) for _,d in rows)
        print(f"Total units in inventory: {qty:g}")
        for rid,d in rows:
            if numeric(d.get("Quantity",0)) <= numeric(d.get("Reorder level",0)):
                print(f"LOW STOCK #{rid}: {d.get('Product name')} ({d.get('Quantity')} left)")
    elif APP_KIND == "student":
        scores = [(numeric(d.get("Score")), numeric(d.get("Maximum score"))) for _,d in rows]
        valid = [(a,b) for a,b in scores if b > 0]
        if valid: print(f"Average percentage: {sum(a/b*100 for a,b in valid)/len(valid):.1f}%")
    elif APP_KIND == "attendance":
        from collections import Counter
        print("Statuses:", dict(Counter(d.get("Status","") for _,d in rows)))
    elif APP_KIND == "finance":
        income = sum(numeric(d.get("Amount")) for _,d in rows if d.get("Type (income/expense)","").lower()=="income")
        expenses = sum(numeric(d.get("Amount")) for _,d in rows if d.get("Type (income/expense)","").lower()=="expense")
        print(f"Income: {income:,.2f} | Expenses: {expenses:,.2f} | Net: {income-expenses:,.2f}")

def export_csv():
    import csv
    path = Path(__file__).with_name(APP_KIND + "_export.csv")
    rows = fetch_records()
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id"] + FIELDS)
        writer.writeheader()
        for rid, data in rows: writer.writerow({"id":rid, **data})
    print(f"Exported {len(rows)} records to {path}")

def specialized():
    if APP_KIND == "password":
        import secrets, string
        try: length = int(input("Password length (8-128): "))
        except ValueError: print("Enter a whole number."); return
        if not 8 <= length <= 128: print("Length must be 8-128."); return
        chars = ""
        if input("Include lowercase? [Y/n]: ").lower() != "n": chars += string.ascii_lowercase
        if input("Include uppercase? [Y/n]: ").lower() != "n": chars += string.ascii_uppercase
        if input("Include digits? [Y/n]: ").lower() != "n": chars += string.digits
        if input("Include symbols? [Y/n]: ").lower() != "n": chars += "!@#$%^&*()-_=+[]{}?"
        if not chars: print("Choose at least one character set."); return
        print("Generated password:", "".join(secrets.choice(chars) for _ in range(length)))
    elif APP_KIND == "converter":
        units = {"m":1,"km":1000,"cm":.01,"mm":.001,"mi":1609.344,"ft":.3048,"in":.0254,
                 "kg":1,"g":.001,"lb":.45359237,"oz":.0283495,"l":1,"ml":.001,
                 "m/s":1,"km/h":1/3.6,"mph":.44704}
        print("Supported compatible units:", ", ".join(units))
        try:
            value=float(input("Value: ")); source=input("From unit: ").strip().lower(); target=input("To unit: ").strip().lower()
            if source not in units or target not in units: raise ValueError("Unknown unit.")
            groups=[{"m","km","cm","mm","mi","ft","in"},{"kg","g","lb","oz"},{"l","ml"},{"m/s","km/h","mph"}]
            if not any({source,target} <= group for group in groups): raise ValueError("Units are not compatible.")
            print(f"Result: {value*units[source]/units[target]:.6g} {target}")
        except ValueError as e: print("Conversion error:",e)
        if input("Convert Celsius/Fahrenheit instead? [y/N]: ").lower()=="y":
            try:
                v=float(input("Temperature: ")); u=input("C or F? ").upper()
                print(f"{(v*9/5+32 if u=='C' else (v-32)*5/9):.2f} {'F' if u=='C' else 'C'}")
            except ValueError: print("Invalid temperature.")
    elif APP_KIND == "weather":
        import urllib.request, urllib.parse, json
        city=input("City: ").strip()
        if not city: print("City is required."); return
        try:
            url="https://geocoding-api.open-meteo.com/v1/search?"+urllib.parse.urlencode({"name":city,"count":1})
            with urllib.request.urlopen(url,timeout=12) as r: loc=json.load(r)
            if not loc.get("results"): print("City not found."); return
            place=loc["results"][0]; lat,lon=place["latitude"],place["longitude"]
            url=f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,wind_speed_10m"
            with urllib.request.urlopen(url,timeout=12) as r: weather=json.load(r)["current"]
            print(f"{place['name']}, {place.get('country','')}: {weather['temperature_2m']}°C, feels like {weather['apparent_temperature']}°C")
            print(f"Humidity {weather['relative_humidity_2m']}% | Wind {weather['wind_speed_10m']} km/h | Precipitation {weather['precipitation']} mm")
        except Exception as e: print("Weather request failed (check internet connection):",e)
    elif APP_KIND == "organizer":
        import shutil
        folder=Path(input("Folder to organize: ").strip()).expanduser()
        if not folder.is_dir(): print("Folder does not exist."); return
        mapping={".jpg":"Images",".jpeg":"Images",".png":"Images",".gif":"Images",".webp":"Images",
                 ".pdf":"Documents",".doc":"Documents",".docx":"Documents",".txt":"Documents",".xlsx":"Documents",
                 ".csv":"Data",".json":"Data",".py":"Code",".js":"Code",".html":"Code",".css":"Code",
                 ".mp3":"Audio",".wav":"Audio",".mp4":"Video",".mov":"Video",".zip":"Archives",".rar":"Archives"}
        moves=[]
        for p in folder.iterdir():
            if p.is_file() and p.resolve()!=Path(__file__).resolve():
                dest=folder/mapping.get(p.suffix.lower(),"Other")/p.name
                moves.append((p,dest))
        dry=input(f"{len(moves)} files found. Preview only? [Y/n]: ").lower()!="n"
        for src,dst in moves:
            print(f"{src.name} -> {dst.parent.name}/{dst.name}")
            if not dry:
                dst.parent.mkdir(exist_ok=True)
                candidate=dst; n=1
                while candidate.exists():
                    candidate=dst.with_name(f"{dst.stem}_{n}{dst.suffix}"); n+=1
                shutil.move(str(src),str(candidate))
        print("Preview complete; no files moved." if dry else "Organization complete.")
    elif APP_KIND == "quiz":
        questions=[("Which keyword defines a function in Python?",["func","def","function","lambda"],1,"The def keyword defines a function."),
                   ("Which type stores key-value pairs?",["list","tuple","dict","set"],2,"A dict maps keys to values."),
                   ("What does len([1,2,3]) return?",["2","3","4","None"],1,"There are three elements."),
                   ("Which block handles exceptions?",["catch","except","error","finally"],1,"except handles matching exceptions.")]
        import random
        random.shuffle(questions); score=0
        for i,(q,opts,answer,why) in enumerate(questions,1):
            print(f"\\n{i}. {q}")
            for j,opt in enumerate(opts,1): print(f" {j}. {opt}")
            try: choice=int(input("Answer (1-4): "))
            except ValueError: choice=0
            if choice-1==answer: print("Correct!"); score+=1
            else: print(f"Incorrect. {why}")
        print(f"Final score: {score}/{len(questions)} ({score/len(questions)*100:.0f}%)")
    elif APP_KIND == "invoice":
        rows=fetch_records(); total=0
        print("\\nINVOICE LINE ITEMS")
        for rid,d in rows:
            qty=numeric(d.get("Quantity")); price=numeric(d.get("Unit price")); line=qty*price; total+=line
            print(f"#{rid} {d.get('Invoice number')} | {d.get('Client')} | {d.get('Description')} | {qty:g} x {price:.2f} = {line:.2f}")
        print(f"TOTAL: {total:.2f}")
    elif APP_KIND == "habit":
        rows=fetch_records()
        if rows:
            completed=sum(1 for _,d in rows if d.get("Completed (yes/no)","").lower() in ("yes","y","true"))
            print(f"Completion rate: {completed/len(rows)*100:.1f}% ({completed}/{len(rows)} logs)")
    elif APP_KIND == "qr":
        try: import qrcode
        except ImportError: print("Install dependency with: python -m pip install qrcode[pil]"); return
        data=prompt_required("Text or URL")
        filename=input("Output PNG filename [qrcode.png]: ").strip() or "qrcode.png"
        if not filename.lower().endswith(".png"): filename += ".png"
        img=qrcode.make(data); img.save(filename); print("QR image saved to",Path(filename).resolve())
    elif APP_KIND == "backup":
        import zipfile
        source=Path(prompt_required("File or folder to back up")).expanduser()
        if not source.exists(): print("Source does not exist."); return
        target=Path(input("Destination ZIP [backup.zip]: ").strip() or "backup.zip").expanduser()
        try:
            with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
                if source.is_file(): z.write(source,source.name)
                else:
                    for p in source.rglob("*"):
                        if p.is_file() and p.resolve()!=target.resolve(): z.write(p,p.relative_to(source.parent))
            with zipfile.ZipFile(target) as z:
                bad=z.testzip()
                if bad: raise RuntimeError("Archive verification failed: "+bad)
            print(f"Backup verified: {target.resolve()} ({len(zipfile.ZipFile(target).namelist())} files)")
        except Exception as e: print("Backup failed:",e)

def self_test():
    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] >= 0
    print(APP_NAME + ": database initialization OK")

def main():
    if "--self-test" in sys.argv: self_test(); return
    print(f"\\n=== {APP_NAME} ===")
    while True:
        print("\\n1 Add / create   2 List   3 Search   4 Edit   5 Delete   6 Report / utility   7 Export CSV   0 Exit")
        choice=input("Select: ").strip()
        try:
            if choice=="1": add_record() if FIELDS else specialized()
            elif choice=="2": show_records()
            elif choice=="3": search_records()
            elif choice=="4":
                if FIELDS: edit_record()
                else: print("This utility has no record editor.")
            elif choice=="5":
                if FIELDS: delete_record()
                else: print("This utility has no records to delete.")
            elif choice=="6": report(); specialized()
            elif choice=="7": export_csv() if FIELDS else print("CSV export is not applicable.")
            elif choice=="0": print("Goodbye."); break
            else: print("Choose one of the listed options.")
        except (sqlite3.Error, OSError) as e: print("Operation failed:",e)

if __name__=="__main__": main()
