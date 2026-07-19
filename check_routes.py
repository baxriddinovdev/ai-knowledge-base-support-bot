src = open('admin/routes.py', encoding='utf-8', errors='replace').read()
fns = ['bot_settings_page', 'bot_settings_save', 'bot_settings_update_one', 
       'bot_settings_reset', 'factory_reset_page', 'factory_reset_execute',
       'async def bot_settings_save', 'def bot_settings_reset']
for fn in fns:
    found = 'FOUND' if fn in src else 'MISSING'
    print(f'{fn}: {found}')

# Also check that bot_settings_reset has proper docstring restored
import re
m = re.search(r'def bot_settings_reset.*?(?=\n@router|\Z)', src, re.DOTALL)
if m:
    snippet = m.group(0)[:200]
    print()
    print('bot_settings_reset snippet:')
    print(snippet)
