"""Static route inventory. Review results; includes likely false positives / misses."""
import ast
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'backend'
main_tree=ast.parse((SOURCE/'main.py').read_text(encoding='utf-8-sig'))
imports={alias.asname or alias.name: node.module for node in main_tree.body
         if isinstance(node,ast.ImportFrom) for alias in node.names if alias.name == 'router'}
included={node.value.args[0].id for node in main_tree.body
          if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call)
          and isinstance(node.value.func,ast.Attribute) and node.value.func.attr == 'include_router'
          and node.value.args and isinstance(node.value.args[0],ast.Name)}
modules={imports[name] for name in included if name in imports}
items=[]
for path in sorted(SOURCE.glob('*.py')):
    if path.stem != 'main' and path.stem not in modules:
        continue
    try:
        source=path.read_text(encoding='utf-8-sig')
        tree=ast.parse(source)
    except (OSError, SyntaxError, UnicodeError) as e:
        items.append({'file':path.name,'method':'PARSE_ERROR','path':'','function':'','line':'','review':str(e)})
        continue
    prefix=''
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='router' for t in node.targets) and isinstance(node.value,ast.Call):
            prefix=next((kw.value.value for kw in node.value.keywords if kw.arg=='prefix' and isinstance(kw.value,ast.Constant) and isinstance(kw.value.value,str)), '')
    for node in ast.walk(tree):
        if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
        for dec in node.decorator_list:
            if not isinstance(dec,ast.Call) or not isinstance(dec.func,ast.Attribute):continue
            verb=dec.func.attr.lower()
            if verb not in {'get','post','put','patch','delete','api_route','websocket'}:continue
            patharg=dec.args[0] if dec.args else None
            route=patharg.value if isinstance(patharg,ast.Constant) and isinstance(patharg.value,str) else '<dynamic>'
            methods=verb.upper()
            if verb=='api_route':
                for kw in dec.keywords:
                    if kw.arg=='methods' and isinstance(kw.value,(ast.List,ast.Tuple)):
                        methods=','.join(x.value for x in kw.value.elts if isinstance(x,ast.Constant) and isinstance(x.value,str))
            items.append({'file':path.name,'method':methods,'path':prefix+route,'function':node.name,'line':node.lineno,'review':'CHECK AUTH & OBJECT OWNERSHIP' if methods not in {'GET','HEAD'} else 'CHECK DATA ACCESS AND SIDE EFFECTS'})
print(json.dumps({'mode':'STATIC; verify runtime routes and GET side effects; FastAPI documentation routes excluded',
                  'included_modules':sorted(modules), 'routes_detected':len(items),
                  'write_routes':sum(1 for v in items if v['review'].startswith('CHECK AUTH')),
                  'routes':items},indent=2))
