"""Rebuild the private static walkthrough using the same UI as the full app."""
import json
import shutil
import sys
from pathlib import Path

repo=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
from engine import catalog

out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
for f in (repo/'web').iterdir():
    if f.name!='site.js':
        shutil.copyfile(f,out/f.name)
source=(repo/'web/site.js').read_text()
adapter=(repo/'preview/adapter.js').read_text()
source=source[:source.index('async function api(')]+'const api=demo\n'+source[source.index('async function change('):]
(out/'site.js').write_text('const demoRecords='+json.dumps(catalog())+'\n'+adapter+'\n'+source)

