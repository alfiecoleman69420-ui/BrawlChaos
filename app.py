
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json, os, pathlib, queue, threading, time, random, re, urllib.request, sys, ctypes, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
VERSION="0.6.4"
REPO="alfiecoleman69420-ui/BrawlChaos"
HOME=pathlib.Path(os.getenv("LOCALAPPDATA",str(pathlib.Path.home())))/"BrawlChaos"
HOME.mkdir(exist_ok=True)
FILE=HOME/"settings.json"
LOBBY_KEYS={"Confirm legend / start": "c", "Open match settings":"x", "Open party manager":"v", "Toggle favorite":"i"}
DIRECT={"Give weapon 1":("weapon",1),"Give weapon 2":("weapon",2),"Damage +50":("damage",50),"Heal 50":("damage",-50),"Reset damage":("set_damage",0),"Low gravity":("gravity",1),"Normal gravity":("gravity",3.75),"High gravity":("gravity",8),"Give life":("lives",1),"Remove life":("lives",-1),"Launch player":("launch",80)}
DIRECT.update({"Change legend":("legend",1),"Add CPU":("add_cpu",1),"Remove CPU":("remove_cpu",1),"CPU easy":("difficulty",4),"CPU medium":("difficulty",5),"CPU hard":("difficulty",6),"Give random gadget":("gadget",1)})
DIRECT.update({"Reverse controls 10s":("reverse",10),"Disable attacks 10s":("no_attack",10),"Freeze controls 5s":("freeze",5),"Force jump":("jump",0.2),"Force light attack":("light",0.2),"Force heavy attack":("heavy",0.2),"Force dodge":("dodge",0.2),"Force left 3s":("left",3),"Force right 3s":("right",3),"Restore controls":("restore_controls",1)})
ACTIONS=list(DIRECT)
TIMED={"reverse","no_attack","freeze","jump","light","heavy","dodge","left","right"}
def duration_value(r):
    action,value=DIRECT[r["action"]]
    if action in TIMED and str(r.get("duration","")).strip():
        value=float(r["duration"])
        if not 0.1<=value<=30: raise ValueError("Duration must be 0.1–30 seconds")
    return value
def action_label(r):
    action=r["action"]
    if action in DIRECT and DIRECT[action][0] in TIMED:
        return re.sub(r" \d+s$","",action)+f" ({duration_value(r):g}s)"
    return action

DEFAULT=[dict(enabled=True,event="Gift",match="Rose",count=1,action="Damage +50",player=1,macro=""),dict(enabled=True,event="Like",match="",count=100,action="Give weapon 1",player=1,macro="")]
try: config=json.loads(FILE.read_text())
except Exception: config={"rules":DEFAULT,"presets":{},"username":"","repo":""}
events=queue.Queue(); pending=[]; progress={}; snapshot=[]; seen=set(); client=None; generation=0; guard=None; busy=False; armed=False
def save():
    config["username"]=username.get(); config["repo"]=repo.get()
    FILE.write_text(json.dumps(config,indent=2))
def refresh():
    global snapshot
    selected=tree.selection(); tree.delete(*tree.get_children()); snapshot=[]
    for i,r in enumerate(config["rules"]):
        trigger=(r["event"]+" "+r["match"]).strip()
        target=("P"+str(r["player"])+" ") if r["player"] else ""
        tree.insert("", "end",iid=str(i),values=("ON" if r["enabled"] else "OFF",trigger,r["count"],target+action_label(r),progress.get(i,0), "Direct offline"),tags=("enabled" if r["enabled"] else "disabled",))
        if r["enabled"]: snapshot.append({"trigger":trigger,"count":r["count"],"action":target+action_label(r),"progress":progress.get(i,0)})
    if selected and tree.exists(selected[0]): tree.selection_set(selected[0])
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
    w=tk.Toplevel(root); w.title("Configure rule"); w.geometry("600x590"); w.configure(bg="#101827"); w.transient(root)
    fields={}
    for key,label,choices in [("event","Trigger type",["Gift","Like","Comment","Follow"]),("match","Gift name / exact comment (blank = any)",None),("count","Required amount",None),("action","Action label",ACTIONS),("player","Target player",list(map(str,range(1,9)))),("duration","Effect duration in seconds (0.1–30; blank = default)",None)]:
        ttk.Label(w,text=label).pack(anchor="w",padx=16,pady=(8,0)); v=tk.StringVar(value=str(r.get(key,""))); fields[key]=v
        widget=ttk.Combobox(w,textvariable=v,values=choices,state="readonly") if choices else ttk.Entry(w,textvariable=v)
        widget.pack(fill="x",padx=16)
    enabled=tk.BooleanVar(value=r["enabled"]); ttk.Checkbutton(w,text="Enabled",variable=enabled).pack(anchor="w",padx=16,pady=8)
    def commit():
        try:
            item={k:v.get() for k,v in fields.items()}; item["count"]=int(item["count"]); item["player"]=int(item["player"]); item["enabled"]=enabled.get()
            assert 1<=item["count"]<=100000 and 1<=item["player"]<=8 and item["event"] in ["Gift","Like","Comment","Follow"]
            item["macro"]=""
            duration_value(item)
        except Exception as e: return messagebox.showerror("Invalid rule",str(e) or "Check the threshold and player.")
        if new: config["rules"].append(item)
        else: config["rules"][idx]=item
        progress.clear(); save(); refresh(); w.destroy()
    ttk.Label(w,text="Direct actions require player 1-8 and the custom offline Bifrost client.",wraplength=550).pack(padx=16,pady=6)
    ttk.Button(w,text="Save rule",command=commit,style="Accent.TButton").pack(pady=8)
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
    global armed
    if game_mode.get()!="bifrost":
        return messagebox.showinfo("Offline only","Select Bifrost in Game Setup.")
    armed=True; status.set("OFFLINE COMMAND BRIDGE ARMED"); log("Direct commands armed; no menu automation.")
def disarm():
    global armed
    armed=False; status.set("Automation paused"); log("Disarmed")
inflight=None
def auto_tick():
    global inflight
    try:
        if inflight:
            ident,label,started=inflight
            result=HOME/"result.json"
            if result.exists():
                try:
                    data=json.loads(result.read_text())
                    if data.get("id")==ident:
                        log(("Applied: " if data.get("ok") else "Rejected: ")+label+" "+str(data)); inflight=None
                except (OSError,ValueError): pass
            if inflight and time.monotonic()-started>5:
                (HOME/"command.json").unlink(missing_ok=True)
                log("No active offline match / command timed out: "+label); inflight=None
        if not inflight and pending and game_mode.get()=="bifrost" and armed:
            send_direct(0)
    except Exception as e: log("Bridge error: "+str(e))
    root.after(200,auto_tick)

def send_direct(i):
    global inflight
    if inflight: return
    if game_mode.get()!="bifrost": return
    label,r=pending[i]
    if r["action"] not in DIRECT:
        pending.pop(i); log("Unsupported legacy action: "+label); refresh(); return
    if not 1<=int(r["player"])<=8:
        pending.pop(i); log("Select player 1-8: "+label); refresh(); return
    action,value=DIRECT[r["action"]]
    value=duration_value(r)
    import uuid
    ident=uuid.uuid4().hex
    temp=HOME/"command.tmp"
    temp.write_text(json.dumps(dict(id=ident,action=action,value=value,player=int(r["player"]))))
    os.replace(temp,HOME/"command.json")
    inflight=(ident,label,time.monotonic()); pending.pop(i); refresh()
def execute():
    sel=jobs.curselection()
    if sel: send_direct(sel[0])
def test_rule():
    if not tree.selection(): return messagebox.showinfo("Test rule","Select a rule first.")
    r=config["rules"][int(tree.selection()[0])]
    if not r["enabled"]: return messagebox.showinfo("Test rule","Enable this rule before testing.")
    if len(pending)>=500: return messagebox.showwarning("Queue full","Clear the queue before testing.")
    pending.append(("TEST: "+r["action"]+(f" (P{r['player']})" if r["player"] else ""),dict(r)))
    log("Manual rule test queued; event counters unchanged."); refresh(); tabs.select(test)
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
style=ttk.Style(); style.theme_use("clam")
BG="#0b1020"; PANEL="#151e30"; BORDER="#27354d"; FG="#e8eef9"; MUTED="#93a4bd"; ACC="#6c5ce7"
root.configure(bg=BG); root.geometry("1280x820")
style.configure(".",background=BG,foreground=FG,fieldbackground=PANEL,font=("Segoe UI",10),bordercolor=BORDER,lightcolor=BORDER,darkcolor=BORDER)
style.configure("TFrame",background=BG); style.configure("Panel.TFrame",background=PANEL)
style.configure("TLabel",background=BG,foreground=FG); style.configure("Muted.TLabel",foreground=MUTED); style.configure("Title.TLabel",font=("Segoe UI",20,"bold"))
style.configure("TButton",background=PANEL,foreground=FG,padding=(13,9),borderwidth=1,relief="flat"); style.map("TButton",background=[("active","#293751")],foreground=[("disabled","#64748b")])
style.configure("Accent.TButton",background=ACC,foreground="white",borderwidth=0); style.map("Accent.TButton",background=[("active","#8174ed")])
style.configure("TEntry",padding=8); style.configure("TCombobox",padding=7,arrowsize=15); style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",FG)])
style.configure("TNotebook",background=BG,borderwidth=0); style.configure("TNotebook.Tab",background=PANEL,foreground=MUTED,padding=(22,12),borderwidth=0,font=("Segoe UI",11,"bold")); style.map("TNotebook.Tab",background=[("selected",ACC),("active","#27354d")],foreground=[("selected","white")])
style.configure("Treeview",background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=46,borderwidth=0,font=("Segoe UI",11)); style.configure("Treeview.Heading",font=("Segoe UI",10,"bold"),background="#202b40",foreground=MUTED,padding=10,relief="flat"); style.map("Treeview",background=[("selected","#3c3675")],foreground=[("selected","white")])
header=ttk.Frame(root,padding=(24,18)); header.pack(fill="x")
brand=ttk.Frame(header); brand.pack(side="left"); ttk.Label(brand,text="BRAWL / CHAOS",font=("Segoe UI",25,"bold"),foreground="#b4aaff").pack(anchor="w"); ttk.Label(brand,text="CREATOR CONTROL STUDIO     /     OFFLINE COUCH PARTY",style="Muted.TLabel").pack(anchor="w")
status=tk.StringVar(value="Offline test mode"); ttk.Label(header,textvariable=status,foreground="#7ee7b5",font=("Segoe UI",11,"bold")).pack(side="right")
bar=ttk.Frame(root,padding=(24,4)); bar.pack(fill="x")
username=tk.StringVar(value=config.get("username","")); repo=tk.StringVar(value=config.get("repo") or REPO)
ttk.Label(bar,text="TIKTOK LIVE  @",style="Muted.TLabel").pack(side="left"); ttk.Entry(bar,textvariable=username,width=24).pack(side="left",padx=8); ttk.Button(bar,text="Connect",command=connect,style="Accent.TButton").pack(side="left",padx=4); ttk.Button(bar,text="Disconnect",command=disconnect).pack(side="left")
update_path=tk.StringVar(value="")
def install_update():
    if not update_path.get(): return
    if messagebox.askyesno("Install update","Close this version and open the downloaded release?"):
        save(); os.startfile(update_path.get()); root.destroy()
update_button=ttk.Button(bar,text="Install update",command=install_update,state="disabled"); update_button.pack(side="right",padx=4)
ttk.Button(bar,text="Check update",command=update).pack(side="right"); ttk.Label(bar,text="v"+VERSION,style="Muted.TLabel").pack(side="right",padx=12)
metrics=tk.StringVar(value=""); summary=ttk.Frame(root,padding=(24,16)); summary.pack(fill="x"); ttk.Label(summary,textvariable=metrics,font=("Segoe UI",14,"bold"),foreground="#b4aaff").pack(side="left"); ttk.Label(summary,text="LOCAL AUTOMATION  /  SAFE LOBBY MODE",style="Muted.TLabel").pack(side="right")
tabs=ttk.Notebook(root); tabs.pack(fill="both",expand=True,padx=24,pady=(0,18))
rules=ttk.Frame(tabs,padding=16); test=ttk.Frame(tabs,padding=16); overlay=ttk.Frame(tabs,padding=16); tabs.add(rules,text="01  Rules & presets"); tabs.add(test,text="02  Test lab"); tabs.add(overlay,text="03  Stream overlay")
ttk.Label(rules,text="Viewer interactions",style="Title.TLabel").pack(anchor="w"); ttk.Label(rules,text="Connect audience events to game actions. Select any rule to edit or test it.",style="Muted.TLabel").pack(anchor="w",pady=(2,14))
buttons=ttk.Frame(rules); buttons.pack(fill="x",pady=(0,10))
for label,cmd in [("+ New rule",lambda:edit(True)),("Test selected",test_rule),("Edit rule",edit),("Delete",delete)]: ttk.Button(buttons,text=label,command=cmd,style="Accent.TButton" if label in ("+ New rule","Test selected") else "TButton").pack(side="left",padx=(0,6))
preset=tk.StringVar(); config["presets"].setdefault("Solo chaos",[dict(x) for x in DEFAULT]); config["presets"].setdefault("Duo chaos",[dict(DEFAULT[0]),dict(DEFAULT[0],match="Heart",player=2),dict(DEFAULT[1])])
ttk.Button(buttons,text="Load",command=preset_load).pack(side="right"); ttk.Button(buttons,text="Save preset",command=preset_save).pack(side="right",padx=4); presets=ttk.Combobox(buttons,textvariable=preset,values=list(config["presets"]),state="readonly",width=15); presets.pack(side="right",padx=4)
tree=ttk.Treeview(rules,columns=("on","trigger","count","action","progress","setup"),show="headings",height=8)
for k,w in zip(tree["columns"],[65,190,75,260,80,145]): tree.heading(k,text=k.title()); tree.column(k,width=w,minwidth=55)
tree.tag_configure("enabled",foreground="#e8eef9"); tree.tag_configure("disabled",foreground="#73829c")
tree.pack(fill="both",expand=True); tree.bind("<Double-1>",lambda e:edit())
ttk.Label(rules,text="LOBBY AUTO = built-in input  •  NEEDS SEQUENCE = configure your own inputs  •  No game memory modifications",style="Muted.TLabel").pack(anchor="w",pady=(12,0))
ttk.Label(test,text="Test lab",style="Title.TLabel").pack(anchor="w"); ttk.Label(test,text="Fire simulated viewer events or queue an individual rule from the dashboard.",style="Muted.TLabel").pack(anchor="w",pady=(2,12))
testbar=ttk.Frame(test); testbar.pack(fill="x")
kind=tk.StringVar(value="Gift"); match=tk.StringVar(value="Rose"); amount=tk.StringVar(value="1")
for label,var,opts,width in [("EVENT",kind,["Gift","Like","Comment","Follow"],12),("MATCH",match,None,18),("AMOUNT",amount,None,8)]:
    f=ttk.Frame(testbar); f.pack(side="left",padx=(0,8)); ttk.Label(f,text=label,style="Muted.TLabel").pack(anchor="w"); (ttk.Combobox(f,textvariable=var,values=opts,width=width,state="readonly") if opts else ttk.Entry(f,textvariable=var,width=width)).pack()
def simulate():
    try: ingest(kind.get(),match.get(),int(amount.get()),"TEST")
    except ValueError: messagebox.showerror("Test","Enter a number")
ttk.Button(testbar,text="Simulate event",command=simulate,style="Accent.TButton").pack(side="left",anchor="s",padx=5)
for label,k,m,n in [("+100 likes","Like","",100),("Rose","Gift","Rose",1),("Follow","Follow","",1)]: ttk.Button(testbar,text=label,command=lambda k=k,m=m,n=n:ingest(k,m,n,"TEST")).pack(side="left",anchor="s",padx=3)
controls=ttk.Frame(test); controls.pack(fill="x",pady=(16,8))
ttk.Label(controls,text="ACTION QUEUE",font=("Segoe UI",11,"bold")).pack(side="left")
ttk.Button(controls,text="Arm lobby",command=arm,style="Accent.TButton").pack(side="right"); ttk.Button(controls,text="Disarm",command=disarm).pack(side="right",padx=4); ttk.Button(controls,text="Clear queue",command=lambda:(pending.clear(),refresh())).pack(side="right")
jobs=tk.Listbox(test,bg=PANEL,fg=FG,selectbackground="#3c3675",height=5,relief="flat",highlightthickness=0,font=("Segoe UI",11)); jobs.pack(fill="both",expand=True)
ttk.Button(test,text="Run selected action",command=execute).pack(anchor="e",pady=6)
ttk.Label(test,text="ACTIVITY LOG",style="Muted.TLabel").pack(anchor="w")
logs=tk.Text(test,bg=PANEL,fg="#a7bddc",height=6,relief="flat",highlightthickness=0,font=("Consolas",10)); logs.pack(fill="both",expand=True,pady=6)
ttk.Label(overlay,text="Live viewer display",style="Title.TLabel").pack(anchor="w"); ttk.Label(overlay,text="Add this URL as an OBS browser source. Only enabled rules appear.",style="Muted.TLabel").pack(anchor="w",pady=6)
def copy_overlay():
    root.clipboard_clear(); root.clipboard_append("http://127.0.0.1:8765"); status.set("Overlay URL copied")
ttk.Button(overlay,text="Copy OBS URL  •  localhost:8765",command=copy_overlay,style="Accent.TButton").pack(anchor="w",pady=8)
display=tk.Text(overlay,bg=PANEL,fg=FG,font=("Segoe UI",19,"bold"),height=12,relief="flat",padx=22,pady=22,highlightthickness=0); display.pack(fill="both",expand=True,pady=12)
game_settings=ttk.Frame(tabs,padding=16); tabs.add(game_settings,text="04  Game setup")
ttk.Label(game_settings,text="Game installation",style="Title.TLabel").pack(anchor="w")
ttk.Label(game_settings,text="Keep the original Steam game untouched. Install Bifrost into its own folder using Bifrost Studio.",wraplength=850,style="Muted.TLabel").pack(anchor="w",pady=8)
game_mode=tk.StringVar(value=config.get("game_mode","vanilla"))
def choose_game():
    config["game_mode"]=game_mode.get(); save(); setup_status.set("Selected: "+game_mode.get())
for val,label in [("vanilla","Normal Steam Brawlhalla"),("bifrost","Separate Bifrost client (private matches only)")]:
    ttk.Radiobutton(game_settings,text=label,value=val,variable=game_mode,command=choose_game).pack(anchor="w",pady=6)
setup_status=tk.StringVar(value="Selected: "+game_mode.get())
ttk.Label(game_settings,textvariable=setup_status).pack(anchor="w",pady=6)
def studio_open():
    candidates=[HOME/"BifrostStudio.exe",pathlib.Path(sys.executable).parent/"BifrostStudio.exe",pathlib.Path.home()/"Desktop"/"BrawlChaos"/"BifrostStudio.exe"]
    for p in candidates:
        if p.is_file(): os.startfile(str(p)); return
    setup_status.set("Downloading verified Bifrost Studio...")
    def worker():
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/Saorax/bifrost-app/releases/latest",headers={"User-Agent":"BrawlChaos"}),timeout=20) as f: release=json.load(f)
            a=next(x for x in release["assets"] if x["name"]=="BifrostStudio.exe")
            with urllib.request.urlopen(a["browser_download_url"],timeout=120) as f: data=f.read(160*1024*1024+1)
            if len(data)>160*1024*1024 or not data.startswith(b"MZ") or a.get("digest")!="sha256:"+hashlib.sha256(data).hexdigest(): raise ValueError("Installer verification failed")
            p=HOME/"BifrostStudio.exe"; p.write_bytes(data); os.startfile(str(p)); events.put(("status","Bifrost Studio opened. Choose its own folder."))
        except Exception as e: events.put(("status","Bifrost Studio failed: "+str(e)))
    threading.Thread(target=worker,daemon=True).start()
CHAOS_SOURCE="package bh.platform;\nclass ChaosBridge {\n static var effects:Map<Int,Array<{kind:String,until:Float}>> = new Map();\n public static function transform(input:PlayerInput,bits:UInt):UInt {\n  if(input==null || input.owner==null || input.owner.IsPlayingOnline() || OnlineTraining.active || !Platform.matchRunning || input.mPlayerEnt==null) return bits;\n  var id=Std.int(input.mPlayerEnt.mEntID);\n  var list=effects.get(id);\n  if(list==null)return bits;\n  var now=haxe.Timer.stamp();\n  var keep=[];\n  for(effect in list){\n   if(effect.until<=now)continue;\n   keep.push(effect);\n   switch(effect.kind){\n    case \"reverse\": var old=bits; bits &= ~(Commands.INPUT_LEFT|Commands.INPUT_RIGHT); if((old & Commands.INPUT_LEFT)!=0)bits|=Commands.INPUT_RIGHT; if((old & Commands.INPUT_RIGHT)!=0)bits|=Commands.INPUT_LEFT;\n    case \"no_attack\": bits &= ~(Commands.INPUT_LIGHT|Commands.INPUT_SWINGUP|Commands.var_11391);\n    case \"freeze\": bits=0;\n    case \"jump\": bits|=Commands.INPUT_JUMP;\n    case \"light\": bits|=Commands.INPUT_LIGHT;\n    case \"heavy\": bits|=Commands.INPUT_SWINGUP;\n    case \"dodge\": bits|=Commands.INPUT_DODGE;\n    case \"left\": bits=(bits & ~Commands.INPUT_RIGHT)|Commands.INPUT_LEFT;\n    case \"right\": bits=(bits & ~Commands.INPUT_LEFT)|Commands.INPUT_RIGHT;\n   }\n  }\n  effects.set(id,keep);\n  return bits;\n }\n static var last:Float = 0;\n static var dir:String;\n public static function init():Void {\n  dir = Sys.getEnv(\"LOCALAPPDATA\") + \"/BrawlChaos\";\n  if (!sys.FileSystem.exists(dir)) sys.FileSystem.createDirectory(dir);\n  Hooks.simulationFrame.add(tick); Hooks.matchStarted.add(function(){effects.clear();});\n }\n static function tick(core:GameCore):Void {\n  if (!Platform.matchRunning || core == null || core.IsPlayingOnline() || OnlineTraining.active) return;\n  var now = haxe.Timer.stamp();\n  if (now-last < 0.1) return;\n  last=now;\n  var path=dir+\"/command.json\";\n  if (!sys.FileSystem.exists(path)) return;\n  var id=\"unknown\";\n  try {\n   var raw=sys.io.File.getContent(path);\n   sys.FileSystem.deleteFile(path);\n   var c:Dynamic=haxe.Json.parse(raw);\n   id=Std.string(c.id);\n   var n=Std.int(c.player)-1;\n   if(n<0 || n>=core.mEntities.length) throw \"invalid player\";\n   var e:Entity=core.mEntities[n];\n   if(e==null) throw \"no player\";\n   var v:Float=Std.parseFloat(Std.string(c.value));\n   if(Math.isNaN(v)) throw \"invalid value\";\n   switch (Std.string(c.action)) {\n    case \"damage\": e.mCurrHP=Math.max(0,Math.min(700,e.mCurrHP+v));\n    case \"set_damage\": e.mCurrHP=Math.max(0,Math.min(700,v));\n    case \"gravity\": e.mGravity=Math.max(0,Math.min(20,v));\n    case \"lives\": \n     if (!core.mGameSettings.IsStockMode()) throw \"requires stock mode\";\n     e.mCurrLives=Std.int(Math.max(1,Math.min(99,e.mCurrLives+v)));\n    case \"launch\": e.set_mVelocityY(-Math.max(0,Math.min(200,v)));\n    case \"weapon\":\n     var item=ItemType.GetItemByName(v==2 ? e.mHeroType.mBaseWeapon2 : e.mHeroType.mBaseWeapon1);\n     if(item==null) throw \"missing weapon\";\n     e.mCombatState.EquipItem(core.mServerTimeLastTick,new ItemData(item,0,0,e.mEntID));\n     e.method_5704(core.mServerTimeLastTick);\n    case \"difficulty\":\n     if(e.mBrain==null) throw \"target must be CPU\";\n     e.mBrain.mDifficulty=Std.int(Math.max(1,Math.min(6,v)));\n     e.mBrain.InitializeDifficulty();\n    case \"legend\":\n     var hero=HeroType.var_10844[Std.random(HeroType.var_10844.length)];\n     if(hero==null || hero.var_10718==null) throw \"invalid hero\";\n     var costume=hero.var_10718;\n     e.InterruptActivePower();\n     if(e.mCombatState.mEquippedItem!=null){e.mCombatState.mEquippedItem.DestroyItemData(); e.mCombatState.mEquippedItem=null;}\n     RenderCache.DumpEntCache(e.mEntID);\n     e.LoadHeroType(hero,0);\n     e.AssignCostume(costume,ColorSchemeType.NO_COLOR_SCHEME);\n     e.AssignWeaponSkin(0,costume);\n     e.ResetGfxType();\n     var hd=e.mHeroDataList[0];\n     hd.var_12052=HeroType.method_2106(hero.var_12393,0);\n     hd.mCostumeID=costume.mCostumeID;\n     hd.mRuneIndex=0;\n     hd.mWeaponSkinValues=0;\n     e.method_4745();\n     e.CacheHeadGfxTypes();\n     ScreenManager.screenHUD.FlagEntityAsDirty(e);\n    case \"gadget\":\n     var gad=ItemType.gSpawnableGadgets[Std.random(ItemType.gSpawnableGadgets.length)];\n     if(gad==null) throw \"missing gadget\";\n     e.mCombatState.EquipItem(core.mServerTimeLastTick,new ItemData(gad,0,0,e.mEntID));\n     e.method_5704(core.mServerTimeLastTick);\n    case \"add_cpu\":\n     if(core.mEntities.length>=8) throw \"maximum players\";\n     var hero=HeroType.var_10844[Std.random(HeroType.var_10844.length)];\n     if(hero==null || hero.var_10718==null) throw \"invalid hero\";\n     var pd=new PlayerData();\n     pd.mHeroData.var_12052=HeroType.method_5732(hero,null);\n     pd.mHeroData.mCostumeID=hero.var_10718.mCostumeID;\n     pd.mBotDifficulty=5;\n     var bot=Entity.method_2253(core,\"Chaos CPU\",++GameCore.mEntIdCounter,Entity.PLAYER | Entity.BOT | Entity.LOCAL,pd);\n     pd.DestroyPlayerData();\n     core.AddEntityToGame(bot,null);\n    case \"remove_cpu\":\n     if(e.mBrain==null) throw \"target must be CPU\";\n     e.Eliminate(core.mServerTimeLastTick);\n    case \"reverse\",\"no_attack\",\"freeze\",\"jump\",\"light\",\"heavy\",\"dodge\",\"left\",\"right\":\n     var key=Std.int(e.mEntID);\n     var kind=Std.string(c.action);\n     var list=effects.get(key);\n     if(list==null)list=[];\n     list=[for (effect in list) if(effect.kind!=kind) effect];\n     list.push({kind:kind,until:haxe.Timer.stamp()+Math.max(0.1,Math.min(30,v))});\n     effects.set(key,list);\n    case \"restore_controls\": effects.remove(Std.int(e.mEntID));\n    default: throw \"unsupported action\";\n   }\n   sys.io.File.saveContent(dir+\"/result.json\",haxe.Json.stringify({id:id,ok:true,action:c.action,player:c.player,damage:e.mCurrHP,lives:e.mCurrLives,gravity:e.mGravity}));\n  } catch(err:Dynamic) {\n   sys.io.File.saveContent(dir+\"/result.json\",haxe.Json.stringify({id:id,ok:false,error:Std.string(err)}));\n  }\n }\n}"

def install_chaos_engine():
    import subprocess, shutil, hashlib
    base=pathlib.Path(os.environ["LOCALAPPDATA"])/"Bifrost"
    work=base/"Build"/"Work"/"engine-build"
    engine=base/"Engine"
    if not messagebox.askyesno("Install Chaos engine","Close Brawlhalla first. This builds the custom offline engine from your locally installed Bifrost files. Continue?"): return
    def worker():
        try:
            processes=subprocess.check_output(["tasklist","/FO","CSV","/NH"],text=True,creationflags=0x08000000)
            if re.search(r'^"(Brawlhalla|hl)\.exe"',processes,re.I|re.M): raise RuntimeError("Close Brawlhalla before installing.")
            meta=json.loads((engine/"bifrost-engine.json").read_text(encoding="utf-8-sig"))
            game=pathlib.Path(meta["game"]).resolve()
            if meta.get("version")!="11.01.36" or meta.get("mode")!="bifrost": raise RuntimeError("Install Bifrost for 11.01.36 first.")
            if "common" in [x.lower() for x in game.parts]: raise RuntimeError("Use a separate game folder, not Steam's normal installation.")
            sources=work/"bifrost-src"
            compiler=base/"Build"/"Kit"/"engine"/"tools"/"haxe"/"haxe.exe"
            if not compiler.is_file(): raise RuntimeError("Bifrost build kit missing. Build the game in Bifrost Studio first.")
            platform=sources/"bh"/"platform"/"Platform.hx"; player=sources/"PlayerInput.hx"
            patches=[(platform,"OnlineTraining.init();","OnlineTraining.init(); ChaosBridge.init();"),(player,"if(_loc7_ != var_14079)","_loc7_ = bh.platform.ChaosBridge.transform(this,_loc7_);\n         if(_loc7_ != var_14079)")]
            for path,old,new in patches:
                s=path.read_text(encoding="utf-8-sig")
                if new not in s and s.count(old)!=1: raise RuntimeError("Unsupported source layout: "+path.name)
            for path,old,new in patches:
                s=path.read_text(encoding="utf-8-sig")
                if new not in s:
                    backup=path.with_suffix(".hx.chaos-original")
                    if not backup.exists(): shutil.copy2(path,backup)
                    path.write_text(s.replace(old,new,1),encoding="utf-8")
            (sources/"bh"/"platform"/"ChaosBridge.hx").write_text(CHAOS_SOURCE,encoding="utf-8")
            for renderer in ("dx11","dx12"):
                events.put(("status","Building "+renderer+" engine..."))
                cmd=[str(compiler),"build-"+renderer+".hxml"]
                result=subprocess.run(cmd,cwd=work,capture_output=True,text=True,creationflags=0x08000000,timeout=600)
                if result.returncode: raise RuntimeError(result.stderr[-1500:] or result.stdout[-1500:])
            for renderer in ("dx11","dx12"):
                name="game-"+renderer+".hl"; src=work/"bin"/name; dst=engine/"bin"/name
                if not src.is_file() or src.stat().st_size<100000: raise RuntimeError("Missing compiled engine")
                backup=dst.with_suffix(".hl.chaos-original")
                if not backup.exists(): shutil.copy2(dst,backup)
                tmp=dst.with_suffix(".hl.tmp"); shutil.copy2(src,tmp); os.replace(tmp,dst)
            events.put(("status","Chaos engine installed. Launch offline Couch Party."))
        except Exception as e: events.put(("status","Engine install failed: "+str(e)))
    threading.Thread(target=worker,daemon=True).start()

def launch_selected():
    if game_mode.get()=="vanilla":
        os.startfile("steam://rungameid/291550")
    else:
        p=pathlib.Path(os.environ["LOCALAPPDATA"])/"Bifrost"/"Game"/"Brawlhalla.exe"
        try:
            meta=json.loads((pathlib.Path(os.environ["LOCALAPPDATA"])/"Bifrost"/"Engine"/"bifrost-engine.json").read_text(encoding="utf-8-sig")); candidate=pathlib.Path(meta["game"])/"Brawlhalla.exe"
            if candidate.is_file() and "common" not in [x.lower() for x in candidate.parts]: p=candidate
        except Exception: pass
        if not p.is_file():
            p=pathlib.Path(os.environ.get("ProgramFiles(x86)","C:/Program Files (x86)"))/"Steam/steamapps/content/app_291550/depot_291551/Brawlhalla.exe"
        if not p.is_file(): return messagebox.showinfo("Install Bifrost","Use Install / remove Bifrost first, and choose its own folder.")
        import subprocess
        subprocess.Popen([str(p)],cwd=str(p.parent))
ttk.Button(game_settings,text="Launch selected game",command=launch_selected,style="Accent.TButton").pack(anchor="w",pady=8)
ttk.Button(game_settings,text="Build / install Chaos engine",command=install_chaos_engine,style="Accent.TButton").pack(anchor="w",pady=4)
ttk.Button(game_settings,text="Install / remove Bifrost (Studio)",command=studio_open).pack(anchor="w",pady=4)
ttk.Label(game_settings,text="For removal, use Studio's game settings. Switching to Steam does not delete Bifrost. Close the other game first. Direct commands require an offline match in the custom Bifrost engine.",wraplength=850,style="Muted.TLabel").pack(anchor="w",pady=12)
help_tab=ttk.Frame(tabs,padding=16); tabs.add(help_tab,text="05  Setup guide")
help_text=tk.Text(help_tab,wrap="word",bg=PANEL,fg=FG,padx=18,pady=18,font=("Segoe UI",12)); help_text.pack(fill="both",expand=True)
help_text.insert("1.0","# BrawlChaos setup for Ben\n\nExperimental offline-only build. The custom engine is required; stock Bifrost alone does not understand BrawlChaos commands.\n\n1. Open https://github.com/alfiecoleman69420-ui/BrawlChaos/releases and download BrawlChaos.exe when a compatible release is available. The older v0.5.1 release does not contain the new direct controls.\n2. Install Brawlhalla through Steam. Keep its current installation untouched.\n3. In Game setup, install Bifrost Studio into a separate folder. The tested game version is 11.01.36. The matching custom BrawlChaos engine must be built locally from a compatible Bifrost installation; click Build / install Chaos engine in Game setup after Bifrost Studio has built the game.\n4. Select the separate Bifrost client and launch it. Start an offline Couch Party match.\n5. Add rules for gifts, likes, comments or follows. Select the player slot. For temporary control effects, enter a duration in seconds (0.1–30); leave blank for the action default.\n6. Select a rule and click Test selected. Arm automation when ready and connect your TikTok LIVE username. Add the overlay URL from Stream overlay to OBS as a browser source.\n7. For normal matchmaking, close the separate game and choose Normal Steam Brawlhalla. Do not use the custom client for online matchmaking.\n\n## Friends\n- Same PC: connect their controllers and join Couch Party. Only the host needs BrawlChaos and the custom engine.\n- Different PCs: native LAN/online multiplayer with this mod is not supported. Remote couch-play streaming may be an option but has not been verified; guests would need the relevant streaming client and controller.\n- Do not install this mod into friends' normal Steam game.\n\n"); help_text.config(state="disabled")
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
    tree.selection_set("1"); test_rule(); assert len(pending)==5 and progress[1]==0
    assert tabs.select()==str(test)
    assert len(ACTIONS)==28
    assert duration_value(dict(action="Force left 3s",duration="12.5"))==12.5
    assert duration_value(dict(action="Damage +50",duration="12"))==50
    print("PASS: thresholds, gifts, queue, disabled display, individual test and action catalog"); root.destroy()
else:
    if repo.get(): root.after(1500,update)
    root.mainloop()