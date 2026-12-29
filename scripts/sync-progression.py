import base64, datetime, json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request, unicodedata

CLIENT_ID=os.environ["BLIZZARD_CLIENT_ID"].strip()
CLIENT_SECRET=os.environ["BLIZZARD_CLIENT_SECRET"].strip()
BASE="https://eu.api.blizzard.com"; NS="profile-forever-eu"; LOCALE="en_GB"
RAIDS={
"barrow":["Chillhowl","Elder Tangleclaw","Khalith the Dreadspinner","Well of Sorrow","Amethrax","Del’lynar Songwood","Ravus and Darlissa","Sonya Darkhallow"],
"hyjal":["Bandalar","Ancient of Decay","Time-Lost Battalion","Sylvestris Dusksong","Old Gloomlurker","Gharalis the Abyssal","Kathris the Haunted","Anara Chillwind","Elder Minderel","Tracker Stillwind","Council of Thorns","Nythus the Dreambound","The Wild King"]}
def get(url,token,optional=False):
 req=urllib.request.Request(url,headers={"Authorization":f"Bearer {token}","User-Agent":"TooOldForeverProgress/1.0"})
 try:
  with urllib.request.urlopen(req,timeout=30) as r:return json.load(r)
 except urllib.error.HTTPError as e:
  if optional and e.code==404:return None
  print(f"Blizzard HTTP {e.code}: {url} — {e.read().decode('utf-8',errors='replace')}",file=sys.stderr)
  if optional:return None
  raise
def norm(v):
 return re.sub(r"[^a-z0-9]+","",unicodedata.normalize("NFKD",str(v or "")).encode("ascii","ignore").decode().lower())
def killed(d):
 if not isinstance(d,dict):return False
 p=d.get("progress") if isinstance(d.get("progress"),dict) else {}
 for o in (d,p):
  if o.get("completed") is True or o.get("is_completed") is True or o.get("last_kill_timestamp"):return True
  for k in ("completed_count","quantity","kills","kill_count"):
   try:
    if int(o.get(k,0) or 0)>0:return True
   except (TypeError,ValueError):pass
 return False
def walk(v,out):
 if isinstance(v,dict):
  n=v.get("name") or v.get("encounter_name")
  if n:out[norm(n)]=out.get(norm(n),False) or killed(v)
  for x in v.values():walk(x,out)
 elif isinstance(v,list):
  for x in v:walk(x,out)
req=urllib.request.Request("https://oauth.battle.net/token",data=urllib.parse.urlencode({"grant_type":"client_credentials"}).encode(),headers={"Authorization":"Basic "+base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode(),"Content-Type":"application/x-www-form-urlencoded"})
with urllib.request.urlopen(req,timeout=30) as r:token=json.load(r)["access_token"]
guild=get(f"{BASE}/data/wow/guild/too-old-forever?namespace={NS}&locale={LOCALE}",token)
roster=get(guild["roster"]["href"],token)
# Conserver la progression déjà publiée : une réponse Blizzard vide/incomplète
# ne doit jamais remettre les boss à zéro lors d'une simple synchro du roster.
state={r:{norm(n):False for n in names} for r,names in RAIDS.items()}
progression_path=pathlib.Path("docs/progression.json")
if progression_path.exists():
 try:
  previous=json.loads(progression_path.read_text(encoding="utf-8"))
  for raid,names in RAIDS.items():
   saved=previous.get("raids",{}).get(raid,{})
   for boss in saved.get("defeated",[]):
    key=norm(boss)
    if key in state[raid]:state[raid][key]=True
 except (OSError,ValueError,TypeError) as e:
  print(f"Ancienne progression illisible, synchronisation sans reprise : {e}",file=sys.stderr)
checked=unavailable=0
for item in roster.get("members",[]):
 c=item.get("character",item); slug=c.get("slug")
 if not slug or int(c.get("level") or 0)<10:continue
 data=get(f"{BASE}/profile/wow/character/{urllib.parse.quote(slug)}/encounters/raids?namespace={NS}&locale={LOCALE}",token,True)
 if data is None:unavailable+=1;continue
 checked+=1; found={};walk(data,found)
 for raid,names in RAIDS.items():
  for name in names:
   if found.get(norm(name),False):state[raid][norm(name)]=True
 time.sleep(.05)
result={}
for raid,names in RAIDS.items():
 wins=[n for n in names if state[raid][norm(n)]]
 result[raid]={"defeated":wins,"total":len(names),"killed":len(wins)}
out={"guild":"Too Old Forever","updatedAt":datetime.datetime.now(datetime.timezone.utc).isoformat(),"source":"Blizzard character raid encounters","scope":"guild-roster","checkedCharacters":checked,"unavailableCharacters":unavailable,"raids":result}
pathlib.Path("docs/progression.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"Progression synchronisée : {checked} personnages consultés, {unavailable} indisponibles.")
