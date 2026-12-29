"""Rebuild the private static walkthrough using the same UI as the full app."""
import json
import shutil
import sys
from pathlib import Path

repo=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(repo))
from engine import catalog
import discovery
from destinations import directory
from flights import AREAS,OFFSETS,ARRIVALS

out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
for f in (repo/'web').iterdir():
    if f.name!='site.js':
        shutil.copyfile(f,out/f.name)
source=(repo/'web/site.js').read_text()
adapter=(repo/'preview/adapter.js').read_text()
source=source[:source.index('async function api(')]+'const api=demo\n'+source[source.index('async function change('):]
areas=[dict(area=r['name'],destination=discovery.COUNTRIES.get(r['country']),gateway=r['code'],notes=r['note'],
            photo=discovery.PHOTO.get(r['code'],''),verified=r['verified'],tags=r['tags']) for r in discovery.catalog(directory(),[])]
(out/'site.js').write_text('const previewAreas='+json.dumps(areas,default=list)+'\nconst flightData='+json.dumps(dict(areas=AREAS,offsets=OFFSETS,arrivals=ARRIVALS))+'\nconst demoRecords='+json.dumps(catalog())+'\n'+adapter+'\n'+source)


if len(sys.argv)>2:
    import base64, mimetypes
    from providers import PROVIDERS
    page=out/'site.js'
    page.write_text((repo/'preview/connect.js').read_text()+'\n'+page.read_text().replace('preview:true','preview:true,canConnect:true,ai:!!Object.keys(access).length'))
    files={'/'+f.name:[mimetypes.guess_type(f.name)[0] or 'application/octet-stream',base64.b64encode(f.read_bytes()).decode()] for f in out.iterdir() if f.name in {v.name for v in (repo/'web').iterdir()} and f.name!='sw.js'}
    worker=(repo/'preview/worker.mjs').read_text()
    Path(sys.argv[2]).write_text(worker+'\nconst providers='+json.dumps(list(PROVIDERS.values()))+'\nconst files='+json.dumps(files)+'\n')
