"""Opt-in local Gemini setup. Key is written only to ignored .env, never printed."""
import getpass,re,os
from pathlib import Path
p=Path(".env")
if not p.is_file():raise SystemExit("Run from ~/stratum with existing .env")
print("Use a separate Google AI Studio free-tier project with billing disabled.")
print("Free-tier data can be used by Google to improve products. Use fictional documents only.")
if input("Configure external Gemini generation for synthetic demo data? Type YES: ")!="YES":
    raise SystemExit("No configuration changed")
key=getpass.getpass("Gemini API key (hidden): ").strip()
if not re.fullmatch(r"(?:AQ\.)?[A-Za-z0-9_-]{20,200}",key):raise SystemExit("Invalid key shape; nothing written")
updates={"LLM_PROVIDER":"gemini","LLM_MODEL":"gemini-3.5-flash-lite","LLM_API_KEY":key,"LLM_ENDPOINT":"","LLM_EXTERNAL":"true"}
lines=[line for line in p.read_text().splitlines() if line.split("=",1)[0].strip() not in updates]
tmp=p.with_name(".env.generation.tmp")
fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
with os.fdopen(fd,"w") as f:f.write("\n".join(lines+[f"{k}={v}" for k,v in updates.items()])+"\n")
os.replace(tmp,p)
print("Local configuration saved. Key was not displayed.")
