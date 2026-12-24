"""Only send named provider keys to their corresponding hosts."""
import os

PROVIDERS = {
    '': ('Groq', 'https://api.groq.com/openai/v1/chat/completions', 'openai/gpt-oss-20b'),
    'BACKUP_': ('Gemini', 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions', 'gemini-helium')
}


def settings(prefix):
    label, endpoint, model = PROVIDERS[prefix]
    key = os.getenv(label.upper() + '_API_KEY', '').strip()
    if key:
        return label, endpoint, os.getenv(label.upper() + '_MODEL') or model, key
    url = os.getenv(prefix + 'MODEL_URL')
    if url:
        return 'Backup' if prefix else 'Primary', url, os.getenv(prefix+'MODEL_NAME') or 'local', os.getenv(prefix+'MODEL_KEY')


def enabled(prefix):
    from operations import LIMIT
    return bool(LIMIT and settings(prefix))


def trip_context(brief):
    if not isinstance(brief, dict):
        return {}
    return {k: str(brief[k])[:80] for k in ('destination','party','origin','start','end','budget','style','purpose','priority')
            if isinstance(brief.get(k), (int,str)) and brief[k]}

