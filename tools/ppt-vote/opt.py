from pathlib import Path
from playwright.sync_api import sync_playwright
import json,base64
d=Path(__file__).resolve().parent
out=d/'thumb'
out.mkdir(exist_ok=True)
media=d.parents[1]/'assets/curated_media'
items=json.loads((media/'manifest.json').read_text())
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 p=b.new_page()
 for k in ['covers_16x9','chapters_16x9','insets_4x3','cutouts_png']:
  for r in items[k]:
   f=media/r['file']
   if f.suffix.lower()=='.svg': continue
   target=out/(r['id']+'.webp')
   url='data:image/'+{'png':'png','webp':'webp','jpg':'jpeg','jpeg':'jpeg'}[f.suffix[1:].lower()]+';base64,'+base64.b64encode(f.read_bytes()).decode()
   thumb=p.evaluate("""async ([url,w])=>{let im=new Image;im.src=url;await im.decode();const c=document.createElement('canvas');c.width=Math.min(w,im.width);c.height=Math.round(c.width*im.height/im.width);const ctx=c.getContext('2d');ctx.imageSmoothingQuality='high';ctx.drawImage(im,0,0,c.width,c.height);return c.toDataURL("image/webp",0.85)}""",[url,640 if k=='cutouts_png' else 800 if k=='insets_4x3' else 1088])
   target.write_bytes(base64.b64decode(thumb.split(',')[1]))
 b.close()
print(len(list(out.glob('*'))),sum(f.stat().st_size for f in out.glob('*')))
