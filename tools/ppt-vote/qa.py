from pathlib import Path
import json,csv,sys,tempfile,shutil,subprocess
from playwright.sync_api import sync_playwright
d=Path(__file__).resolve().parent
web=(d/'PPT素材评选.html').as_uri()
with sync_playwright() as pw, tempfile.TemporaryDirectory(dir=d) as tmp:
 tmp=Path(tmp)
 for f in ['PPT素材评选.html','vote.cjs','ids.json']:shutil.copyfile(d/f,tmp/f)
 errs=[]
 b=pw.chromium.launch(channel='msedge',headless=True)
 def page(url=web):
  p=b.new_page(viewport=dict(width=1400,height=950),accept_downloads=True)
  p.set_default_timeout(6000)
  p.on('pageerror',lambda e:errs.append(str(e)))
  p.goto(url);p.wait_for_selector('article')
  return p
 def wait(p,expr,timeout=6500):
  for attempt in range(timeout//100):
   if p.evaluate(expr):return
   p.wait_for_timeout(100)
  raise AssertionError((expr,p.evaluate('[total,voters,ready,busy]'),errs))
 def cast(p,i=0):
  p.locator('#grid [data-vote]').nth(i).click()
 def download(p,id,fn):
  with p.expect_download() as download:p.locator('#'+id).click()
  download.value.save_as(tmp/fn);return tmp/fn
 def stats(p):return p.evaluate('[voters,total,mine.picks.length,counts["cov_illus_06"]||0]')
 p=page((d/'previous.html').as_uri() if (d/'previous.html').exists() else web);cast(p);cast(p,1);assert stats(p)==[1,2,2,1]
 p.reload();assert stats(p)==[1,2,2,1];v1=download(p,'deliver','first.json')
 cast(p,1);v2=download(p,'deliver','latest.json')
 a=page();cast(a);cast(a,2);a.click('[data-go="2"]')
 (tmp/'bad.json').write_text('[]')
 a.locator('#files').set_input_files([v1,v2,v1,tmp/'bad.json'])
 wait(a,'total===3');print('import:',stats(a),flush=True)
 assert stats(a)==[2,3,2,2];a.reload();a.click('[data-go="2"]');assert stats(a)==[2,3,2,2]
 table=list(csv.reader(download(a,'csv','result.csv').read_text(encoding='utf-8-sig').splitlines()))
 assert len(table)==a.evaluate('data.length')+1 and table[1][4]=='cov_illus_06' and table[1][5]=='2'
 a.click('[data-cat="3"]');assert a.evaluate('filtered.length===data.filter(r=>r.c===3).length')
 a.click('[data-go="1"]');assert a.evaluate('filtered.length===2')
 a.click('[data-go="0"]');a.locator('#q').fill('cpu');assert a.evaluate('filtered.length===1')
 a.locator('#q').fill('回形针');assert a.evaluate('filtered.length===1')
 a.click('[data-go="0"]');a.click('[data-page="1"]');assert a.evaluate('page===1')
 a.locator('[data-show]').first.click();a.keyboard.press('ArrowRight');a.click('#modal [data-vote]');a.click('[data-compare="2"]');a.keyboard.press('Escape')
 print('offline OK',flush=True);a.close();p.close()
 def start():
  srv=subprocess.Popen(['node','vote.cjs'],cwd=tmp,stdout=subprocess.PIPE,text=True)
  srv.stdout.readline();url=srv.stdout.readline().strip();assert url.startswith('http://127.0.0.1:8946/poll/')
  return srv,url
 srv,url=start()
 try:
  u=page(url);v=page(url);wait(u,'ready && !busy');wait(v,'ready && !busy')
  assert stats(u)==[0,0,0,0]
  cast(u);wait(u,'total===1')
  cast(v);wait(v,'total===2');wait(u,'total===2',timeout=9000)
  assert stats(u)==[2,2,1,2] and stats(v)==[2,2,1,2]
  print('shared sync',stats(u),flush=True)
  cast(u);wait(u,'total===1')
  u.reload();wait(u,'ready&&!busy');assert stats(u)==[1,1,0,1]
  assert u.evaluate("""async()=> (await fetch('./votes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:mine.id,rev:mine.rev,picks:['unknown']})})).status""")==400
  assert u.evaluate("""async()=> (await fetch('./votes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:mine.id,rev:mine.rev,picks:['mark_no','mark_no']})})).status""")==400
  assert u.evaluate("""async()=> (await (await fetch('./votes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:mine.id,rev:0,picks:['mark_no']})})).json()).conflict""")
  assert u.request.get(url+'votes.json').status==404
  u.close();v.close()
 finally:srv.terminate();srv.wait()
 srv,url2=start()
 try:
  assert url==url2;w=page(url);wait(w,'ready&&!busy');assert stats(w)==[1,1,0,1]
  w.close();print('restart recovery OK',flush=True)
 finally:srv.terminate();srv.wait()
 b.close();assert not errs,errs
