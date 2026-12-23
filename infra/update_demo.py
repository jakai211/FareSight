"""Rebuild only the existing FareSight sandbox and retain its configured AI keys."""
import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT = 'faresight-sandbox'
COMPOSE = ['docker','compose','-p',PROJECT,'--profile','demo']
IMAGE = PROJECT+'-demo:latest'


def output(*args):
    return subprocess.check_output(args,text=True).strip()


def main():
    os.chdir(Path(__file__).resolve().parents[1])
    container=output(*COMPOSE,'ps','-q','demo')
    if not container or '\n' in container:
        raise SystemExit('Expected one running sandbox demo. Nothing changed.')
    info=json.loads(output('docker','inspect',container))[0]
    labels=info['Config']['Labels']
    if labels.get('com.docker.compose.project')!=PROJECT or labels.get('com.docker.compose.service')!='demo':
        raise SystemExit('Unexpected container. Nothing changed.')
    if Path(labels.get('com.docker.compose.project.working_dir','/')).resolve()!=Path.cwd():
        raise SystemExit('Run from the original sandbox checkout.')
    old=info['Image']
    current=dict(row.split('=',1) for row in info['Config']['Env'] if '=' in row)
    env=os.environ.copy()
    for name in ['GROQ_API_KEY','GEMINI_API_KEY']:
        env['DEMO_'+name]=current.get(name,'')
    env['FARESIGHT_DEMO_LIMIT']='90' if current.get('MODEL_DAILY_CALLS','0')!='0' else '0'
    env['DEMO_SERPAPI_KEY']=current.get('SERPAPI_KEY','')
    env['DEMO_FLIGHT_CALLS']=current.get('FLIGHT_MONTHLY_CALLS','0')
    if '--flights' in sys.argv:
        from getpass import getpass
        import re
        key=getpass('Free-tier SerpApi key (hidden, blank disables search): ').strip()
        if key and not re.fullmatch('[A-Za-z0-9_-]{20,150}',key):
            raise SystemExit('Unexpected key format')
        env['DEMO_SERPAPI_KEY']=key
        env['DEMO_FLIGHT_CALLS']='60' if key else '0'
    def compose(*args):
        subprocess.run(COMPOSE+list(args),check=True,env=env)
    def start():
        compose('up','-d','--no-deps','--no-build','--wait','--wait-timeout','120','demo')
        subprocess.run(['curl','-fsS','http://127.0.0.1:8111/healthz'],check=True)
    compose('config','--quiet')
    compose('build','demo')
    try:
        start()
    except subprocess.CalledProcessError:
        print('Health check failed. Restoring the previous image.')
        subprocess.run(['docker','tag',old,IMAGE],check=True)
        start()
        raise SystemExit('Previous image restored.')
    print('Updated the private sandbox. Reload FareSight.')


if __name__=='__main__':
    main()
