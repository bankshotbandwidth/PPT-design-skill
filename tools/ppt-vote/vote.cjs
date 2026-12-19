// Standalone team poll. This folder is outside the PPT Skill and its release ZIP.
const http=require('node:http'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),crypto=require('node:crypto');
const p=f=>path.join(__dirname,f);
const html=fs.readFileSync(p('PPT素材评选.html')), zip=require('node:zlib').gzipSync(html,{level:3});
const ids=new Set(JSON.parse(fs.readFileSync(p('ids.json'),'utf8')));
const isId=s=>typeof s==='string'&&/^[a-f0-9]{32}$/.test(s);
const state=p('votes.json'), empty={room:crypto.randomBytes(16).toString('hex'),votes:{}};
if(!fs.existsSync(state))fs.writeFileSync(state,JSON.stringify(empty),{flag:'wx',mode:0o600});
let db=JSON.parse(fs.readFileSync(state,'utf8'));
if(!isId(db.room)||!db.votes)throw Error('Invalid poll database');
const room='/poll/'+db.room+'/';
const lan=Object.entries(os.networkInterfaces()).flatMap(([name,addresses])=>addresses.filter(a=>a.family==='IPv4'&&!a.internal&&/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(a.address)).map(a=>[name,a.address]));
const ip=process.argv[2]||'127.0.0.1';
if(ip!=='127.0.0.1'&&!lan.some(x=>x[1]===ip)){
 console.log('请选择与同事相通的内网地址。');
 lan.forEach(([name,addr],i)=>console.log((i+1)+'. '+name+'    '+addr));
 if(!lan.length){console.log('未检测到可用内网地址，可直接打开 HTML 文件离线投票。');process.exitCode=1}
 else{
  let rl=require('node:readline').createInterface({input:process.stdin,output:process.stdout});
  rl.question('输入序号后按回车，直接回车退出  ',answer=>{rl.close();const selected=lan[Number(answer)-1];if(selected)start(selected[1])})
 }
}else start(ip);
function start(host){
 const port=8946,authority=host+':'+port;
 const app=http.createServer((req,res)=>{
  const reply=(s,msg='')=>{res.writeHead(s,{'Content-Type':'application/json;charset=utf-8'});res.end(msg)};
  res.setHeader('Cache-Control','no-store');
  res.setHeader('Referrer-Policy','no-referrer');
  res.setHeader('X-Content-Type-Options','nosniff');
  res.setHeader('X-Frame-Options','DENY');
  res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  if(req.headers.host!==authority)return reply(403);
  if(req.url===room&&req.method==='GET'){
   res.setHeader('Content-Type','text/html; charset=utf-8');
   if(/\bgzip\b/.test(req.headers['accept-encoding']||'')){res.setHeader('Content-Encoding','gzip');res.end(zip)}
   else res.end(html);
   return
  }
  if(req.url!==room+'votes'||req.method!=='POST')return reply(404);
  if(req.headers.origin!=='http://'+authority||req.headers['content-type']!=='application/json')return reply(403);
  if(!(Number(req.headers['content-length'])>0&&Number(req.headers['content-length'])<60000))return reply(413);
  let body='';
  req.on('data',chunk=>{body+=chunk});
  req.on('end',()=>{
   let x;
   try{x=JSON.parse(body)}catch(e){return reply(400)}
   if(!x||!isId(x.id)||!Number.isSafeInteger(x.rev)||x.rev<0)return reply(400);
   if(x.picks!==null&&(!Array.isArray(x.picks)||x.picks.length>ids.size||new Set(x.picks).size!==x.picks.length||!x.picks.every(t=>ids.has(t))))return reply(400);
   let mine=db.votes[x.id]||{rev:0,picks:[]},conflict=false;
   if(x.picks!==null){
    if(mine.rev!==x.rev)conflict=true;
    else{
     mine={rev:x.rev+1,picks:x.picks};
     const next={room:db.room,votes:{...db.votes,[x.id]:mine}};
     try{
      fs.writeFileSync(state+'.tmp',JSON.stringify(next),{mode:0o600});fs.renameSync(state+'.tmp',state);db=next;
     }catch(e){return reply(503)}
    }
   }
   let counts={},voters=0,total=0;
   for(let v of Object.values(db.votes)){if(v.picks.length)voters++;for(let k of v.picks){counts[k]=(counts[k]||0)+1;total++}}
   reply(200,JSON.stringify({mine:{...mine,id:x.id,poll:'ppt-342-v1'},counts,total,voters,conflict}))
  })
 });
 app.requestTimeout=15000;app.headersTimeout=10000;
 app.on('error',err=>{console.error(err.code==='EADDRINUSE'?'端口 8946 正在使用，请勿重复启动。':'启动失败，请检查内网地址和权限。');process.exitCode=1});
 app.listen(port,host,()=>console.log('把以下地址发给组内同事，在同一内网打开。保持窗口开启，按 Ctrl+C 停止。\nhttp://'+authority+room))
}
