from pathlib import Path
import json
d=Path(__file__).resolve().parent
rows=(d/'rows.json').read_text()
html=(d/'shell.html').read_text().replace('__JS__',(d/'app.js').read_text()).replace('__DATA__',rows.replace('</','<\\/'))
assert not any(t in html for t in ['/Users/','file:///','sk-ws-','__DATA__','__JS__'])
(d/'PPT素材评选.html').write_text(html)
(d/'ids.json').write_text(json.dumps([x['id'] for x in json.loads(rows)]))
print(len(html))
