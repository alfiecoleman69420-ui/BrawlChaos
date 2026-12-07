
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json, os, pathlib, queue, threading, time, random, re, urllib.request, sys, ctypes, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
VERSION="0.4.2"
REPO="alfiecoleman69420-ui/BrawlChaos"
HOME=pathlib.Path(os.getenv("LOCALAPPDATA",str(pathlib.Path.home())))/"BrawlChaos"
HOME.mkdir(exist_ok=True)
FILE=HOME/"settings.json"
DEFAULT=[dict(enabled=True,event="Gift",match="Rose",count=1,action="Change legend",player=1,macro=""),dict(enabled=True,event="Like",match="",count=100,action="Add CPU",player=0,macro="")]
try: config=json.loads(FILE.read_text())
except Exception: config={"rules":DEFAULT,"presets":{},"username":"","repo":""}
events=queue.Queue(); pending=[]; progress={}; snapshot=[]; seen=set(); client=None; generation=0; guard=None; busy=False; armed=False
def save():
    config["username"]=username.get(); config["repo"]=repo.get()
    FILE.write_text(json.dumps(config,indent=2))
def refresh():
    global snapshot
    tree.delete(*tree.get_children()); snapshot=[]
    for i,r in enumerate(config["rules"]):
        trigger=(r["event"]+" "+r["match"]).strip()
        target=("P"+str(r["player"])+" ") if r["player"] else ""
        tree.insert("", "end",iid=str(i),values=("ON" if r["enabled"] else "OFF",trigger,r["count"],target+r["action"],progress.get(i,0), "Custom sequence" if r["macro"] else ("Lobby auto" if r["action"]=="Add CPU" or (r["action"]=="Change legend" and r["player"]==1) else "Needs setup")))
        if r["enabled"]: snapshot.append({"trigger":trigger,"count":r["count"],"action":target+r["action"],"progress":progress.get(i,0)})
    display.config(state="normal"); display.delete("1.0","end")
    for r in snapshot: display.insert("end",f'{r["count"]} x {r["trigger"]}  →  {r["action"]}   ({r["progress"]}/{r["count"]})\n')
    display.config(state="disabled")
    metrics.set(f"{len(snapshot)} ACTIVE RULES   •   {len(pending)} QUEUED ACTIONS")
    jobs.delete(0,"end")
    for j in pending: jobs.insert("end",j[0])
def log(s):
    logs.insert("end",time.strftime("%H:%M:%S")+"  "+s+"\n"); logs.see("end")
def ingest(kind,name,count,who):
    count=max(0,min(int(count),100000))
    for i,r in enumerate(config["rules"]):
        if not r["enabled"] or r["event"]!=kind: continue
        if kind in ("Gift","Comment") and r["match"] and r["match"].casefold()!=name.casefold(): continue
        n,progress[i]=divmod(progress.get(i,0)+count,r["count"])
        for _ in range(min(n,100,max(0,500-len(pending)))):
            label=f'{who}: {r["action"]}'+(f' (P{r["player"]})' if r["player"] else "")
            pending.append((label,dict(r))); log("Queued "+label)
    refresh()
def pump():
    while True:
        try: item=events.get_nowait()
        except queue.Empty: break
        if item[0]=="status": status.set(item[1]); log(item[1])
        elif item[0]=="update":
            status.set("Update ready"); log("Update downloaded: "+item[1]); update_path.set(item[1]); update_button.configure(state="normal")
        else: ingest(*item)
    root.after(100,pump)
def connect():
    global generation
    user=username.get().strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_.]{1,32}",user): return messagebox.showerror("TikTok","Enter a valid TikTok username")
    if client is not None: return
    generation+=1; token=generation; save(); status.set("Connecting...")
    def worker():
        global client
        try:
            from TikTokLive import TikTokLiveClient
            from TikTokLive.events import ConnectEvent, GiftEvent, LikeEvent, CommentEvent, FollowEvent
            c=TikTokLiveClient(unique_id="@"+user); client=c
            def emit(*args):
                if token==generation: events.put(args)
            @c.on(ConnectEvent)
            async def on_connect(e): emit("status","LIVE connected to @"+user)
            @c.on(GiftEvent)
            async def on_gift(e):
                if getattr(e.gift,"streakable",False) and getattr(e,"streaking",False): return
                emit("Gift",e.gift.name,getattr(e,"repeat_count",1),e.user.unique_id)
            @c.on(LikeEvent)
            async def on_like(e): emit("Like","",e.count,e.user.unique_id)
            @c.on(CommentEvent)
            async def on_comment(e): emit("Comment",e.comment,1,e.user.unique_id)
            @c.on(FollowEvent)
            async def on_follow(e): emit("Follow","",1,e.user.unique_id)
            c.run()
        except Exception as e: events.put(("status","TikTok disconnected: "+str(e)))
        finally: client=None
    threading.Thread(target=worker,daemon=True).start()
def disconnect():
    global generation
    generation+=1
    c=client
    if c:
        try: c.stop()
        except Exception as e: log(str(e))
    status.set("Disconnected")
def edit(new=False):
    selected=tree.selection()
    if not new and not selected: return
    idx=len(config["rules"]) if new else int(selected[0])
    r=dict(DEFAULT[0]) if new else dict(config["rules"][idx])
    w=tk.Toplevel(root); w.title("Configure rule"); w.geometry("560x460"); w.transient(root)
    fields={}
    for key,label,choices in [("event","Trigger type",["Gift","Like","Comment","Follow"]),("match","Gift name / exact comment (blank = any)",None),("count","Required amount",None),("action","Action label",["Change legend","Add CPU","Remove CPU","Change CPU difficulty","Change weapon","Custom challenge"]),("player","Target (0 = lobby)",list(map(str,range(9)))),("macro","Menu sequence: key:enter,wait:0.5,click:100:200",None)]:
        ttk.Label(w,text=label).pack(anchor="w",padx=16,pady=(8,0)); v=tk.StringVar(value=str(r[key])); fields[key]=v
        widget=ttk.Combobox(w,textvariable=v,values=choices) if choices else ttk.Entry(w,textvariable=v)
        widget.pack(fill="x",padx=16)
    enabled=tk.BooleanVar(value=r["enabled"]); ttk.Checkbutton(w,text="Enabled",variable=enabled).pack(anchor="w",padx=16,pady=8)
    def commit():
        try:
            item={k:v.get() for k,v in fields.items()}; item["count"]=int(item["count"]); item["player"]=int(item["player"]); item["enabled"]=enabled.get()
            assert 1<=item["count"]<=100000 and 0<=item["player"]<=8 and item["event"] in ["Gift","Like","Comment","Follow"]
            parse_macro(item["macro"])
        except Exception as e: return messagebox.showerror("Invalid rule",str(e) or "Check the threshold and player.")
        if new: config["rules"].append(item)
        else: config["rules"][idx]=item
        progress.clear(); save(); refresh(); w.destroy()
    ttk.Button(w,text="Save rule",command=commit).pack(pady=8)
def parse_macro(s):
    out=[]
    for part in filter(None,(x.strip() for x in s.split(","))):
        bits=part.split(":")
        if bits[0]=="key" and len(bits)==2 and re.fullmatch(r"[a-z0-9]{1,12}",bits[1]): out.append(("key",bits[1]))
        elif bits[0]=="wait" and len(bits)==2 and 0<=float(bits[1])<=5: out.append(("wait",float(bits[1])))
        elif bits[0]=="click" and len(bits)==3 and all(x.isdigit() for x in bits[1:]): out.append(("click",int(bits[1]),int(bits[2])))
        else: raise ValueError("Invalid menu sequence: "+part)
    if len(out)>30: raise ValueError("Maximum 30 steps")
    return out
def game_focused():
    u=ctypes.windll.user32; b=ctypes.create_unicode_buffer(256); u.GetWindowTextW(u.GetForegroundWindow(),b,256)
    return b.value.strip().lower()=="brawlhalla"
def screen():
    import pyautogui as p
    img=p.screenshot()
    if abs(img.width/img.height-16/9)>.025: raise RuntimeError("Requires a 16:9 fullscreen game")
    return img.resize((1920,1080))
def title_mask(img):
    # Match the bright lettering of the calibrated Couch Party header, not the moving background.
    return tuple(1 if min(img.getpixel((x,y))[:3])>170 else 0 for y in range(99,135,2) for x in range(790,1050,2))
def click_game(x,y):
    if not game_focused(): raise RuntimeError("Game lost focus")
    u=ctypes.windll.user32; u.SetProcessDPIAware(); u.SetCursorPos(round(x*u.GetSystemMetrics(0)/1920),round(y*u.GetSystemMetrics(1)/1080)); u.mouse_event(2,0,0,0,0); time.sleep(.08); u.mouse_event(4,0,0,0,0)
def arm():
    if not messagebox.askyesno("Arm offline lobby automation","Open Brawlhalla Offline Play > Couch Party at 16:9 fullscreen. This only works on the lobby screen. Click Yes, then focus the game within 3 seconds."): return
    def capture():
        global guard,armed
        try:
            if not game_focused(): raise RuntimeError("Brawlhalla not focused")
            img=screen()
            if img.size!=(1920,1080): raise RuntimeError("Built-in actions require 16:9 fullscreen. Use custom menu sequences for other layouts.")
            mask=title_mask(img)
            if sum(mask)<80: raise RuntimeError("Couch Party header not visible")
            guard=mask; armed=True; status.set("OFFLINE AUTOMATION ARMED"); log("Armed calibrated lobby. Actions pause outside this screen.")
        except Exception as e: log("Arm failed: "+str(e))
    root.after(3000,capture)
def disarm():
    global armed
    armed=False; status.set("Automation paused"); log("Disarmed")
def auto_tick():
    global busy
    try:
        if armed and not busy and pending and game_focused():
            img=screen()
            if img.size==(1920,1080):
                now=title_mask(img); same=sum(a==b==1 for a,b in zip(guard,now))/max(1,sum(guard))
                if same>.87 and sum(now)<sum(guard)*1.25:
                    for i,(label,r) in enumerate(pending):
                        if r["macro"]: continue
                        if r["action"]=="Change legend" and r["player"]==1:
                            x=random.choice([400,468,540,610,680,750,820,890,960]); click_game(x,205)
                            pending.pop(i); log("Legend selection sent: "+label); refresh(); break
                        if r["action"]=="Add CPU":
                            # Plus icons have a bright central cross and dark diagonal corners.
                            for y in (219,269,319,369):
                                def cyan(x,yy):
                                    p=img.getpixel((x,yy)); return p[1]>130 and p[2]>130 and p[1]>p[0]+35
                                if all(cyan(x,yy) for x,yy in [(34,y),(34,y-8),(34,y+8),(26,y),(42,y)]) and not any(cyan(x,yy) for x,yy in [(23,y-11),(45,y+11)]):
                                    click_game(34,y); pending.pop(i); log("Add CPU sent: "+label); refresh(); break
                            break
    except Exception as e: log("Automation paused: "+str(e)); disarm()
    root.after(1100,auto_tick)

def execute():
    selected=jobs.curselection()
    if not selected: return
    i=selected[0]; label,r=pending[i]
    steps=parse_macro(r["macro"])
    if not steps: return messagebox.showinfo("Setup needed","Edit this rule and configure its menu sequence first. No game action has been performed.")
    if not messagebox.askyesno("Offline menu only","Open the correct Couch Party menu in Brawlhalla. After clicking Yes you have 3 seconds to focus it. Run this sequence?"): return
    def run():
        try:
            import pyautogui as p
            time.sleep(3)
            for step in steps:
                hwnd=ctypes.windll.user32.GetForegroundWindow(); buf=ctypes.create_unicode_buffer(256); ctypes.windll.user32.GetWindowTextW(hwnd,buf,256)
                if "brawlhalla" not in buf.value.lower(): raise RuntimeError("Brawlhalla not focused; stopped")
                if step[0]=="key": p.press(step[1])
                elif step[0]=="click": p.click(step[1],step[2])
                else: time.sleep(step[1])
            events.put(("status","Menu sequence sent: "+label+" (verify result in game)"))
        except Exception as e: events.put(("status","Sequence stopped: "+str(e)))
    pending.pop(i); refresh(); threading.Thread(target=run,daemon=True).start()
def delete():
    if tree.selection(): config["rules"].pop(int(tree.selection()[0])); progress.clear(); save(); refresh()
def preset_save():
    n=simpledialog.askstring("Preset","Preset name")
    if n: config["presets"][n]=json.loads(json.dumps(config["rules"])); save(); presets["values"]=list(config["presets"])
def preset_load():
    if preset.get() in config["presets"]: config["rules"]=json.loads(json.dumps(config["presets"][preset.get()])); progress.clear(); save(); refresh()
def update():
    name=repo.get().strip()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+",name): return messagebox.showinfo("Updates","Enter the GitHub owner/repository first.")
    save()
    def worker():
        try:
            req=urllib.request.Request("https://api.github.com/repos/"+name+"/releases/latest",headers={"User-Agent":"BrawlChaos"})
            with urllib.request.urlopen(req,timeout=15) as f: data=json.load(f)
            def ver(s): return tuple(int(x) for x in re.findall(r"\d+",s)[:3])
            if ver(data["tag_name"])<=ver(VERSION): events.put(("status","Already up to date")); return
            asset=next(a for a in data["assets"] if a["name"]=="BrawlChaos.exe")
            dest=HOME/("BrawlChaos-"+data["tag_name"].replace("/","_")+".exe")
            with urllib.request.urlopen(asset["browser_download_url"],timeout=60) as f: payload=f.read(150*1024*1024+1)
            if len(payload)>150*1024*1024 or not payload.startswith(b"MZ"): raise ValueError("Invalid update file")
            digest=asset.get("digest")
            if not digest or digest!="sha256:"+hashlib.sha256(payload).hexdigest(): raise ValueError("Update checksum missing or mismatched")
            dest.write_bytes(payload)
            events.put(("update",str(dest)))
        except Exception as e: events.put(("status","Update check failed: "+str(e)))
    threading.Thread(target=worker,daemon=True).start()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/data":
            b=json.dumps(snapshot).encode(); typ="application/json"
        else:
            b=b"""<html><meta charset=utf-8><style>body{background:transparent;color:white;font: bold 24px Arial}div{background:#15152cdd;padding:12px;margin:6px;border-radius:12px}</style><main id=m></main><script>async function tick(){let r=await fetch('/data');let a=await r.json();m.replaceChildren(...a.map(x=>{let d=document.createElement('div');d.textContent=x.count+' x '+x.trigger+' -> '+x.action+' ('+x.progress+'/'+x.count+')';return d}))}tick();setInterval(tick,1000)</script></html>"""; typ="text/html"
        self.send_response(200); self.send_header("Content-Type",typ); self.end_headers(); self.wfile.write(b)
    def log_message(self,*a): pass
ctypes.windll.user32.SetProcessDPIAware()
root=tk.Tk(); root.title("BrawlChaos | LIVE Controller "+VERSION); root.geometry("1180x790"); root.minsize(920,650); root.configure(bg="#111827")
style=ttk.Style(); style.theme_use("clam"); style.configure(".",background="#151e30",foreground="#eef2ff",fieldbackground="#243049"); style.configure("TButton",padding=9,font=("Segoe UI",10,"bold")); style.map("TButton",background=[("active","#364b70")]); style.configure("TNotebook.Tab",padding=(18,10)); style.configure("Treeview.Heading",font=("Segoe UI",10,"bold"),background="#26354d"); style.configure("TLabel",font=("Segoe UI",10)); style.configure("Treeview",background="#151e30",fieldbackground="#151e30",foreground="white",rowheight=28); style.configure("TNotebook",background="#111827")
header=ttk.Frame(root,padding=12); header.pack(fill="x")
ttk.Label(header,text="BRAWLCHAOS  /  LIVE CONTROL",font=("Segoe UI",23,"bold"),foreground="#a7c9ff").pack(side="left")
metrics=tk.StringVar(value=""); status=tk.StringVar(value="Offline test mode"); ttk.Label(header,textvariable=status).pack(side="right")
summary=ttk.Frame(root,padding=(14,8)); summary.pack(fill="x",padx=12); ttk.Label(summary,textvariable=metrics,font=("Segoe UI",13,"bold"),foreground="#8ec5ff").pack(side="left"); ttk.Label(summary,text="OFFLINE COUCH PARTY  •  v"+VERSION).pack(side="right")
bar=ttk.Frame(root,padding=10); bar.pack(fill="x")
username=tk.StringVar(value=config.get("username","")); repo=tk.StringVar(value=config.get("repo") or REPO)
ttk.Label(bar,text="TikTok @").pack(side="left"); ttk.Entry(bar,textvariable=username,width=25).pack(side="left"); ttk.Button(bar,text="Connect LIVE",command=connect).pack(side="left"); ttk.Button(bar,text="Disconnect",command=disconnect).pack(side="left")
update_path=tk.StringVar(value="")
def install_update():
    if not update_path.get(): return
    if messagebox.askyesno("Install update","Close this version and open the downloaded release?"):
        save(); os.startfile(update_path.get()); root.destroy()
update_button=ttk.Button(bar,text="Install update",command=install_update,state="disabled"); update_button.pack(side="right")
ttk.Button(bar,text="Check update",command=update).pack(side="right"); ttk.Entry(bar,textvariable=repo,width=25).pack(side="right"); ttk.Label(bar,text="GitHub repo").pack(side="right")
tabs=ttk.Notebook(root); tabs.pack(fill="both",expand=True,padx=12,pady=8)
rules=ttk.Frame(tabs,padding=12); test=ttk.Frame(tabs,padding=12); overlay=ttk.Frame(tabs,padding=12); tabs.add(rules,text="Rules & presets"); tabs.add(test,text="Test board & action queue"); tabs.add(overlay,text="Viewer display")
tree=ttk.Treeview(rules,columns=("on","trigger","count","action","progress","setup"),show="headings",height=12)
for k,w in zip(tree["columns"],[65,220,90,260,90,150]): tree.heading(k,text=k.title()); tree.column(k,width=w)
tree.pack(fill="both",expand=True); tree.bind("<Double-1>",lambda e:edit())
buttons=ttk.Frame(rules); buttons.pack(fill="x",pady=10)
for label,cmd in [("Add rule",lambda:edit(True)),("Edit rule",edit),("Delete rule",delete),("Save preset",preset_save),("Load preset",preset_load)]: ttk.Button(buttons,text=label,command=cmd).pack(side="left",padx=2)
config["presets"].setdefault("Solo chaos",[dict(x) for x in DEFAULT]); config["presets"].setdefault("Duo chaos",[dict(DEFAULT[0]),dict(DEFAULT[0],match="Heart",player=2),dict(DEFAULT[1])]); preset=tk.StringVar(); presets=ttk.Combobox(buttons,textvariable=preset,values=list(config["presets"]),state="readonly",width=18); presets.pack(side="left")
ttk.Label(rules,text="Built-in P1 legend / Add CPU: arm in the offline lobby. Other actions require a custom menu sequence.").pack(anchor="w")
testbar=ttk.Frame(test); testbar.pack(fill="x")
kind=tk.StringVar(value="Gift"); match=tk.StringVar(value="Rose"); amount=tk.StringVar(value="1")
ttk.Combobox(testbar,textvariable=kind,values=["Gift","Like","Comment","Follow"],width=12,state="readonly").pack(side="left"); ttk.Entry(testbar,textvariable=match,width=20).pack(side="left"); ttk.Entry(testbar,textvariable=amount,width=10).pack(side="left")
def simulate():
    try: ingest(kind.get(),match.get(),int(amount.get()),"TEST")
    except ValueError: messagebox.showerror("Test","Enter a number")
ttk.Button(testbar,text="Simulate event",command=simulate).pack(side="left")
for label,k,m,n in [("+100 likes","Like","",100),("Rose","Gift","Rose",1),("Follow","Follow","",1)]: ttk.Button(testbar,text=label,command=lambda k=k,m=m,n=n:ingest(k,m,n,"TEST")).pack(side="left")
ttk.Label(test,text="Pending actions (select one to apply)").pack(anchor="w",pady=8)
jobs=tk.Listbox(test,bg="#243049",fg="white",height=10); jobs.pack(fill="both",expand=True)
ttk.Button(test,text="Apply selected in offline game menu",command=execute).pack(pady=5)
controls=ttk.Frame(test); controls.pack(fill="x",pady=5)
ttk.Button(controls,text="Arm offline lobby",command=arm).pack(side="left"); ttk.Button(controls,text="Disarm",command=disarm).pack(side="left"); ttk.Button(controls,text="Clear queue",command=lambda:(pending.clear(),refresh())).pack(side="right")
logs=tk.Text(test,bg="#182235",fg="white",height=7); logs.pack(fill="both",expand=True,pady=8)
ttk.Label(overlay,text="Enabled rules only • OBS browser source: http://127.0.0.1:8765",font=("Segoe UI",13)).pack(anchor="w")
display=tk.Text(overlay,bg="#151e30",fg="white",font=("Segoe UI",18),height=15); display.pack(fill="both",expand=True,pady=12)
try: server=ThreadingHTTPServer(("127.0.0.1",8765),Handler); threading.Thread(target=server.serve_forever,daemon=True).start()
except OSError: log("Overlay port unavailable")
refresh(); pump(); root.after(1100,auto_tick)
root.protocol("WM_DELETE_WINDOW",lambda:(save(),root.destroy()))
if "--self-test" in sys.argv:
    config["rules"]=[dict(x) for x in DEFAULT]; progress.clear(); pending.clear()
    ingest("Like","",99,"TEST"); assert len(pending)==0
    ingest("Like","",1,"TEST"); assert len(pending)==1
    ingest("Gift","Rose",3,"TEST"); assert len(pending)==4
    config["rules"][0]["enabled"]=False; refresh(); assert len(snapshot)==1
    print("PASS: thresholds, gifts, queue and disabled display"); root.destroy()
else:
    if repo.get(): root.after(1500,update)
    root.mainloop()
