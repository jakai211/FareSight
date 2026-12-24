"""Interactive, first-time configuration for the localhost-only agency service."""
import base64
from getpass import getpass
import os
from pathlib import Path
import re
import secrets
import sys

def configure(path):
    if path.exists():
        raise SystemExit('Existing .env preserved. Edit it directly using RELEASE.md.')
    fields={'ORIGIN':'http://localhost:8111'}
    def ask(key,label,pattern=r'.+'):
        while True:
            value=getpass(label+' (hidden): ').strip()
            if re.fullmatch(pattern,value) and not any(c in value for c in "'\r\n\\"):
                fields[key]=value
                return
            print('Check this value. Quotes and backslashes are unsupported.')
    ask('AGENT_EMAIL','Google email with advisor access',r'[^@\s]+@[^@\s]+\.[^@\s]+')
    ask('GOOGLE_CLIENT_ID','Google web client ID',r'.+\.apps\.googleusercontent\.com')
    ask('GOOGLE_SECRET','Google client secret')
    if input('Enable Geoapify? [y/N] ').lower()=='y':
        ask('GEOAPIFY_KEY','Geoapify API key')
        fields['GEO_DAILY_CALLS']='50'
    transport=input('Email provider [resend / smtp / none]: ').strip().lower()
    if transport=='resend':
        ask('RESEND_API_KEY','Resend sending API key')
        ask('RESEND_TEST_TO','Your Resend account email for private tests',r'[^@\s]+@[^@\s]+\.[^@\s]+')
        fields['SMTP_FROM']='onboarding@resend.dev'
    elif transport=='smtp':
        ask('SMTP_HOST','SMTP hostname',r'[a-zA-Z0-9.-]+')
        fields['SMTP_PORT']='465'
        ask('SMTP_FROM','Verified sender address',r'[^@\s]+@[^@\s]+\.[^@\s]+')
        ask('SMTP_USER','SMTP username')
        ask('SMTP_PASSWORD','SMTP app password')
    fields['TOTP_SECRET']=base64.b32encode(secrets.token_bytes(20)).decode()
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as out:
        for k,v in fields.items():out.write(f"{k}='{v}'\n")
    print('Saved .env. In your authenticator, add a time-based account named FareSight.')
    print('Private setup key (do not share or screenshot):',fields['TOTP_SECRET'])
    input('Press Enter after saving the key. Close the terminal afterwards. ')

if __name__=='__main__':
    if not sys.stdin.isatty():raise SystemExit('Use a private interactive terminal.')
    configure(Path(__file__).resolve().parents[1]/'.env')
