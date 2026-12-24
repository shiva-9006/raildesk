"""Generate the GitHub Pages entry point from the server template."""
from pathlib import Path

html = Path('static/index.html').read_text(encoding='utf8').replace('/static/', 'static/')
html = html.replace('<script defer', '<script defer src="pages.js"></script><script defer')
html = html.replace('<main>', '''<main>
<p id="loading" role="status">Starting Python and SQLite in this tab… The first load may take a moment.</p>''')
html = html.replace('Use a fictional username and a unique demo password. Accounts and trips can reset on restart.',
                    'Interactive sandbox · Switch profiles to test the queue. Reloading clears this tab’s trips.')
Path('index.html').write_text(html,encoding='utf8')
