from pathlib import Path
import json,base64,sys,re
d=Path(__file__).resolve().parent
root=d.parents[1];sys.path.insert(0,str(root))
from scripts.core.renderer_html import build_page_html
from scripts.shared.icons import ICON_PATHS,get_icon_svg
media=root/'assets/curated_media'
m=json.loads((media/'manifest.json').read_text())
m['marks']=json.loads((media/'marks/index.json').read_text())['marks']
dedup={}
for k,v in ICON_PATHS.items():dedup.setdefault(v,[]).append(k)
from scripts.shared.media_tools import ICON_KEYWORDS
names=json.loads((d/'icon_names.json').read_text(encoding='utf-8'))
history=json.loads((d/'ids.json').read_text(encoding='utf-8'))
order={uid:i for i,uid in enumerate(history)}
m['icons']=[]
for aliases in dedup.values():
 aliases.sort(key=lambda a:order.get('icon_'+a,len(order)))
 key=aliases[0]
 terms=list(dict.fromkeys(t for alias in aliases for t in ICON_KEYWORDS.get(alias,())))
 name=names.get(key) or (terms[0] if terms else key)
 m['icons'].append(dict(id='icon_'+key,tag=' '.join([name,*aliases,*terms]),keys=aliases))
cats=['covers_16x9','chapters_16x9','insets_4x3','cutouts_png','icons','marks']
for category in cats:
 m[category].sort(key=lambda r:order.get(r['id'],len(order)))
all_ids=[r['id'] for c in cats for r in m[c]]
if len(set(all_ids))!=len(all_ids) or len(order)!=len(history):raise ValueError("重复素材 ID")
if missing:=set(history)-set(all_ids):raise ValueError(f"不能丢弃旧投票项 {missing}")
dest=d/'deck' ;dest.mkdir(exist_ok=True)
topics=['季度经营回顾','研发平台建设','制造质量提升','市场与供应链','经营分析与预算','团队学习与成长','产品设计分享']
subs=['回顾目标进展，明确下一季度的优先事项','从基础架构到业务应用','沿着生产流程找出关键控制点','从区域需求到交付计划','把资源投入放在关键业务上','从一次项目实践到一堂分享课','技术、体验与设计语言']
inset='研发空间 产线协作 电池模组 光学检测 风洞测试 战略研讨 园区供电 交通枢纽 精密测量 算力资源 架构设计 海外发运 线下培训 数据洞察 车灯设计 空间动线 个人计划 绿色办公 材料评审 品牌表达 园区服务 团队共创 城市生态 阅读空间 创意探索 出海计划 头脑风暴 能源调度 学习空间 业务增长 业务拓展 学习笔记'.split()
cut='新能源出行 电池技术 芯片研发 产品发布 智能制造 云端算力 绿色能源 信息安全 充电体验 目标管理 数据洞察 设备协作 业务增长 海外市场 团队表彰 个人学习 创意提案 绿色办公 海运交付 数据分析 知识管理 里程碑管理 新人启航 跨团队合作 智能座舱 环境感知 智能驾驶 电驱技术 越野体验 终端展厅 AI 助手研发 数据看板 数据平台 多端体验 流程自动化 成本管理 伙伴合作 目标跟进 能力进阶 质量预警 供应链管理 经验分享 质量认证 低碳发展 团队沟通 办公效率 城市能源 客户服务 工业互联 智能仓储 文档归档 时间管理 通知管理 项目看板 学习笔记 人才培养'.split()
cut[30:32]=['AI 助手','神经网络']
cut.extend(r['tag'].split()[0] for r in m['cutouts_png'][len(cut):])

office=[
 ('行政服务','提交申请前，先确认用印范围和审批人'),
 ('财务指南','核对票据、费用归属与提交时间'),
 ('会议组织','提前发出议程，明确需要决定的事项'),
 ('学习发展','从报名到结业，跟进每次练习'),
 ('员工建议','收集改进提案，逐项反馈处理进展'),
 ('信息安全','按岗位申请权限，定期复核使用范围'),
 ('差旅服务','确认出行安排，准备客户拜访材料'),
 ('团队协作','让分散办公的成员及时同步项目进展')]
def el(t,b,**kw): els.append(dict(elementType=t,elementId='e'+str(len(els)),bounds=b,**kw))
def T(x,y,w,h,s,f,c=None,b=True,a='left'):
 el('text',[x,y,w,h],content=dict(text=s,fontSize=f,color=c or ink,bold=b,align=[a,'middle']))
def B(x,y,w,h,c): el('shape',[x,y,w,h],shapeName='rect',fill=dict(type='solid',color=c))
def P(x,y,w,h,src=None):el('image',[x,y,w,h],src=src or r['file'],fit=dict(mode='contain'))
def I(key,x,y,sz,c):el('icon',[x,y,sz,sz],iconName='fas:'+key,fill=dict(type='solid',color=c))
def head(k,title):
 T(58,40,825,24,k,15,acc);T(55,78,865,58,title,34);B(58,157,844,1,'#D9E1ED')
def uri(raw,mime='svg+xml'):return 'data:image/'+mime+';base64,'+base64.b64encode(raw).decode()
pages=[];rows=[]
deck=dict(version='v2',title='PPT 素材应用示例',size=[960,540],pages=pages)
for cat,k in enumerate(cats):
 for i,r in enumerate(m[k]):
  els=[];uid=r['id'];name=r['tag'].split()[0].replace('3D主体','').replace('3D道路','道路')
  dark=r.get('tone')=='dark';ink='#142748';muted='#4C607A';acc=['#2650C9','#0A766D','#8A4C2A','#6942B4'][i%4];bg=dict(type='solid',color='#FFFFFF')
  if cat<2:
   bg=dict(type='image',src=r['file'])
   shade='#101D34' if dark else '#FFFFFF'
   if dark:ink='#FFFFFF';acc='#8BDEFF';muted='#E3EDF8'
   el('shape',[0,0,960,540],shapeName='rect',fill=dict(type='gradient',angle=0,stops=[dict(position=x,color=shade,alpha=a) for x,a in [(0,.88),(.31,.74),(.71,0),(1,0)]]))
   if cat==0:
    j=int(r.get('scenario','01')[:2])-1
    title,sub={54:('项目周会','本周进展与下周安排'),55:('新人入职培训','从第一次实践开始'),53:('全球供应链布局','从区域需求到交付计划'),52:('智能制造实践','产线协作与过程质量控制')}.get(i,(topics[j],subs[j]))
    T(60,60,400,30,'内部分享    /    专题汇报',16,acc)
    T(56,178,565,79,title,49);B(60,277,55,5,acc);T(60,308,601,42,sub,21,ink,False)
   else:
    title,sub=[('项目背景','为什么要从这个环节开始？'),('阶段成果','哪些做法值得保留？'),('下一步计划','谁来推进，如何验收？')][i%3]
    T(58,100,330,117,f'0{i%3+1}',87,acc)
    T(58,248,611,78,title,48);T(60,343,530,40,sub,22,ink,False)
  elif cat==2:
   title=inset[i] if i<len(inset) else name
   P(42,73,497,388)
   T(583,84,300,29,'专题研讨    /    议程',15,acc)
   T(580,131,345,65,title,36)
   for j,t in enumerate(['我们要解决什么问题？','已有方案有哪些局限？','下一步如何验证？']):
    y=239+j*70;T(582,y,41,35,'0'+str(j+1),16,acc);T(623,y,300,35,t,19,ink,False)
    B(582,y+50,310,1,'#D9E1ED')
  elif cat==3:
   bg['color']=['#F0F5FC','#F1F7F5','#FBF6F1','#F6F4FC'][i%4]
   label,subtitle=office[i-57] if 0<=i-57<len(office) else ('项目实践','项目回顾与经验交流')
   T(58,68,520,26,'内部分享    /    '+label,15,acc)
   T(55,184,440,74,cut[i],45);T(58,273,434,48,subtitle,19 if i>=57 else 23,muted,False);B(58,391,54,5,acc)
   P(482,51,439,439)
  elif cat==4:
   head('项目管理    /    评审议程','本期评审的三个重点')
   others=[('target','目标确认','对齐本期范围'),('list-check','任务分工','明确责任与期限'),('flag','后续计划','确定验收日期'),('clock','时间安排','核对项目排期')]
   choices=[x for x in others if x[0] not in r['keys']]
   entries=[choices[0],(r['keys'][0],name,'讨论方案与风险'),choices[-1]]
   for j,(key,label,t) in enumerate(entries):
    x=58+293*j
    I(key,x,227,61,acc if j==1 else muted);T(x,314,245,47,label,26);T(x,377,245,34,t,18,muted,False)
    B(x,438,236,3,acc if j==1 else '#D9E1ED')
  else:
   if i>=64:  # Later marks default to a neutral example, not the original corner decoration.
    head('周会纪要    /    行动项','本周优先处理的事项')
    P(94,209,285,194)
    T(440,230,450,70,'周五前完成方案评审',29)
    T(442,321,410,48,'确认负责人和下一次复核时间。',18,muted,False)
   elif i<8:
    head('流程改善    /    交接','问题登记与跟进')
    T(80,268,242,55,'提交问题',30,ink,True,'center')
    P(342,245,252,96)
    if i==7:
     for j,t in enumerate(['产品组评估','研发组排查']):T(625,239+70*j,237,42,t,24)
    else:T(610,268,253,55,'确认负责人',30,ink,True,'center')
   elif i<16:
    head('项目周会    /    提醒','本周需要确认的事项')
    if i==15:P(224,208,64,66)
    elif i in [11,14]:P(288,222,365,126)
    elif i in [12,13]:P(323,308,301,38)
    else:P(304,271,338,55)
    T(191,243,556,78,'周五前提交初稿',40,ink,True,'center')
    T(128,376,691,40,'评审人将在下周一集中反馈。',21,muted,False,'center')
   elif i<24:
    head('团队协作    /    回顾','复盘会上，每人分享一个具体案例')
    T(59,245,417,53,'这周有哪些新发现？',31)
    T(60,315,440,42,'用一件事，讲清原因和下一步行动。',20,muted,False)
    if i in [18,19]:P(571,188,292,294)
    else:
     B(561,218,306,236,'#F1F5FD')
     if i<18:P(633,193,160,52)
     elif i in [20,22,23]:P(789,184,57,106)
     else:P(538,199,110,57)
    T(602,282,231,45,'分享提示',24);T(602,344,221,59,'从最意外的结果\n开始讲起。',19,ink,False)
   elif i<28:
    P(102 if i%2==0 else 764,122 if i%2==0 else 326,85,70)
    T(140,189,680,150,'好的复盘，能让下一次选择\n变得更容易。',39,ink,True,'center')
    T(293,404,374,35,'团队复盘讨论题',17,acc,True,'center')
   elif i<40:
    j=(i-28)%6;title=['明确目标','梳理需求','确定方案','试点运行','验证效果','复盘推广'][j]
    if i<34:
     head('项目管理    /    工作方法','项目推进的六个步骤')
     for b,t in enumerate(['明确目标','梳理需求','确定方案','试点运行','验证效果','复盘推广']):
      x=58+291*(b%3);y=220+130*(b//3)
      if b==j:P(x,y,58,58)
      else:T(x,y,58,58,str(b+1),25,muted,True,'center')
      T(x+74,y,180,58,t,23,ink if b==j else muted)
    else:
     P(75,102,240,139);T(84,275,701,86,title,51);T(87,379,435,43,'项目推进方法分享',21,muted,False)
   elif i<48:
    head('项目周会    /    本周进展','试点工作跟进清单')
    for j,(t,s) in enumerate([('开放测试环境','研发组'),('提交试点报告','项目组'),('汇总用户反馈','产品组')]):
     y=201+90*j;T(62,y,329,45,t,22);T(433,y,148,45,s,20,muted,False)
     if j==1:P(699,y-5,171,55)
     else:T(700,y,163,45,['已确认','','待核对'][j],19,muted,False,'center')
     B(59,y+65,840,1,'#DAE4EE')
   elif i<56:
    head('效率改善    /    周会','把两次重复填写合成一次')
    for j,t in enumerate(['各组填表后再次汇总','共用一份进度表']):
     x=72+479*j
     if i<52 and i%2==j:P(x,220,155,55)
     else:T(x,220,215,55,['原流程','新流程'][j],20,acc)
     T(x,302,350,56,t,26)
    if i>=52:P(410,281,119,88)
   else:
    if i<59:P(371,7,542,525)
    elif i<61:P(0,0,960,540)
    else:P(544,194,397,325)
    T(70,134,430,38,'年度回顾    /    结语',18,acc);T(66,201,768,81,'把经验留给下一次。',45)
    T(70,331,487,45,'谢谢大家，欢迎交流。',21,muted,False)
  page=dict(pageType='cover' if cat==0 else 'content',background=bg,elements=els)
  fn=uid+'.page';pages.append(fn);(dest/fn).write_text(json.dumps(page,ensure_ascii=False))
  source=build_page_html(deck,page,dest)
  style=source.split('.slide-canvas {')[1].split('}')[0].replace(chr(34),chr(39))
  html=source.split('<body>')[1].split('</body>')[0].replace('class="slide-canvas"',f'class="slide-canvas" style="{style}"')
  if k=='icons':url=uri(get_icon_svg(r['keys'][0],'#3B4E8A',96).encode())
  else:
   orig=(media/r['file']).resolve()
   html=html.replace(orig.as_uri(),'__src__')
   assert '__src__' in html and 'file:' not in html,html[:560]
   url=uri(orig.read_bytes()) if orig.suffix.lower()=='.svg' else uri((d/'thumb'/(uid+'.webp')).read_bytes(),'webp')
  rows.append(dict(id=uid,c=cat,i=i,n=name,t=r['tag']+' '+uid+' '+r.get('file','')+' '+('深色' if dark else '浅色' if cat<2 else ''),url=url,slide=html))
# Append new entries without renumbering existing examples.
pairs=sorted(zip(rows,pages),key=lambda pair: order.get(pair[0]['id'],len(order)))
rows[:],pages[:]=map(list,zip(*pairs))
(dest/'deck.pptd').write_text(json.dumps(deck,ensure_ascii=False))
assert [r['id'] for r in rows[:len(history)]]==history
(d/'rows.json').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
print(len(rows), 'ok')
