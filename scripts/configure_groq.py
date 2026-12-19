"""Configure Groq using a hidden prompt, preserving the existing Gemini key as a disabled backup."""
import getpass,os,re,subprocess,tempfile
from pathlib import Path

p=Path(".env")
if not p.is_file() or subprocess.run(["git","check-ignore","-q",str(p)]).returncode!=0:
    raise SystemExit("Run inside Stratum with an existing ignored .env")
lines=p.read_text().splitlines()
old={}
for line in lines:
    if "=" not in line or line.lstrip().startswith("#"):continue
    key,value=line.split("=",1)
    old[key.strip()]=value.strip()
print("Groq hosted inference: use fictional, non-confidential demo documents only.")
if input("Configure free-tier Groq for Stratum? Type YES: ")!="YES":raise SystemExit("No changes")
key=getpass.getpass("Groq API key (hidden): ").strip()
if not re.fullmatch(r"gsk_[A-Za-z0-9_-]{20,200}",key):raise SystemExit("Invalid key shape; nothing written")
updates={"LLM_PROVIDER":"groq","LLM_MODEL":"openai/gpt-oss-120b","LLM_API_KEY":key,
         "LLM_ENDPOINT":"","LLM_EXTERNAL":"true","LLM_PROVIDER_STREAM":"false",
         "LLM_MAX_CONTEXT":"32768","LLM_MAX_OUTPUT":"2048","LLM_DAILY_REQUESTS":"80",
         "LLM_FALLBACK_ENABLED":"false"}
if old.get("LLM_PROVIDER")=="gemini":
    backup=old.get("LLM_API_KEY","").strip("'\"")
    if re.fullmatch(r"(?:AQ\.)?[A-Za-z0-9_-]{20,200}",backup):
        updates.update(LLM_FALLBACK_API_KEY=backup,LLM_FALLBACK_MODEL=old.get("LLM_MODEL","gemini-3.5-flash-lite").strip("'\""),
                       LLM_FALLBACK_DAILY_REQUESTS=old.get("LLM_DAILY_REQUESTS","30").strip("'\""))
    elif backup:raise SystemExit("Existing Gemini key cannot be safely preserved; nothing changed")
lines=[line for line in lines if line.split("=",1)[0].strip() not in updates]
fd,tmp=tempfile.mkstemp(prefix=".env.groq.",dir=".")
try:
    with os.fdopen(fd,"w") as f:f.write("\n".join(lines+[f"{k}={v}" for k,v in updates.items()])+"\n")
    os.replace(tmp,p)
finally:
    if os.path.exists(tmp):os.unlink(tmp)
print("Groq primary configured; Gemini fallback disabled. No keys displayed.")
