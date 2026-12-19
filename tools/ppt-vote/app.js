'use strict';
const $=id=>document.getElementById(id), $$=s=>Array.from(document.querySelectorAll(s)),
data=JSON.parse($('data').textContent),byID=new Map(data.map(r=>[r.id,r])),cats=['封面大图','章节过渡','正文配图','3D 主体','矢量图标','排版辅助'],size=24;
const glyph={heart:'M20.8 5.8a5.5 5.5 0 0 0-8 0L12 6.7l-.9-.9a5.5 5.5 0 0 0-8 7.6l8.9 8.1 8.8-8.1a5.5 5.5 0 0 0 0-7.6Z',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',stats:'M4 20V11M12 20V4M20 20V8',help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4 2.8q-1 .4-1 2M12 17h.01',down:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',up:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',slide:'M3 4h18v13H3zM12 17v4M8 21h8',photo:'M3 3h18v18H3zM3 18l6-6 4 4 3-3 5 5M16 8h.1',expand:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',close:'M5 5l14 14M5 19L19 5',link:'M10 14l4-4m-5-2 3-3a5 5 0 0 1 7 7l-3 3m-1 1-3 3a5 5 0 0 1-7-7l3-3'};
const ic=k=>'<svg aria-hidden="true" class="ic" viewBox="0 0 24 24"><path d="'+glyph[k]+'"/></svg>';
const LIVE=location.protocol.startsWith('http')&&/^\/poll\/[a-f0-9]{32}\/$/.test(location.pathname), scope='ppt-pick-342-v1'+(LIVE?location.pathname:'-local');
let available=true,timer,tab=0,cat=-1,view=0,page=0,order='all',focus=null,compare=0,filtered=[],counts={},total=0,voters=0,random=[],ready=!LIVE,saving=false;
const warn=txt=>{$('warning').hidden=!txt;$('warning').textContent=txt};
function toast(t){clearTimeout(timer);$('toast').textContent=t;$('toast').hidden=false;timer=setTimeout(()=>$('toast').hidden=true,3300)}
function store(key,x){try{localStorage.setItem(scope+key,JSON.stringify(x));return true}catch(e){available=false;warn('浏览器不能保存投票。请允许本地存储，或保留本页并及时导出。');return false}}
function read(key){try{return JSON.parse(localStorage.getItem(scope+key))}catch(e){return null}}
function uid(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')}
const valid=b=>b&&b.poll==='ppt-342-v1'&&typeof b.id==='string'&&/^[a-f0-9]{32}$/.test(b.id)&&Number.isSafeInteger(b.rev)&&b.rev>=0&&Array.isArray(b.picks)&&b.picks.length<=data.length&&new Set(b.picks).size===b.picks.length&&b.picks.every(x=>byID.has(x));
let mine=read('mine');if(!valid(mine)){mine={id:uid(),rev:0,poll:'ppt-342-v1',picks:[]};store('mine',mine)}
let imported=read('inbox')||{};
function tally(){
 counts={};total=0;voters=0;
 for(let b of [mine,...Object.values(imported)])if(valid(b)&&b.picks.length){voters++;for(let x of b.picks){counts[x]=(counts[x]||0)+1;total++}}
}
function file(content,name,type){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type}));a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
function ballot(){
 if(!mine.rev){toast('先点爱心，选出你喜欢的素材');return}
 file(JSON.stringify(mine),'PPT选票-'+mine.id.slice(0,8)+'-第'+mine.rev+'版.json','application/json');
 toast('把下载的 JSON 选票发给发起人即可')
}
$('files').onchange=async e=>{
 const incoming=Array.from(e.target.files);e.target.value='';let n=0,bad=0,other=0;
 for(let f of incoming){try{
 if(f.size>60000)throw Error();const b=JSON.parse(await f.text());
 if(!valid(b)||b.rev<1)throw Error();
 if(b.id===mine.id||imported[b.id]?.rev>=b.rev){other++;continue}
 imported[b.id]={poll:b.poll,rev:b.rev,id:b.id,picks:b.picks};n++
 }catch(err){bad++}}
 store('inbox',imported);tally();draw();toast('已接收 '+n+' 份，忽略本人、重复或旧版 '+other+' 份，无效 '+bad+' 份')
};
function csv(){
 const list=ranked(data),esc=x=>'"'+String(x).replaceAll('"','""')+'"';
 const rows=[['总排名','示例页码','分类','素材名称','素材编号','票数','有效选票数','得票率','检索关键词']];
 list.forEach(r=>rows.push([rank(r,list),data.indexOf(r)+1,cats[r.c],r.n,r.id,num(r),voters,voters?(100*num(r)/voters).toFixed(1)+'%':'0%',r.t]));
 file('\ufeff'+rows.map(row=>row.map(esc).join(',')).join('\r\n'),'PPT素材评选-全部统计.csv','text/csv')
}
let busy=false;
async function sync(picks=null){
 if(busy)return;busy=true;const voting=picks!==null;
 if(voting)saving=true;
 try{
 const res=await fetch('./votes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:mine.id,rev:mine.rev,picks}),signal:AbortSignal.timeout(8500)});
 if(!res.ok)throw Error('http');let s=await res.json();
 if(!valid(s.mine)||s.mine.id!==mine.id)throw Error('data');
 const changed=!ready||JSON.stringify(counts)!==JSON.stringify(s.counts)||mine.rev!==s.mine.rev||s.voters!==voters;
 mine=s.mine;counts=s.counts;voters=s.voters;total=s.total;ready=true;warn('');store('mine',mine);
 if(changed||voting){draw();if(focus)detail()}
 if(s.conflict)toast('其他窗口更新了选票，已同步，请重新选择')
 }catch(e){ready=false;warn('暂时无法同步。投票以服务器回执为准，正在重连。');if(voting)toast('未确认保存，请重连后核对爱心状态')}
 finally{busy=false;saving=false}
}
function vote(id){
 if(!byID.has(id))return;
 if(LIVE&&(!ready||busy)){toast('正在同步，请稍后再点');return}
 let picks=mine.picks.includes(id)?mine.picks.filter(x=>x!==id):[...mine.picks,id];
 if(LIVE){sync(picks);return}
 mine={...mine,rev:mine.rev+1,picks};store('mine',mine);tally();draw();if(focus)detail()
}
const num=r=>counts[r.id]||0,chosen=r=>mine.picks.includes(r.id),ranked=xs=>[...xs].sort((a,b)=>num(b)-num(a)),rank=(r,xs)=>num(r)?1+xs.filter(x=>num(x)>num(r)).length:'—';
function frame(r,show=false){
 return '<div class="frame c'+r.c+'" style="--mat:'+['#f3f5fa','#f2f4fa','#f5f6fa','#eef4fc','#f4f5fd','#fbf8f3'][r.c]+'">'+(show?r.slide.replaceAll('__src__',r.url):'<img alt="'+r.n+'" src="'+r.url+'">')+'</div>'
}
const sizing=new ResizeObserver(entries=>{for(let e of entries){let el=e.target.firstElementChild;if(el?.classList.contains('slide-canvas'))el.style.transform='scale('+e.contentRect.width/960+')'}});
function fit(){sizing.disconnect();$$('.slide-canvas').forEach(el=>sizing.observe(el.parentNode))}
function heart(r,big=false){
 let yes=chosen(r);return '<button data-vote="'+r.id+'" class="'+(big?'btn':'heart')+(yes?' yes':'')+'" aria-label="'+(yes?'撤回投票 ':'投票 ')+r.n+'" aria-pressed="'+yes+'">'+ic('heart')+(big?(yes?'已投票':'投一票')+' · ':'')+num(r)+'</button>'
}
const entries=[[0,45],[3,30],[0,54],[2,30],[0,24],[1,25],[3,22],[0,43],[2,46],[5,1],[4,25],[3,11],[1,16],[2,2],[0,4],[3,0],[5,9],[2,35],[4,74],[1,11],[3,46],[0,36],[5,19],[2,18]];
const pick=(c,i)=>data.find(r=>r.c===c&&r.i===i),first=entries.map(x=>pick(...x));
const clay=data.filter(r=>r.c===3&&r.t.includes('柔彩黏土')).sort((a,b)=>(b.i>=57)-(a.i>=57));
const mixed=Array.from(new Set([...first,...clay,...Array.from({length:1+Math.max(...data.map(r=>r.i))},(_,i)=>[0,3,2,1,4,5].map(c=>pick(c,i))).flat().filter(Boolean)]));
function shuffle(){random=[...data];for(let i=random.length-1;i>0;i--){let j=Math.floor(Math.random()*(i+1));[random[i],random[j]]=[random[j],random[i]]}}
shuffle();
function draw(){
 $('nav').innerHTML=['素材库','我的选票','投票统计'].map((s,i)=>'<button data-go="'+i+'" class="'+(i===tab?'on':'')+'">'+ic(['grid','heart','stats'][i])+s+(i===1?'<span class="badge">'+mine.picks.length+'</span>':'')+'</button>').join('');
 $('hero').innerHTML=tab===0?'<div class="intro"><div class="wrap"><div class="kicker">PPT DESIGN COLLECTION</div><h1>选出你喜欢的 PPT 素材</h1><p>点图看 PPT，点爱心投票。可多选、可撤回。</p><div class="note"><span><strong>'+data.length+'</strong> 件素材</span><button id="clay" style="color:#5439b5">柔彩办公 3D · '+clay.length+' 件 ↗</button><span>'+(LIVE?'团队同步计票':'离线投票，选好后导出选票')+'</span></div></div><div class="art">'+[pick(0,36),pick(0,25),pick(3,30)].map(r=>'<div>'+frame(r,true)+'</div>').join('')+'</div>':
 '<div class="stat-head"><div class="row"><h2>'+(tab===1?'我的选票':'投票统计')+'</h2><div class="cluster">'+(tab===2?(!LIVE?'<button class="btn" id="import">'+ic('up')+'导入选票</button>':'')+'<button class="btn" id="csv">'+ic('down')+'导出统计 CSV</button>':'')+'</div></div><p>'+(LIVE?'同一内网地址共享票数，每个浏览器对每件素材可投一票。':tab===1?'选好后导出选票并发给发起人。改选后重发新版即可。':'本机统计包括自己的选择和已导入的选票。可批量导入，同一张选票只保留最新版本。')+'</p><div class="stats">'+(tab===2?'<span><b>'+voters+'</b> 份有效选票</span><span><b>'+total+'</b> 票</span><span><b>'+data.filter(num).length+'</b> 件获选</span>':'<span><b>'+mine.picks.length+'</b> 件已选</span>')+'</div></div>';
 const base=tab===1?data.filter(chosen):data;
 $('cats').innerHTML=['全部',...cats].map((k,i)=>'<button data-cat="'+(i-1)+'" class="'+(cat===i-1?'on':'')+'">'+k+' <small>'+(i?base.filter(x=>x.c===i-1).length:base.length)+'</small></button>').join('');
 const active=$('cats').querySelector('.on');if(active.offsetLeft+active.offsetWidth>$('cats').clientWidth)$('cats').scrollLeft+=active.getBoundingClientRect().left-$('cats').getBoundingClientRect().left-60;
 $('mode').innerHTML=['素材原图','PPT 效果'].map((s,i)=>'<button data-mode="'+i+'" class="'+(view===i?'on':'')+'">'+ic(i?'slide':'photo')+s+'</button>').join('');
 $('sort').value=order;$('sort').hidden=tab===2;list()
}
function list(){
 const terms=$('q').value.trim().toLowerCase().split(/\s+/);
 const source=order==='all'?(cat===3?[...new Set([...clay,...mixed])]:mixed):order==='popular'?ranked(data):order==='random'?random:[...data].sort((a,b)=>a.id.localeCompare(b.id));
 filtered=source.filter(r=>(cat<0||r.c===cat)&&(tab!==1||chosen(r))&&terms.every(t=>(r.t+' '+cats[r.c]+' '+r.slide.replace(/<[^>]+>/g,' ')).toLowerCase().includes(t)));
 const pages=Math.ceil(filtered.length/size);page=Math.min(page,Math.max(0,pages-1));
 $('grid').innerHTML=filtered.slice(page*size,(page+1)*size).map(r=>'<article><button class="media" aria-label="查看 '+r.n+'" data-show="'+r.id+'">'+frame(r,view)+(tab===2&&num(r)?'<span class="rank">第 '+rank(r,filtered)+' 名</span>':!view?'<span class="chip">'+cats[r.c]+'</span>':'')+'<span class="pop">'+ic('expand')+'</span></button><div class="meta"><button data-show="'+r.id+'" title="'+r.n+'">'+r.n+'</button>'+heart(r)+'</div>'+(tab===2?'<div class="meter"><div style="width:'+(voters?num(r)/voters*100:0)+'%"></div></div>':'')+'</article>').join('')||'<div class="empty">'+(tab===1&&!mine.picks.length?'还没有选择素材，点击爱心即可加入选票。':'没有匹配的素材，请换个关键词或分类。')+' <button data-go="0">返回素材库</button></div>';
 $('pager').innerHTML='<span>共 '+filtered.length+' 件 · '+(LIVE?'团队票数':'本机票数')+'</span>'+(pages>1?'<div class="arrows"><button class="btn" data-page="-1" '+(!page?'disabled':'')+'>'+ic('left')+'上一页</button> '+(page+1)+' / '+pages+' <button class="btn" data-page="1" '+(page+1>=pages?'disabled':'')+'>下一页'+ic('right')+'</button></div>':'');fit()
}
const dialog=$('dialog'),close='<button class="close" aria-label="关闭" id="close">'+ic('close')+'</button>';
let queue=[];
function detail(){
 let r=focus;dialog.className='';
 $('modal').innerHTML='<div class="row"><h2>'+r.n+'</h2>'+close+'</div><div class="cap">'+cats[r.c]+'　'+r.id+'　·　示例第 '+(data.indexOf(r)+1)+' 页　·　'+(queue.indexOf(r)+1)+' / '+queue.length+'</div><div class="compare '+(compare?'full':'')+'">'+['素材原图','PPT 效果'].map((t,i)=>!compare||compare===i+1?'<div><div class="cap">'+t+'</div>'+frame(r,i)+'</div>':'').join('')+'</div><div class="btm"><div class="switch">'+['并排对照','原图','PPT 效果'].map((s,i)=>'<button data-compare="'+i+'" class="'+(compare===i?'on':'')+'">'+s+'</button>').join('')+'</div><div class="cluster"><button class="btn" data-step="-1" aria-label="上一件">'+ic('left')+'</button><button class="btn" data-step="1" aria-label="下一件">'+ic('right')+'</button>'+heart(r,true)+'</div></div>';
 if(!dialog.open)dialog.showModal();fit()
}
function step(n){focus=queue[(queue.indexOf(focus)+n+queue.length)%queue.length];detail()}
function info(){
 dialog.className='small';$('modal').innerHTML='<div class="row"><h2>如何投票</h2>'+close+'</div><p>点击素材对照原图和 PPT 示例。可多选，每件限投一票，再点爱心即可撤回。可用键盘左右键切换素材。</p><p>'+(LIVE?'选择后自动同步到本次内网投票。请用同一浏览器、同一地址访问，避免重复计票。链接仅限组内分享。':'选好后点击「导出选票」，将 JSON 文件发给发起人。改选后请重新导出。请使用同一浏览器和同一个文件，以便识别你的选票。')+'</p>'+(!LIVE?'<p>发起人在「投票统计」中批量导入收到的文件，建议保存原始选票。浏览器清除数据后可重新导入。</p>':'')+'<p>仅统计至少选中一件素材的选票。每个浏览器有独立的随机编号，不收集姓名。相同图标的别名合并计票。</p>';dialog.showModal()
}
$('q').oninput=()=>{page=0;list()};$('sort').onchange=e=>{order=e.target.value;if(order==='random')shuffle();page=0;list()};
$('lens').innerHTML=ic('search');$('help').innerHTML=ic('help')+'<span>投票说明</span>';
$('deliver').innerHTML=LIVE?ic('link')+'复制链接':ic('down')+'导出选票';
$('deliver').onclick=async()=>{if(!LIVE)return ballot();try{await navigator.clipboard.writeText(location.href);toast('已复制内网链接')}catch{prompt('复制链接发给同一内网的同事',location.href)}};
dialog.onclose=()=>{focus=null;$('modal').innerHTML='';fit()};
dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
document.onkeydown=e=>{if(focus&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();step(e.key==='ArrowLeft'?-1:1)}};
document.addEventListener('click',e=>{
 let b=e.target.closest('button');if(!b||b.disabled)return;const a=b.dataset;
 if(b.id==='clay'){cat=3;order='all';page=0;$('q').value='柔彩黏土';view=1;draw();return}
 if(b.id==='close')return dialog.close();if(b.id==='help')return info();
 if(b.id==='import')return $('files').click();if(b.id==='csv')return csv();
 if(a.vote)return vote(a.vote);if(a.step)return step(+a.step);
 if(a.show){queue=[...filtered];focus=byID.get(a.show);compare=0;return detail()}
 if(a.compare){compare=+a.compare;return detail()}
 if(a.go){$('cats').scrollLeft=0;tab=+a.go;order=tab===2?'popular':'all';cat=-1;page=0;$('q').value='';draw();window.scrollTo(0,0)}
 if(a.cat){if($('q').value==='柔彩黏土')$('q').value='';cat=+a.cat;page=0;draw()}
 if(a.mode){view=+a.mode;draw()}
 if(a.page){page+=+a.page;list();$('cats').scrollIntoView()}
});
window.addEventListener('storage',e=>{if(e.key?.startsWith(scope)&&!LIVE){let m=read('mine');if(valid(m))mine=m;imported=read('inbox')||{};tally();draw();if(focus)detail()}});
if(LIVE){sync();setInterval(()=>{if(!document.hidden)sync()},5000)}else tally();
draw()
