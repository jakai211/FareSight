"""No provider connections or inherited service credentials in regression tests."""
import os,sys,ipaddress
for key in list(os.environ):
    if key.startswith(('MLB_SCHEDULE','RESEND_','SMTP_','GEOAPIFY_','GROQ_','GOOGLE_','GEMINI_','SERPAPI_','BACKUP_','MODEL_','VAPID_','RESEARCH_','DATABASE_URL','WATCH_FEED','TOTP_','AGENT_EMAIL')):
        os.environ.pop(key)
def audit(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):
        host=args[1] if event=='socket.connect' else args[0]
        if isinstance(host,tuple):host=host[0]
        if host not in ('localhost','127.0.0.1','::1',None):
            raise AssertionError('External network blocked in tests')
sys.addaudithook(audit)
