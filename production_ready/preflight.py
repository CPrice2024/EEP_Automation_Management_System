"""Read-only, redacted readiness inspection. Run from project root."""
import json,os,sys,ast,hashlib
from pathlib import Path
from datetime import datetime,timezone
root=Path(sys.argv[1]).expanduser().resolve() if len(sys.argv)>1 else Path.cwd().resolve()
checks=[]
def add(code,status,detail):checks.append({'check':code,'status':status,'detail':detail})
main=root/'backend'/'main.py'; db=root/'backend'/'eep_sems.db'; frontend=root/'frontend'/'src'/'App.tsx'
for name,path in [('backend-main',main),('frontend-app',frontend),('sqlite-database',db)]:add(name,'FOUND' if path.is_file() else 'MISSING',str(path.relative_to(root)))
if main.is_file():
  txt=main.read_text(encoding='utf-8-sig',errors='replace')
  try:ast.parse(txt);add('python-syntax','PASS','backend/main.py parses')
  except SyntaxError as e:add('python-syntax','FAIL',f'line {e.lineno}: {e.msg}')
  add('production-gate-registered','MANUAL_REVIEW' if 'EEPProductionGate' in txt else 'NOT_CONFIGURED','Review app middleware ordering and all non-/api write routes')
for name in ['stage10_dispatch.py','stage9_acceptance.py','stage_reconciliation.py']:
  add(name,'FOUND' if (root/'backend'/name).exists() else 'NOT_FOUND',name)
add('jwt-settings','MANUAL_REVIEW','Identity-provider issuer, audience, JWKS, role mapping, login and logout not locally verifiable')
add('object-level-auth','BLOCKED','No per-case surveyor ownership authorization verified')
add('arcgis-write-back','BLOCKED','No approved source edit/conflict contract or authenticated owner verified')
add('migration','BLOCKED','SQLite -> production database migration and restore rehearsal not verified')
add('production-uat','BLOCKED','No end-to-end signed user acceptance evidence')
report={'generated_at':datetime.now(timezone.utc).isoformat(),'project':str(root),'overall':'NOT_PRODUCTION_READY','checks':checks}
out=root/'security_audit_output';out.mkdir(exist_ok=True)
path=out/'production_preflight.json';path.write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2));print('Report:',path)
