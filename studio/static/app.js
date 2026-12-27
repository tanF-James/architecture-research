"use strict";
const $ = s => document.querySelector(s);
const dialog = $("dialog");
const paths = {
 image:"M3 4h18v16H3zM3 16l5-5 4 4 3-3 6 6M16 8a1 1 0 1 1-2 0 1 1 0 0 1 2 0",
 trash:"M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
 chevron:"M9 5l7 7-7 7",
 explore:"M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0ZM16 8l-2.6 5.4L8 16l2.6-5.4Z",
 library:"M4 4v16M8 4v16M12 4v16M16 5l4 14",
 compare:"M10 4H3v16h7zM21 4h-7v16h7z", update:"M3 12a9 9 0 1 0 2-6L3 9m0-5v5h5m4-2v5l3 2",
 folder:"M3 19h18V7H10L8 4H3z", plus:"M12 5v14M5 12h14", check:"m4 12 5 5L20 6",
 edit:"m4 16-1 5 5-1L21 7l-4-4zM14 6l4 4", x:"m6 6 12 12M18 6 6 18",
 search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
 grid:"M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
 list:"M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1",
 pin:"M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0Zm-4.5 0a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z",
 link:"M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2",
 globe:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-8 10 0 20 8-10 0-20Z",
 down:"M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4", arrow:"M4 12h16m-6-6 6 6-6 6",
 open:"M6 18 18 6M6 6h12v12", help:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 5 2l-2 2v1m0 3v.2",
 menu:"M3 6h18M3 12h18M3 18h18", box:"m3 7 9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5m-9 5v10",
 file:"M5 2h10l4 4v16H5ZM9 11h6M9 15h4M14 2v5h5",
 bookmark:"M6 3h12v18l-6-4-6 4Z", layers:"m2 7 10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5",
 settings:"M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8ZM13 15h4v4h-4Z",
};
const ic = (key,size=18) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`;
const h = t => String(t ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
const btn = (act,text,icon="",cl="",id="",title="") => `<button type="button" data-act="${act}" data-id="${h(id)}" class="${cl}" ${title?`title="${h(title)}" aria-label="${h(title)}"`:""}>${icon?ic(icon):""}${h(text)}</button>`;
const ib = (a,i,t,id="",cl="") => btn(a,"",i,"icon "+cl,id,t);
const stamp = t => t ? new Date(t*1000).toLocaleString("zh-CN",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"}) : "尚未检查";
paths.hub=paths.folder;
paths.vault=paths.image;
paths.reports=paths.file;
paths.recall="M15 17a8 8 0 1 1 4-6l2 7-6-1zM8 10h6M8 13h3";
const nav = {explore:"发现案例",library:"案例库",compare:"对比研究",reports:"项目成果",vault:"本地资料",update:"更新动态",recall:"问研究库",hub:"项目与课题"};
const cBy = id => p.cases.find(c=>c.id===id);
const sBy = id => p.cases.flatMap(c=>c.sources).find(s=>s.id===id);
const children = c => p.cases.filter(x=>x.parent===c.id);
const materials = c => [c,...children(c)].flatMap(x=>x.sources);
const status = s => db.history.sources.find(x=>x.product===s.id);
const sourcesLabel = c => `${materials(c).length} 份资料 · ${new Set(materials(c).map(s=>s.group)).size} 个来源组`;
const plate = c => cover(c);
const ext = (s,name) => s.url ? disconnected()&&!s.local?`<small>${h(name||s.label)} · 需联网</small>`:
 `<a href="${h(s.url)}" target="_blank" rel="noopener noreferrer">${h(name||s.label)}${ic("open",15)}</a>` : h(name||s.label);
let db,p,view="explore",mode=localStorage.atlasMode||"grid",scope="rank",filter="",limit=10,compareIds=[],waiting=false,toastTimer,watcher;
const local = (removed=false)=>p.cases.filter(c=>!c.parent&&!p.library.includes(c.id)&&!!c.shelved===removed);
const offTopic = c=>db.offTopic?.includes(c.id)||false;
const online = ()=>local().filter(c=>c.origin==="联网"&&!c.codex)
 .sort((a,b)=>Number(offTopic(a))-Number(offTopic(b))||b.discovered-a.discovered);
function pool(){
 if(view==="library")return (scope==="rank"?p.library:batchSaved(scope)).map(cBy);
 if(scope==="batch")return batchCandidates();
 if(scope==="rank")return db.order.map(cBy);
 if(scope==="online")return online();
 if(scope==="codex")return codexCandidates();
 return local(scope==="removed");
}
const pending = ()=>db.history.events.filter(e=>!e.reviewed);
const isLead = c=>c.origin==="联网"&&!c.seen&&!c.shelved&&!c.parent&&!p.library.includes(c.id);
const leads = ()=>p.cases.filter(isLead);
const errCount = ()=>db.history.sources.filter(s=>s.error&&sBy(s.product)?.track).length;
function say(msg){
 clearTimeout(toastTimer);$("#toast").textContent=msg;$("#toast").hidden=false;
 toastTimer=setTimeout(()=>$("#toast").hidden=true,3500);
}
async function api(payload,project,images=[]){
 const url=images.length?"/api/images":"/api"+(project?"?project="+encodeURIComponent(project):"");
 const response=await fetch(url,{
   method:payload?"POST":"GET",headers:{"X-Studio":"1","Content-Type":images.length?"application/octet-stream":"application/json"},
   body:images.length?imageBody(payload,images):payload?JSON.stringify(payload):undefined});
 if(payload?.action==="export"&&response.ok)return response.blob();
 const data=await response.json();
 if(!response.ok)throw Error(data.error);
 return data;
}
function setData(data){
 db=data;p=db.project;localStorage.atlasProject=p.id;
 compareIds=compareIds.filter(id=>p.library.includes(id));
 clearTimeout(watcher);
 watcher=setTimeout(refresh,db.busy?1300:db.intake?.enabled&&view==="vault"?8000:30000);
}
async function refresh(){
 if(waiting){watcher=setTimeout(refresh,1500);return}
 try{
  const prev=db, data=await api(null,p.id);
  if(prev!==db)return;
  if(waiting){watcher=setTimeout(refresh,1500);return}
  setData(data);
  if(prev.busy&&!db.busy){
    const r=p.runs[0];
    say(db.error || (r&&r.at!==prev.project.runs[0]?.at?`检索完成 · 新增 ${r.new.length} 条，${r.errors.length} 项提示，见更新动态`:"复查完成，请查看更新动态"));
  }
  const synced=JSON.stringify(prev.project.codexRuns||[])!==JSON.stringify(p.codexRuns||[]);
  const removedChanged=JSON.stringify(prev.project.cases.filter(c=>c.shelved).map(c=>c.id))!==
    JSON.stringify(p.cases.filter(c=>c.shelved).map(c=>c.id));
  const batchChanged=["activeBatch","draft","seeds","library","batches"].some(k=>JSON.stringify(prev.project[k])!==JSON.stringify(p[k]))||prev.project.rounds.length!==p.rounds.length;
  const portfolioChanged=prev.offline!==db.offline||["designs","projects","localImages"].some(k=>JSON.stringify(prev[k])!==JSON.stringify(db[k]))||
   (view==="vault"&&["enabled","imported","pending","skipped","missing","errors","cases"].some(k=>JSON.stringify(prev.intake?.[k])!==JSON.stringify(db.intake?.[k])));
  if(portfolioChanged||batchChanged||synced||removedChanged||prev.busy!==db.busy||JSON.stringify(prev.history)!==JSON.stringify(db.history)||p.runs[0]?.at!==prev.project.runs[0]?.at||JSON.stringify(prev.guide)!==JSON.stringify(db.guide)){
   // Only the recall form is inside #page. All other edit forms live in the dialog.
   if(view==="recall")return renderSidebar();
   const field=document.activeElement;
   const caret=field?.id==="filter"&&[field.selectionStart,field.selectionEnd,field.selectionDirection];
   render();
   if(caret&&$("#filter")){
    $("#filter").focus({preventScroll:true});
    $("#filter").setSelectionRange(...caret);
   }
  }
 }catch{say("本地服务连接中断，请确认启动窗口仍在运行");watcher=setTimeout(refresh,12000)}
}
document.addEventListener("visibilitychange",()=>{
 if(!document.hidden&&p){clearTimeout(watcher);refresh()}
});
async function mutate(action,data={},images=[]){
 if(p.activeBatch&&["batchNew","batchSwitch","batchRename","draft","refine","confirm","add","search","dismiss"].includes(action)){
  data={batchId:p.activeBatch,...data};
 }
 const result=await api({...data,action,project:p.id},null,images);
 setData(result);
 return result.selected;
}
async function load(pid,link=null){
 let data;
 try{data=await api(null,pid)}catch(e){
  if(link?.has("topic")){
   $("#page").innerHTML='<p>无法打开此课题，请检查链接和工作台。</p><a href="/">返回本机工作台</a>';
   throw e;
  }
  if(!pid||p)throw e;
  data=await api();
 }
 const switching=p&&p.id!==data.project.id;
 compareIds=[];setData(data);
 if(switching)localStorage.setItem(foldKey(p.design),"open");
 if(link?.get("view")==="vault")return go("vault");
 if(link?.get("view")==="reports"){
  reportFile=link.get("file")||"";
  return go("reports");
 }
 if(link?.get("view")==="recall")return go("recall");
 if(link?.get("view")==="hub")return go("hub");
 if(link&&!link.has("case")&&mainMedia.includes(link.get("kind"))){
  return go("explore",link.get("kind"));
 }
 if(link?.get("inbox")==="1"&&!link.has("case"))return go("explore","","codex");
 go((db.showcase||designOf(p.design).exampleReady)&&p.library.length&&!p.draft.length&&!p.seeds.length?"library":"explore");
 if(link?.has("case")){
  const c=cBy(link.get("case")),kind=link.get("kind");
  if(!c||c.parent)return say("该案例已移除或合并，请在课题内重新查找");
  if(!kind)return detail(c.id);
  if(mediaOf(c).some(m=>m.kind===kind))return album(c.id+"/"+kind);
  detail(c.id);say("未找到该类图件，请核对案例档案");
 }
}
function go(v,kind="",tab="rank"){
 view=v;scope=tab;filter="";mediaKind=kind;limit=10;
 if(v==="vault"&&db.intake?.enabled){clearTimeout(watcher);watcher=setTimeout(refresh,8000)}
 if(v==="compare"&&!compareIds.length)compareIds=p.library.slice(0,4);
 dialog.close();document.body.classList.remove("menu");render();window.scrollTo(0,0);
}
function renderSidebar(){
 const count={library:p.library.length,update:pending().length+leads().length+errCount()};
 document.title=(["vault","hub","reports"].includes(view)?nav[view]:p.name)+" · 筑迹";
 $("#side").innerHTML=`<div class="brand"><img src="/mark.svg" alt=""><b>筑迹</b><small>CASE ATLAS</small></div>
  <div class="label">${disconnected()?"离线模式":db.showcase?"独立示例工作台":"工作台"}</div>
  <nav>${Object.entries(nav).map(([k,v])=>`<button class="${view===k?"active":""}" data-act="go" data-id="${k}">${ic(k,20)}${v}${count[k]?`<small>${count[k]}</small>`:""}</button>`).join("")}</nav>
  ${topicMenu()}
  <div class="push"></div>${btn("help","使用指南","help","guide")}
  <button class="local" data-act="settings"><i></i>${db.busy?"检查中":p.paused?"自动检查已暂停":"已保存至本机"}${ic("settings",17)}</button>`;
}
function render(){
 const query="?topic="+encodeURIComponent(p.id)+(view==="explore"&&scope==="codex"?"&inbox=1":["vault","hub","recall","reports"].includes(view)?"&view="+view:"")+
  (view==="reports"&&reportFile?"&file="+encodeURIComponent(reportFile):"");
 if(location.search!==query)history.replaceState(null,"",query);
 renderSidebar();
 const crumb=view==="vault"?`${btn("go","项目与课题","","","hub")}<span>/</span><strong>${filesGroup?h(designOf(filesGroup).name):"全部项目"}</strong>`:
  view==="hub"?"<strong>项目管理</strong>":`${btn("go",designOf(p.design).name,"","","hub")}<span>/</span><button data-act="project" title="编辑课题">${h(p.name)}</button>`;
 $("#bar").innerHTML=`${ib("menu","menu","打开导航","","mobile")}<div class="crumb">${ic("folder",17)}${crumb}</div><div class="push"></div>
 ${view==="reports"?btn("makeReport","生成成果","plus","primary","reports"):view==="vault"?btn("doc","添加文件","plus","primary"):view==="update"?btn("settings","订阅设置","settings","outline"):view==="recall"?btn("model","模型设置","settings","outline"):view==="hub"?btn("design","新建项目","plus","primary"):btn("journal","课题笔记","file","outline")+btn("add","添加案例","plus","outline")}
 ${view==="library"||view==="compare"?btn("makeReport","生成成果","down","primary"):""}`;
 const explore=view==="explore";
 $("#page").innerHTML=`<div class="heading"><h1>${nav[view]}</h1>
 ${view==="hub"&&!db.designs.some(g=>g.exampleReady)?btn("examples","添加离线示例","image","outline"):""}
 ${view==="library"&&db.showcase&&db.guide?btn("guide","调研指引","layers","text"):""}
 ${explore||view==="library"?`<div class="batch-actions">${btn("batches","选案批次","update","text")}${btn("batchNew","新建批次","plus","outline")}</div>`:""}</div>
 ${db.busy||db.error?`<button class="notice" data-act="go" data-id="update">${h(db.busy||db.error)} · 查看动态 ${ic("arrow",15)}</button>`:""}
 ${explore?`<div class="question"><div><div class="over">${ic("layers",16)}研究问题</div>
 <h2>${h(p.question)} ${ib("project","edit","编辑研究问题")}</h2>${batchBar()}${p.focus||p.seeds.length?`<p>精筛重点 · ${h(p.focus||"按已选案例的空间做法继续检索")}</p>`:""}</div>
 ${disconnected()?btn("groupFiles","本地资料","vault","primary",p.design):btn("search","联网检索","globe","primary")}</div>${scope==="batch"?"":codexPanel()}`:""}
 ${explore||view==="library"?toolbar():view==="compare"?comparison():view==="hub"?hub():view==="reports"?reportsPage():view==="vault"?localPage():view==="recall"?recallPage():updates()}`;
 if($("#gallery"))gallery();
 tray();
}
function toolbar(){
 if(view==="library"&&scope!=="rank"&&!batchSaved(scope).length)scope="rank";
 const tabs=[["rank","相关案例",db.order.length],["all","全部候选",local().length]];
 if(online().length)tabs.splice(1,0,["online","联网线索",online().length]);
 else if(scope==="online")scope="rank";
 const inbox=codexCandidates();
 if(inbox.length||p.codexRuns?.length||scope==="codex")tabs.splice(1,0,["codex","Codex 候选",inbox.length]);
 const removed=local(true).length;
 if(removed)tabs.push(["removed","已移除",removed]);
 else if(scope==="removed")scope="all";
 const review=view==="explore"&&["rank","online","all"].includes(scope)&&db.offTopic?.length;
 return `<div class="toolbar"><div class="tabs">${view==="explore"?tabs.map(([key,label,n])=>`<button data-act="scope" data-id="${key}" class="${scope===key?"current":""}">${label}<small>${n}</small></button>`).join(""):`<b>正式案例 · ${pool().length}</b>${batchSelect()}`}</div>
 <div class="search">${ic("search",16)}<input id="filter" type="search" placeholder="筛选名称、地点、标签" value="${h(filter)}" aria-label="筛选案例"></div>
 ${disconnected()?btn("go","离线模式","vault","outline photo-switch","vault"):btn("pictures",pictures?"关闭原站图":"显示原站图","box","outline photo-switch")}
 <div class="switch">${ib("mode","grid","图版视图","grid",mode==="grid"?"sel":"")}${ib("mode","list","列表视图","list",mode==="list"?"sel":"")}</div></div>
 ${mediaFilters()}
 ${view==="explore"&&scope==="batch"?`<div class="unmatched">仅显示本批勾选、初选保留、手动添加和检索到的候选。${btn("scope","查看相关案例","arrow","text","rank")}</div>`:""}
 ${review?`<div class="unmatched">有 ${db.offTopic.length} 条联网线索未匹配当前课题，已从相关案例中排除。${btn("reviewUnmatched","查看并移除","trash","text")}</div>`:""}
 <div id="gallery"></div>`;
}
function empty(title,hint,action="go",label="去发现案例",icon="explore",id="explore"){
 return `<div class="empty">${ic(icon,36)}<h3>${h(title)}</h3><p>${h(hint)}</p>${btn(action,label,"","outline",id)}</div>`;
}
function gallery(){
 const lib=view==="library", inbox=!lib&&scope==="codex";
 const list=pool().filter(c=>hasMedia(c,mediaKind)).filter(c=>[c.name,c.en,c.city,c.year,c.architect,c.category,...c.tags,c.memo,c.route,c.access,c.summary,c.interpretation,c.codex?c.reason:"",...materials(c).flatMap(s=>[s.label,s.excerpt])].join(" ").toLowerCase().includes(filter.trim().toLowerCase()));
 const shown=list.slice(0,limit);
 $("#gallery").innerHTML=list.length?`<div class="gallery ${mode}">${shown.map((c,i)=>{
 const checked=(lib?compareIds:p.draft).includes(c.id);
 const meta=[c.city,c.architect,c.year].filter(Boolean).join("  ·  ");
 const match=c.origin==="联网"&&db.reasons[c.id];
 const subtitle=meta||(c.codex?publisher(c.sources[0].url):match||c.reason)||"地点与设计方待核实";
 const label=c.shelved?"已移除":offTopic(c)?"未匹配课题":p.seeds.includes(c.id)?"初选保留":lib?c.priority||"已入库":c.codex?"Codex 候选":c.origin==="联网"?(c.related?.length?"疑似同案":"联网线索"):c.origin==="手动"?"手动添加":"";
 return `<article class="case ${checked?"picked":""}${inbox?" inbox-case":""}${lib?"":" candidate-case"}">
 <button class="detail" data-act="detail" data-id="${c.id}">
 <div class="image">${cover(c,mediaKind)}<span class="index">${h(label)||(c.origin==="索引"?"专业站索引":"")||"Nº "+String(i+1).padStart(2,"0")}</span>${amounts(c)}</div>
 <div class="info"><h3 title="${h(c.name)}">${h(c.name)}</h3>
 <div class="meta" title="${h(subtitle)}">${ic(meta?"pin":"link",14)}<span>${h(subtitle)}</span></div>
 <div class="reason">${h((c.codex&&c.reason)||c.route||c.sources[0].excerpt||"打开资料，补充案例判断")}</div>
 <div class="chips">${(c.tags.length?c.tags:[c.category,c.origin==="联网"?"待核实":c.sources[0].kind]).slice(0,2).map(t=>`<span>${h(t)}</span>`).join("")}
 <small title="${sourcesLabel(c)}">${ic("link",14)}${materials(c).length}</small></div></div>
 </button>${c.shelved?"":`<button class="pick" data-act="pick" data-id="${c.id}" aria-pressed="${checked}" title="${lib?"加入对比":"勾选候选"}" aria-label="选择${h(c.name)}">${ic("check",16)}</button>`}
 ${lib?"":`<div class="line inbox-links">
 ${inbox||mediaOf(c).length?codexAlbum(c):""}${c.sources[0].url?ext(c.sources[0],"项目原文"):""}
 ${c.shelved?btn("restore","恢复","update","text restore",c.id,"恢复 · "+c.name):btn("dismiss","移除","trash","remove",c.id,"移除 · "+c.name)}</div>`}
 </article>`}).join("")}</div>
 ${shown.length<list.length?btn("more","显示更多","","more outline"):""}
 <footer>${disconnected()?"离线模式 · 仅加载本地图件与示意图":pictures?"原站图由发布方提供 · 标为示意的图版仅供辨识":"当前使用本地图版或摘要 · 显示原站图将直接访问图片来源"}</footer>`:
 (filter||mediaKind)?empty("未找到匹配项","换一个名称、地点或标签试试。","clear","清空筛选","search"):
 lib?empty("还没有正式案例","在发现页勾选案例并确认入库，也可以从已知网址添加。","go","去发现案例","library"):
 scope==="batch"?empty("本批还没有候选","从共享候选中勾选，或在本批发起检索。","scope","选择相关案例","explore","rank"):
 inbox?empty("暂无待入库的 Codex 候选",p.codexRuns?.length?"已入库和补图的案例可在同步记录中查看。移除的案例可在「已移除」找回。":"本课题同步的候选会显示在这里，确认后才会入库。","go",p.codexRuns?.length?"查看同步记录":"查看相关案例","update",p.codexRuns?.length?"update":"explore"):
 empty("本地暂无更多相关案例","从 ArchDaily、谷德、有方查找实景、平面与剖面，或向研究库提问找回旧课题。","search","检索专业站","globe");
}
function tray(){
 const lib=view==="library", ids=lib?compareIds:p.draft;
 const unmatched=lib?0:ids.filter(id=>db.offTopic?.includes(id)).length;
 $("#tray").innerHTML=(lib||view==="explore"&&scope!=="removed")&&ids.length?`<div class="tray">${ic("check")}<b>已选 ${ids.length} 项</b>${btn("deselect","清空","","quiet")}<div class="push"></div>
 ${unmatched?`<small>${unmatched} 项未匹配</small>`:""}
 ${lib?"":btn("dismissSelected","移除所选","trash","remove")}
 ${lib?btn("go","对比研究","compare","primary","compare"):btn("refine",p.seeds.length?"调整精筛":"提交初选","layers",p.seeds.length?"outline":"primary")+btn("confirm",p.seeds.length?"确认入库":"直接入库","bookmark",p.seeds.length?"primary":"outline")}</div>`:"";
}

const fields={summary:"空间特点",route:"出入动线",access:"开放条件"};
function period(s){
 if(!s.start&&!s.end)return "";
 const d=new Date(), today=[d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
 return `<small class="period">${h(s.start||"未注明")} 至 ${h(s.end||"未注明")} · ${s.end&&s.end<today?"已过期，请复核":s.start&&s.start>today?"尚未生效":"日期范围内"}</small>`;
}
function decisions(c){
 const keys=materials(c).map(s=>status(s)?.key);
 return db.history.events.filter(e=>keys.includes(e.source)&&p.decisions[e.id]?.choice==="采纳")
 .map(e=>`<p>${h(e.dimension)} · ${h(p.decisions[e.id].note)} ${period(p.decisions[e.id])}</p>`).join("");
}
function fact(c,k){
 const refs=c.sources.map((s,i)=>s.fields.includes(k)?`<button data-act="ref" data-id="${s.id}" class="ref" title="${h(s.label)}">${i+1}</button>`:"").join("");
 return h(c[k]||"待核实")+refs;
}
function comparison(){
 if(!p.library.length)return empty("从两座建筑开始比较","先将候选案例入库，就能逐项核对动线和开放条件。","go","选择案例","compare");
 const cases=compareIds.map(cBy);
 const controls=`<div class="line"><p>${h(p.question)}</p>${btn("choose","选择对比案例","settings","outline")}</div>`;
 if(!cases.length)return controls+empty("请勾选对比案例","一次最多比较 6 个案例。","choose","选择案例","compare");
 return controls+`<div class="matrix"><table><thead><tr><th>比较维度<br>${disconnected()?"离线模式":btn("pictures",pictures?"关闭原站图":"显示原站图","","text")}</th>${cases.map(c=>`<th><button data-act="detail" data-id="${c.id}">${plate(c)}${h(c.name)}</button></th>`).join("")}</tr></thead><tbody>
 ${mediaComparison(cases)}
 ${Object.entries({city:"地点",architect:"设计方",year:"项目年份",...fields,notes:"迁移建议 · 推断",interpretation:"我的判断",decisions:"已采纳复核",gap:"待核实",memo:"笔记",sources:"资料依据"}).map(([k,label])=>`<tr><th>${label}</th>${cases.map(c=>`<td>${k==="sources"?btn("detail",sourcesLabel(c),"link","text",c.id):k==="decisions"?decisions(c)||"—":k in fields?fact(c,k):h(c[k]||(k==="memo"||k==="gap"?"—":"待核实"))}</td>`).join("")}</tr>`).join("")}
 </tbody></table></div><footer>各列可独立换图 · 楼层名称与比例以原图为准 · 点击数字核对来源</footer>`;
}
function eventCard(e){
 const item=db.history.sources.find(x=>x.key===e.source);
 const owner=p.cases.find(c=>c.sources.some(s=>s.id===item.product));
 const d=p.decisions[e.id];
 return `<section class="block"><div class="line"><h3>${h(owner.name)} · ${h(e.dimension)}</h3><small>${stamp(e.detected)}</small></div>
 <p>${h(item.label)} · ${d?.choice||"待核实"}</p>
 <div class="diff">${[["此前","removed","old_id"],["本次","added","new_id"]].map(([label,key,id])=>`<div>${btn("snapshot",label+"原文","file","text",e[id])}<p>${h(e[key]||"无对应片段")}</p></div>`).join("")}</div>
 ${d?`<p>${h(d.note)}${period(d)}</p>`:""}
 <div class="actions">${btn("detail","查看案例","","outline",owner.parent||owner.id)}${btn("review",e.reviewed?"重新复核":"复核变化","","primary",e.id)}</div></section>`;
}
function updates(){
 const tracked=db.history.sources.filter(s=>sBy(s.product)?.track);
 const active=p.subscription.length>0;
 const done=db.history.events.filter(e=>e.reviewed);
 const latest=p.codexRuns?.[0];
 const otherLeads=leads().filter(c=>!latest?.new.includes(c.id)&&!latest?.updated.includes(c.id));
 return `<div class="line"><p>${p.paused?"自动检查已暂停":active?"每周检索 · 下次 "+stamp(p.nextRun):"尚未订阅检索"}　·　${tracked.length} 份资料复查中</p>${btn("scan","立即检查","update","primary")}</div>
 ${db.error?`<p class="warning">${h(db.error)}</p>`:""}
 ${codexPanel()}
 ${pending().map(eventCard).join("")}
 ${otherLeads.length?`<h3 class="section">新线索 · ${otherLeads.length}</h3>${otherLeads.map(c=>`<div class="line record">${btn("detail",c.name,"globe","text",c.id)}${btn("seen","标为已读","","outline",c.id)}</div>`).join("")}`:""}
 ${!latest&&!pending().length&&!otherLeads.length&&!tracked.length&&!p.runs.length?empty("还没有检查记录","订阅一组查询，或在案例详情为某个来源开启每日复查。","search","设置检索订阅","update"):""}
 ${tracked.length?`<h3 class="section">来源状态</h3>${tracked.map(s=>`<div class="record line"><div><b>${h(s.label)}</b><p>最近检查 ${stamp(s.checked)}　·　上次成功 ${stamp(s.success)}</p>
 ${s.error?`<div class="warning">${h(s.error)}</div>`:""}</div>
 ${s.latest?btn("snapshot","查看快照","file","outline",s.latest):""}</div>`).join("")}`:""}
 ${p.runs.length?`<h3 class="section">检索记录</h3>${p.runs.map(r=>`<section class="record"><b>${stamp(r.at)}　·　${h(r.provider)}　·　新增 ${r.new.length} 条，重复 ${r.repeated} 条</b><p>${r.batch?h(batchName(r.batch))+" · ":""}${r.queries.map(h).join("  /  ")}</p><div class="warning">${r.errors.map(h).join("<br>")}</div>
 ${(r.coverage||[]).map(t=>`<p>${h(t.name)} · 在线 ${t.live} 条，索引 ${t.local} 条　${h(t.query||"仅本地文章索引")}</p>`).join("")}
 ${r.withheld?.length?`<details><summary>其余结果 · ${r.withheld.length} 条未列为候选</summary>${r.withheld.map(s=>`<p>${ext(s)}　${h(s.reason)}</p>`).join("")}</details>`:""}</section>`).join("")}`:""}
 ${p.rounds.length?btn("batches","历次选案 · 按批次查看","update","text"):""}
 ${done.length?`<details><summary>已复核 · ${done.length}</summary>${done.map(eventCard).join("")}</details>`:""}
 ${db.history.truncated?"<p>仅显示最近 200 条变化。</p>":""}`;
}
function modal(title,body,kind="",footer=""){
 dialog.className=kind;
 dialog.innerHTML=`<div class="modal-head"><h2 id="dialog-title">${h(title)}</h2>${ib("close","x","关闭")}</div><div class="body">${body}</div>${footer?`<div class="foot">${footer}</div>`:""}`;
 if(!dialog.open)dialog.showModal();
 dialog.querySelector(".body").scrollTop=0;
}
const input=(name,title,v="",hint="",req=false,type="text",max=240)=>`<label>${h(title)}<input type="${type}" name="${name}" placeholder="${h(hint)}" value="${h(v)}" maxlength="${max}" ${req?"required":""}></label>`;
const area=(name,title,v="",hint="",req=false,n=3,max=5000)=>`<label>${h(title)}<textarea name="${name}" rows="${n}" maxlength="${max}" placeholder="${h(hint)}" ${req?"required":""}>${h(v)}</textarea></label>`;
const select=(name,title,options,v)=>`<label>${title}<select name="${name}">${options.map(opt=>{const [k,t]=Array.isArray(opt)?opt:[opt,opt];return `<option value="${h(k)}" ${k===v?"selected":""}>${h(t)}</option>`}).join("")}</select></label>`;
const checkbox=(key,t,checked=false,v="yes")=>`<label class="checkbox"><input type="checkbox" name="${key}" value="${h(v)}" ${checked?"checked":""}>${h(t)}</label>`;
const validity=s=>`<div class="pair">${input("start","适用起日",s?.start,"",false,"date")}${input("end","适用止日",s?.end,"",false,"date")}</div>`;
function form(action,title,content,submit="保存",id=""){
 modal(title,`<form id="edit" data-action="${action}" data-id="${h(id)}">${content}<p class="warning" id="error"></p></form>`,"",
  btn("close","取消","","outline")+`<button form="edit" class="primary" type="submit">${submit}</button>`);
 if(action==="refine"||action==="confirm")$("#edit").dataset.ids=JSON.stringify(p.draft);
 if(p.activeBatch)$("#edit").dataset.batch=p.activeBatch;
}
function showSource(s,i){
 const st=status(s);
 return `<section class="source" id="s-${s.id}"><div class="line"><b>${i+1}. ${ext(s)}</b><small>${h(s.kind)}</small></div>
 <p>${h(s.excerpt||(s.media?.some(m=>m.local)?"本地图件已保存在本课题，可在图集中查看。":"尚无摘录，请打开原始资料核实。"))}</p>
 ${s.locator?`<p>${h(s.locator)}</p>`:""}${period(s)}
 ${s.afterText||s.beforeText?`<p>网页复查范围 · ${h(s.afterText||"页首")} 至 ${h(s.beforeText||"页尾")}</p>`:""}
 <small>${h(s.date||"日期未披露")}　·　${h(s.group)}${s.fields.length?"　·　"+s.fields.map(k=>fields[k]).join(" / "):""}</small>
 ${st?`<p>上次成功 ${stamp(st.success)}</p>${st.error?`<div class="warning">${h(st.error)}</div>`:""}`:""}
 <div class="source-actions">${!s.url?(s.ever?btn("revise","修订文字","edit","text",s.id):""):s.kind==="图件"?"":btn("track",s.track?"停止每日复查":"开启每日复查","update","text",s.id)}
 ${st?.latest?btn("snapshot","原文快照","file","text",st.latest):""}
 ${publisher(s.url)?btn("drawings",s.media?.length?"更新图件索引":"提取图件","layers","text",s.id):""}</div>
 ${s.mediaError?`<p class="warning">${h(s.mediaError)} · 可直接打开原文核实</p>`:""}</section>`;
}
function detail(id,ref){
 let c=cBy(id);
 if(c.parent)c=cBy(c.parent);
 const lib=p.library.includes(c.id),picked=p.draft.includes(c.id);
 const possible=p.cases.filter(x=>x.id!==c.id&&!x.parent&&!x.shelved&&(c.related?.includes(x.id)||[x.name,x.en].some(n=>n&&[c.name,c.en].some(m=>m&&(m.includes(n)||n.includes(m))))));
 modal("案例档案",`${mediaSummary(c)}
 <div class="line"><h2>${h(c.name)}</h2>${ib("edit","edit","编辑档案与批注",c.id)}</div>
 <p>${h([c.en,c.city,c.architect,c.year].filter(Boolean).join("  ·  "))}</p>
 ${lib&&c.admittedIn?btn("batchLibrary","入库批次 · "+batchName(c.admittedIn),"library","text",c.admittedIn):""}
 <div class="chips">${c.tags.map(t=>`<span>${h(t)}</span>`).join("")}</div>
 <p class="highlight">${h((c.codex&&c.reason)||db.reasons[c.id]||(p.seeds.includes(c.id)?"初选保留":c.origin==="联网"?"检索线索，项目身份与内容需人工核实":p.question))}</p>
 ${Object.entries(fields).map(([key,label])=>`<div class="fact"><b>${label}</b><div>${fact(c,key)}</div></div>`).join("")}
 ${c.notes?`<div class="fact"><b>迁移建议<br>（推断）</b><div>${h(c.notes)}</div></div>`:""}
 ${decisions(c)?`<h3>已采纳复核</h3>${decisions(c)}`:""}
 <div class="line section"><h3>我的研究</h3>${btn("edit","编辑笔记","edit","text",c.id)}</div>
 <p>${h([c.priority,c.reading||"未读",c.interpretation,c.gap?"待核实 · "+c.gap:"",c.memo].filter(Boolean).join("\n"))}</p>
 <div class="line section"><h3>${sourcesLabel(c)}</h3>${btn("source","补充资料","plus","text",c.id)}</div>
 <p>同组资料可能沿用同一份供稿。摘录为转述或个人记录，请回看原文。</p>
 ${materials(c).map(showSource).join("")}
 ${children(c).map(x=>`<div class="record"><b>并入档案 · ${h(x.name)}</b><p>${h([x.interpretation,x.memo,x.gap].filter(Boolean).join("\n"))}</p>${btn("split","拆分至候选","","outline",x.id)}</div>`).join("")}
 ${possible.length?`<p class="warning">疑似同案 · ${possible.map(x=>h(x.name)).join("、")}</p>`:""}
 <div class="actions">${c.shelved?"":btn("merge","合并同案","","outline",c.id)}${lib?btn("return","移回候选","","outline",c.id):""}</div>`,"drawer",
 (!lib&&!c.shelved?btn("dismiss","移除","trash","remove",c.id):"")+btn("export","导出档案","down","outline",c.id)+(c.shelved?btn("restore","恢复候选","update","primary",c.id):lib?btn("edit","编辑档案","edit","primary",c.id):btn("detailPick",picked?"取消勾选":"勾选案例","check","primary",c.id)));
 if(ref){
   const target=$("#s-"+ref);
   target?.classList.add("referenced");
   target?.scrollIntoView({block:"center"});
 }
}
function readingFields(c){
 if(c.origin==="精选")return "";
 const options=[["","请选择出处"],...c.sources.map((s,i)=>[s.id,(i+1)+". "+s.label])];
 return `<details><summary>核对空间、动线与开放条件</summary><p>打开资料核对后，再将简短记录写进比较表。</p>${Object.entries(fields).map(([k,v])=>
 area(k,v,c[k],"未核实的内容请留空",false,2,1000)+select(k+"Ref",v+"出处",options,c.sources.find(s=>s.fields.includes(k))?.id)).join("")}</details>`;
}

function addForm(id){
 form("add",id?"补充资料 · "+cBy(id).name:"添加案例",
 (id?"":input("name","案例名称 *","","建筑或项目名称",true)+`<div class="pair">${input("city","城市")}${input("category","类型","","如图书馆")}</div>`+input("architect","设计方"))+
 imagePicker()+
 input("url","公开来源链接","","https://…",false,"url",3000)+
 area("excerpt","资料摘录或本地正文","","图片、链接或文字至少提供一项。已有图片时可留空。",false,3,20000)+
 `<details><summary>来源信息与适用日期</summary>${input("label","资料名 / 图名")}
 <div class="pair">${select("kind","类型",[["","按内容识别"],"设计说明","项目报道","运营公告","图件","个人记录"])}${select("field","关联判断",[["","未指定"],...Object.entries(fields)])}</div>
 ${input("locator","出处定位","","页码、图号、署名或章节")}${input("group","同稿组","","留空自动分组，同稿请复用已有组名",false,"text",80)}
 ${input("date","资料日期","","例如 2026-01-01",false,"text",40)}${validity()}</details>
 <details><summary>限定网页复查范围（可选）</summary>
 <p>填写正文前后的固定文字，排除推荐内容和导航。标记本身不计入正文。若找不到标记，保留旧快照并提示复查失败。</p>
 ${input("afterText","从此文字之后开始","","如文章发布日期",false,"text",160)}
 ${input("beforeText","到此文字之前结束","","如相关推荐",false,"text",160)}</details>`+
 (id?"":checkbox("save","已确认此案例，直接加入案例库")),id?"保存资料":"添加案例",id);
 bindImagePicker($("#edit"));
}
function help(){
 modal("使用指南",`<h3>01　用设计问题找案例</h3><p>在左侧点击项目名展开或收起课题。可在「项目与课题」创建医院、酒店或其他设计项目。按问题新建课题，本地先查索引，再到「联网检索」核对关键词，向建筑专业站找案例。</p><h3>看图与积累</h3><p>按实景、平面或剖面筛选。浏览器默认从发布方加载图件，可以点「关闭原站图」停止预览。打开图集，点图放大、滚动查看并写读图记录。图件类别依据题注或文件名，比例和细节请回到原图核对。</p><h3>找回旧课题</h3><p>在「问研究库」输入要解决的问题，查看命中片段并引用到当前课题。模型设置可选，连接后可以辅助查词与归纳。</p>
 <h3>添加本地图件</h3><p>在「添加案例」或档案的「补充资料」中选择、拖入或粘贴图片。可逐张调整图名和类型。填写案例名并选好图片后可直接保存。原图留在本机，关闭原站图后仍可查看。导出档案只包含图名、类型和读图记录。</p>
 <h3>02　按批次选案</h3><p>在同一课题下可新建多批。点「选案批次」可以重命名、切换或查看过程。勾选会自动保存，跨天可继续。可以直接入库，也可多次调整精筛。确认时取消勾选的项目会留在本批，全部入库后自动准备下一批。</p>
 <p>点「本批清单」查看本批勾选、初选保留和手动新增或检索的候选。各批共享课题资料，案例入库或移除后也会从其他批次的待选名单移出。案例库可以按入库批次查看。</p>
 <p>点卡片下方的「移除」，或勾选多项后点「移除所选」。移除只影响当前课题，原网址再次检索时会跳过，随时可在「已移除」中恢复。</p>
 <h3>03　比较、批注和复查</h3><p>在案例库勾选最多六项对比。点数字查看来源。导出压缩包包含对比表和独立的 Markdown 档案。开启每日复查后，首次读取建立基线，后续变化交给你复核。可用本地文字尝试修订。</p>
 <h3>本地数据</h3><p>在「本地资料」里添加图片和项目文件，切换离线模式后仍可查看。原站链接需联网。备份前请停止本地服务，再复制完整资料目录。</p><p class="shelf-path">${h(db.root)}</p>`);
}
function settings(){
 modal("订阅设置",`<h3>每周检索</h3><p>${p.subscription.length&&p.subscriptionSites?.length?h(p.subscriptionSites.join(" · "))+"<br>":""}${p.subscription.map(h).join("<br>")||"尚未订阅，设置查询后勾选每周重查。"}</p>
 <div class="actions">${btn("search","设置检索","globe","outline")}${p.subscription.length?btn("unsubscribe","取消每周订阅","","outline"):""}</div>
 <h3 class="section">每日来源复查</h3><p>在案例详情逐条开启。首次读取会访问该网页并保存基线。动态网页、登录页和 PDF 可能无法读取。请只添加有权保存的资料。</p>
 ${p.cases.flatMap(c=>c.sources.filter(s=>s.track&&s.url).map(s=>`<div class="record line">${h(s.label)}${btn("track","停用","","outline",s.id)}</div>`)).join("")}
 <p>自动检查仅在程序运行时进行，暂停只影响当前课题，已发出的请求仍会完成。</p>`,"",
 btn("stop","停止本地服务","","outline")+btn("pause",p.paused?"恢复自动检查":"暂停自动检查","update","primary"));
}
function reviewRemoval(ids){
 if(!ids.length)throw Error("请先选择候选案例");
 const list=ids.map(id=>{
  const c=cBy(id);
  const tag=p.seeds.includes(id)?"初选保留":p.draft.includes(id)?"已勾选":"";
  return checkbox("case",c.name+(tag?" · "+tag:""),true,id);
 }).join("");
 form("dismiss","从本课题移除候选",`<p>请核对以下 ${ids.length} 项，取消勾选即可保留。</p>
  <div class="removal-list">${list}</div>
  <p>移除会取消本课题所有批次中对应的勾选和初选保留。再次检索同一网址时会跳过。资料和笔记保留，可在「已移除」恢复。</p>`,"确认移除");
}
async function chooseOne(id){
 const lib=view==="library", ids=[...(lib?compareIds:p.draft)];
 if(ids.includes(id))ids.splice(ids.indexOf(id),1);else ids.push(id);
 if(lib){
  if(ids.length>6)throw Error("一次最多比较六项");
  compareIds=ids;
 }else await mutate("draft",{ids});
 render();
}
async function act(a,id){
 const c=cBy(id);
 switch(a){
 case "go":if(id==="vault")filesGroup=filesKind="";if(id==="reports")reportFile="";return go(id);
 case "reportFolder":{
  const [design,file]=id.split("/");
  await api({action:"openReportFolder",design,id:file,project:p.id});
  return;
 }
 case "copyReport":{
  const file=designOf(p.design).files.find(f=>f.id===id&&f.report);
  if(!file?.location||!navigator.clipboard)throw Error("请选中文件路径后复制");
  await navigator.clipboard.writeText(file.location);say("已复制文件路径");return;
 }
 case "makeReport":return chooseReport(id);
 case "folderToggle":case "folderNow":case "folderOpen":return manageFolder(a);
 case "inbox":return go("explore","","codex");
 case "fold":return toggleGroup(id);
 case "menu":document.body.classList.toggle("menu");return;
 case "switch":return load(id);
 case "close":dialog.close();return;
 case "mode":localStorage.atlasMode=mode=id;render();return;
 case "scope":
  if(dialog.open)return go("explore","",id);
  scope=id;limit=10;filter=mediaKind="";render();return;
 case "batches":return batchHistory();
 case "batchLibrary":compareIds=[];return go("library","",id);
 case "batchSwitch":{
  await mutate(a,{id});
  go("explore");say("已切换到"+batchName(p.activeBatch));return;
 }
 case "batchNew":case "batchRename":{
  const fresh=a==="batchNew",batch=p.batches?.find(b=>b.id===id);
  return form(a,fresh?"新建选案批次":"重命名选案批次",
   `<p>${h(p.name)} · 第 ${fresh?(p.batches?.length||0)+1:id} 批</p>`+
   input("name","批次名称（选填）",batch?.name||"","例如  首层开放空间、空中花园",false,"text",48)+
   (fresh?"<p>当前勾选和精筛重点会自动保存。新批次从空清单开始，可随时切回。各批共用本课题的候选和案例库。</p>":""),
   fresh?"创建并切换":"保存名称",id);
 }
 case "clear":filter=mediaKind="";render();return;
 case "mediaFilter":mediaKind=mediaKind===id?"":id;limit=10;render();return;
 case "more":limit+=10;gallery();return;
 case "pick":return chooseOne(id);
 case "dismiss":return reviewRemoval([id]);
 case "dismissSelected":return reviewRemoval(p.draft);
 case "reviewUnmatched":return reviewRemoval(db.offTopic);
 case "restore":{
  await mutate("restore",{ids:[id]});
  dialog.close();render();say("已恢复到全部候选");return;
 }
 case "detailPick":dialog.close();if(view!=="explore")go("explore");return chooseOne(id);
 case "deselect":if(view==="library")compareIds=[];else await mutate("draft",{ids:[]});render();return;
 case "detail":return detail(id);
 case "ref":return detail(p.cases.find(x=>x.sources.some(s=>s.id===id)).id,id);
 case "search":return searchForm();
 case "help":return help();
 case "settings":return settings();
 case "stop":return modal("停止本地服务？","<p>所有课题都会停止检查，已保存的资料仍在本机。重新打开 studio.cmd 即可继续。</p>","",btn("close","取消","","outline")+btn("shutdown","确认停止","","primary"));
 case "shutdown":{
  await api({action:"shutdown"});clearTimeout(watcher);dialog.close();
  document.body.innerHTML='<div class="empty"><h2>已停止本地服务</h2><p>重新打开 studio.cmd 即可继续研究。</p></div>';
  return;
 }
 case "source":return addForm(id);
 case "add":return addForm("");
 case "create":case "project":{
   const obj=a==="create"?{}:p;
   return form(a,a==="create"?"新建课题":"编辑课题",designSelect(a==="create"&&id?id:p.design)+input("name","课题名称",obj.name,"如校园体育馆共享",true,"text",48)+
    area("question","研究问题",obj.question,"学校体育馆夜间向社区开放，如何分隔学生和访客动线？",true,4,500)+
    `<p>${a==="project"?"修改研究问题会重新匹配案例，清除各批当前精筛条件及本课题每周检索订阅。各批勾选、历史记录和笔记会保留。":"将先在本地索引中查找相关案例。需要更多资料时可自行开启联网检索。"}</p>`,a==="create"?"创建并查找":"保存修改");
 }
 case "refine":case "confirm":return form(a,a==="refine"?"提交初选 · 继续精筛":"确认入库",
  `<div class="over">${h(batchName(p.activeBatch))}</div><p>${h(p.question)}</p>`+
  (a==="refine"?p.draft.map(key=>`<div class="record">${h(cBy(key).name)}</div>`).join(""):
    `<div class="removal-list">${p.draft.map(key=>checkbox("admit",cBy(key).name,true,key)).join("")}</div>`)+
  (a==="refine"?area("focus","初选理由与补查重点",p.focus,"如保留独立入口做法，补查夜间门禁与读者资格",false,3,300)+
  "<p>精筛重点只影响本批，可以再次调整，也可以先切换到另一批。</p>":"<p>默认仅以上案例进入案例库。取消勾选可将对应案例留在本批，全部入库后自动准备下一批。入库案例会退出其他批次的待选名单。</p>"),a==="refine"?"重新匹配":"确认入库");
 case "choose":return form("choose","选择对比案例","<p>最多选择六座建筑。</p>"+p.library.map(k=>checkbox("case",cBy(k).name,compareIds.includes(k),k)).join(""),"更新对比");
 case "edit":return form(a,"编辑档案",input("name","名称",c.name,"",true)+`<div class="pair">${select("priority","阅读优先级",[["","未标记"],"A","B","C"],c.priority)}${select("reading","阅读状态",["未读","精读中","已读"],c.reading)}</div>`+
 area("interpretation","我的判断",c.interpretation,"哪些空间做法适合当前设计？")+area("gap","待核实",c.gap,"还需要什么证据？",false,2)+area("memo","研究笔记",c.memo,"记录初选理由、看图笔记或关键词")+
 readingFields(c)+`<details><summary>补充基本信息</summary>${input("en","外文名",c.en)}<div class="pair">${input("city","城市",c.city)}${input("year","年份",c.year)}</div>${input("architect","设计方",c.architect)}${input("category","建筑类型",c.category)}</details>`,"保存档案",id);
 case "revise":return form(a,"修订本地文字",area("excerpt","保存后会立即与上一版对比",sBy(id).excerpt,"",true,10,20000),"保存并对比",id);
 case "merge":{
  const targets=p.cases.filter(x=>x.id!==id&&!x.parent&&!x.shelved);
  return form(a,"合并同案",`<p>将「${h(c.name)}」的来源和批注归到以下主档，原档保留，可在主档拆回候选。</p>`+select("parent","选择主档",[["","请选择"],...targets.map(x=>[x.id,x.name])]),"确认合并",id);
 }
 case "track":case "split":case "pause":case "seen":case "unsubscribe":case "return":case "scan":{
  const enabled=a==="track"?!sBy(id).track:a==="pause"?!p.paused:false;
  const owner=a==="track"?p.cases.find(x=>x.sources.some(s=>s.id===id)):null;
  await mutate(a==="scan"?"both":a,{id,enabled});dialog.close();render();
  if(owner)detail(owner.parent||owner.id,id);
  say(db.busy||"已更新");return;
 }
 case "review":{
  const d=p.decisions[id],e=db.history.events.find(x=>x.id===Number(id));
  return form(a,"复核 · "+e.dimension,`<p>此前　${h(e.removed||"无对应片段")}</p><p>本次　${h(e.added||"无对应片段")}</p>`+select("choice","处理方式",["待核实","采纳","保留原判","忽略"],d?.choice)+
  area("note","复核意见 · 采纳时必填",d?.note,"例如仅在节假日期间改走另一入口")+validity(d)+"<p>采纳的意见单独显示在档案和对比表中，原始记录与笔记不变。</p>","保存复核",id);
 }
 case "snapshot":{
  const item=await api({project:p.id,action:"evidence",version:Number(id)});
  return modal("原文快照 · "+stamp(item.captured),`<pre>${h(item.body)}</pre>`,"drawer");
 }
 case "export":{
  const ids=id?[id]:view==="compare"?compareIds:view==="library"?pool().map(c=>c.id):p.library;
  if(!ids.length)throw Error("请先选择要导出的案例");
  const blob=await api({action:a,project:p.id,ids});
  const link=document.createElement("a");link.href=URL.createObjectURL(blob);link.download=(c?c.name:p.name)+" · 研究档案.zip";link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);say("已生成对比表与独立档案");return;
 }
 default:return researchAction(a,id);
 }
}
async function submit(f){
 const a=f.dataset.action,id=f.dataset.id,values=new FormData(f);
 if(a==="generate")return submitReport(values);
 const data={...Object.fromEntries(values),id,subscribe:values.has("subscribe"),save:values.has("save")};
 if(f.dataset.batch){
  if(f.dataset.batch!==p.activeBatch)throw Error("选案批次已切换，请关闭后重新打开");
  data.batchId=f.dataset.batch;
 }
 if(a==="dismiss"){
  const ids=values.getAll("case");
  if(!ids.length)throw Error("请至少勾选一项，或取消移除");
  await mutate(a,{ids});
  dialog.close();render();say(`已移除 ${ids.length} 项，可在「已移除」恢复`);return;
 }
 if(a==="choose"){
  const selected=values.getAll("case");
  if(!selected.length||selected.length>6)throw Error("请选择 1 至 6 项");
  compareIds=selected;dialog.close();render();return;
 }
 if(a==="confirm"||a==="refine")data.ids=JSON.parse(f.dataset.ids);
 if(a==="confirm"){
  data.admit=values.getAll("admit");
  if(!data.admit.length)throw Error("请选择至少一个案例入库");
 }
 if(a==="review")data.event=id;
 if(await researchSubmit(a,data,values))return;
 const images=f.readImages?await f.readImages():[];
 const added=await mutate(a,data,images);
 if(a==="create"||a==="project")localStorage.setItem(foldKey(p.design),"open");
 dialog.close();
 if(a==="batchNew"){go("explore");say("已切换到"+batchName(p.activeBatch));return}
 if(a==="batchRename"){render();batchHistory();return}
 if(a==="confirm"){
  compareIds=[];
  if(p.draft.length){
   go("explore","","batch");say(`已入库 ${data.admit.length} 项，本批仍勾选 ${p.draft.length} 项`);
  }else{
   go("library");say(`已入库 ${data.admit.length} 项，发现案例已切换到${batchName(p.activeBatch)}`);
  }
  return;
 }
 if(a==="create"||a==="project"||a==="refine"||a==="search")go("explore");
 else if(a==="add"&&!id)go(data.save?"library":"explore");
 else render();
 if(a==="add"||a==="edit")detail(added||id);
 if(a==="merge")detail(data.parent);
 if(a==="revise")go("update");
 say(a==="search"?"已开始检索，完成后会提示":a==="refine"?"已按初选重新匹配，可继续联网补查":"已保存");
}
async function run(fn){
 if(waiting)return;
 waiting=true;
 try{await fn()}catch(e){
  if(dialog.open){
    let error=$("#error");
    if(!error){error=document.createElement("p");error.className="warning";error.id="error";dialog.querySelector(".body").append(error)}
    error.textContent=e.message;error.scrollIntoView({block:"nearest"});
  }else say(e.message);
 }finally{waiting=false}
}
document.addEventListener("click",e=>{
 const b=e.target.closest("[data-act]");
 if(b)run(()=>act(b.dataset.act,b.dataset.id));
 if(e.target===$("#shade"))document.body.classList.remove("menu");
 if(e.target===dialog){
  const r=dialog.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();
 }
});
document.addEventListener("submit",e=>{e.preventDefault();run(()=>submit(e.target))});
document.addEventListener("input",e=>{if(e.target.id==="filter"){filter=e.target.value;limit=10;gallery()}});
if(typeof window.addEventListener==="function"){
 for(const event of ["online","offline"])window.addEventListener(event,()=>{if(p)render()});
}
const entryLink=new URLSearchParams(location.search);
run(()=>entryLink.get("topic")?load(entryLink.get("topic"),entryLink):load(localStorage.atlasProject,entryLink.has("view")?entryLink:null));
