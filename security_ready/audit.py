"""Non-mutating EEP-SEMS security/deployment readiness scanner; Python stdlib only."""
from __future__ import annotations
import ast, csv, datetime, hashlib, json, os, pathlib, re, sys
ROOT = pathlib.Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 else pathlib.Path.cwd()
OUT = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv)>2 else ROOT / 'security_audit_output'
OUT.mkdir(parents=True,exist_ok=True)
issues=[]
def add(code,sev,area,detail,remedy): issues.append(dict(code=code,severity=sev,area=area,detail=detail,remedy=remedy))
backend=ROOT/'backend'; frontend=ROOT/'frontend'; main=backend/'main.py'
for name,p in [('backend/main.py',main),('backend/.venv/Scripts/python.exe',backend/'.venv'/'Scripts'/'python.exe'),('frontend/package.json',frontend/'package.json')]:
 if not p.exists():add('MISSING_PATH','BLOCKER','installation',name+' not found','Verify project root and setup')
sources={}
for p in backend.glob('*.py'):
 try:sources[p.name]=p.read_text(encoding='utf-8-sig')
 except Exception:pass
for name,src in sources.items():
 try:ast.parse(src)
 except SyntaxError as e:add('PY_SYNTAX','BLOCKER',name,f'Python syntax error line {e.lineno}','Repair module before deployment')
 if re.search(r'STAGE10_DEMO_WRITES',src): add('DEMO_WRITE_GATE','HIGH',name,'Demo write gate detected; not an authentication system','Disable demo writes and replace with authenticated authorization')
 if re.search(r'allow_origins\s*=\s*\[\s*[\"\']\*[\"\']',src):add('WILDCARD_CORS','HIGH',name,'Wildcard CORS origin configuration detected','Restrict origins to approved HTTPS frontends')
 if re.search(r'password\s*=\s*[\"\']|api_key\s*=\s*[\"\']|client_secret\s*=\s*[\"\']',src,re.I):add('POSSIBLE_EMBEDDED_SECRET','HIGH',name,'Possible credential literal in source (value never output)','Manually review and move secrets to a secure store')
 if re.search(r'actor\s*:\s*str|assigned_by\s*:\s*str',src):add('CLIENT_ASSERTED_IDENTITY','HIGH',name,'An actor/reviewer identity may be client-provided','Derive identity from verified login claims and authorize each action')
 if re.search(r'@router\.(post|put|patch|delete)\(',src) and not re.search(r'Depends\s*\(|guard\(',src):add('MUTATING_ENDPOINT_REVIEW','HIGH',name,'Write endpoints appear; authorization not established by this scanner','Review each write route and require authenticated role checks')
if (backend/'eep_sems.db').exists():add('SQLITE_FOR_PRODUCTION','MEDIUM','database','SQLite local database exists','Plan PostgreSQL/PostGIS or supported enterprise database, backup tests and migration')
if (backend/'.env').exists():add('ENV_SECRETS','INFO','configuration','.env file detected; contents intentionally NOT inspected','Keep out of source control; limit permissions; rotate exposed secrets')
if not (ROOT/'.gitignore').exists():add('GITIGNORE_MISSING','MEDIUM','configuration','.gitignore absent','Exclude .env, *.db, backups, venv and reports')
else:
 gi=(ROOT/'.gitignore').read_text(errors='ignore')
 if '.env' not in gi or '*.db' not in gi:add('GITIGNORE_INCOMPLETE','MEDIUM','configuration','.gitignore may not exclude env and databases','Exclude credentials and sensitive data files')
if not (ROOT/'tests').exists():add('TESTS_NOT_FOUND','MEDIUM','quality','No root tests directory detected','Add automated integration/security tests')
if not (ROOT/'frontend'/'package-lock.json').exists():add('DEPENDENCY_LOCK','MEDIUM','frontend','No npm package lock file found','Pin and audit npm dependencies')
if not (ROOT/'backend'/'requirements.txt').exists():add('PYTHON_DEPENDENCIES','MEDIUM','backend','requirements.txt not found','Pin dependencies and run vulnerability scanning')
if not (ROOT/'backend'/'stage_reconciliation.py').exists():add('RECONCILIATION_NOT_FOUND','INFO','integration','Reconciliation module not detected','Install and validate the prior reconciliation stage')
if not (ROOT/'backend'/'stage14_fieldmap.py').exists():add('FIELDOPS_NOT_FOUND','INFO','integration','Field operations module not detected','Confirm Stage 14 installed')
# This is static heuristic scanning, intentionally not a vulnerability attestation.
report={'project_path':str(ROOT),'generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'mode':'READ_ONLY_STATIC_CHECK; NOT A PENETRATION TEST','summary':{x:sum(z['severity']==x for z in issues) for x in ['BLOCKER','HIGH','MEDIUM','INFO']},'issues':issues,'required_gates':[
'Authenticated OIDC/Entra/ArcGIS Enterprise identity configured and independently tested',
'Server-side RBAC and object-level authorization for every write endpoint',
'Demo write switches disabled; negative authentication tests passed',
'HTTPS, secure cookies/token handling, restricted CORS and reverse proxy configured',
'Authoritative GIS source ownership and conflict/rollback policy agreed',
'Backup/restore and schema migrations successfully tested',
'Performance, audit retention, security review and EEP UAT signed off']}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
with (OUT/'findings.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=['code','severity','area','detail','remedy']);w.writeheader();w.writerows(issues)
print(json.dumps({'report':str(OUT/'report.json'),'counts':report['summary'],'checks':len(issues)},indent=2))
