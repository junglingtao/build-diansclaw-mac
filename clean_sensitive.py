from pathlib import Path
import re
alerts=[]
for f in Path('.').rglob('*'):
    if f.is_file() and f.suffix.lower() in {'.json','.md','.txt','.env','.py','.command','.bat'}:
        txt=f.read_text(encoding='utf-8', errors='ignore')
        if re.search(r'sk-[A-Za-z0-9]{12,}', txt) and 'sk-your-api-key-here' not in txt:
            alerts.append(str(f))
print('sensitive_alerts:', alerts)
