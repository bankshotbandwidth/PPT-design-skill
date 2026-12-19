from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys
d=Path(__file__).resolve().parent
web=(d/'PPT素材评选.html').as_uri()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 def page(url=web):
  p=b.new_page(viewport=dict(width=1400,height=950))
  p.on('pageerror',lambda e: print('error',e,flush=True))
  p.goto(url)
  p.wait_for_selector('article',timeout=5000)
  return p
 p=page()
 p.screenshot(path=str(d/'home.png'))
 p.locator('[data-show]').first.click()
 p.wait_for_timeout(300)
 p.screenshot(path=str(d/'detail.png'))
 p.keyboard.press('Escape')
 p.set_viewport_size(dict(width=390,height=844))
 p.screenshot(path=str(d/'mobile.png'))
 print(p.evaluate('[document.documentElement.scrollWidth,innerWidth,mixed.length,filtered.length]'),flush=True)
 assert p.evaluate('new Set(mixed.map(x=>x.id)).size===data.length&&filtered.length===data.length&&document.documentElement.scrollWidth<=innerWidth')
 p.set_viewport_size(dict(width=1360,height=940))
 p.click('[data-mode="1"]')
 p.wait_for_timeout(250)
 p.screenshot(path=str(d/'slides.png'))
 errors=p.evaluate("""async()=>{let errors=[];for(const r of data){let image=new Image;image.src=r.url;await image.decode();let shell=document.createElement('div');shell.style='position:fixed;top:-2000px;width:960px';document.body.append(shell);shell.innerHTML=frame(r,true);let pic=shell.querySelector('img');if(pic)await pic.decode();let found=shell.querySelector("img")||shell.innerHTML.includes("url(")||shell.querySelector("svg");if(!found)errors.push(r.id);for(const t of shell.querySelectorAll('.ppt-text-inner'))if(t.scrollHeight>t.parentNode.clientHeight+2||t.scrollWidth>t.parentNode.clientWidth+2)errors.push([r.id,t.innerText,t.scrollHeight,t.parentNode.clientHeight]);shell.remove()}return errors}""")
 assert not errors,errors[:20]
 print("all render checks passed")
 b.close()
