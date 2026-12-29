"use strict";
// Project folders contain topics. All attachments and annotations stay with their topic.
// A first visit shows published images. Only an explicit opt-out keeps them off.
let pictures=localStorage.getItem("atlasOriginals")!=="no";
const disconnected=()=>!!db?.offline||(typeof navigator!=="undefined"&&navigator.onLine===false);
let groupFilter="",filesGroup="",filesKind="";
const storedImages=()=>db.localImages||[];
const offlineControl=()=>btn("offline",db.offline?ui("恢复联网"):ui("切换离线模式"),"globe","outline");
let recallResult=null, recallQuery="", recallScope="", replyText="", recallOrigin="";
let viewer=null, lastMode="pro";
const designOf = id => db.designs.find(g=>g.id===id)||{name:ui("未归档")};
const topicOf = id => db.projects.find(t=>t.id===id);
const designSelect = id=>select("design",ui("所属项目"),db.designs.map(g=>[g.id,g.name]),id);
const modelOn = ()=>!disconnected()&&db.model.mode!=="off";
const modelLabel = ()=>modelOn()?(db.model.mode==="ollama"?ui("本机 Ollama"):"OpenAI")+" · "+db.model.name:ui("模型未连接");
function projectGroups(){
 return db.designs.map(g=>({...g,topics:db.projects.filter(t=>t.design===g.id)}))
  .filter(g=>g.topics.length||g.files?.length||!["unfiled","sample"].includes(g.id))
  .sort((a,b)=>Number(["sample","unfiled"].includes(a.id))-Number(["sample","unfiled"].includes(b.id)));
}
const foldKey=id=>"atlasGroup:"+id;
function expanded(id){
 const state=localStorage.getItem(foldKey(id));
 return state===null?id===p.design:state==="open";
}
function foldTitle(g,region){
 const name=region==="tree"&&db.showcase?g.name.replace(/^示例 · /,""):g.name;
 return `<button class="fold-title" data-act="fold" data-id="${h(g.id)}" title="${h(g.name)}"
 aria-expanded="${expanded(g.id)}" aria-controls="${region}-${h(g.id)}">
 ${ic("chevron",15)}${ic("folder",16)}<b>${h(name)}</b><small aria-label="${g.topics.length} ${ui("个课题")}">${g.topics.length}</small></button>`;
}
function toggleGroup(id){
 const open=!expanded(id);
 localStorage.setItem(foldKey(id),open?"open":"closed");
 document.querySelectorAll('[data-act="fold"]').forEach(button=>{
  if(button.dataset.id!==id)return;
  button.setAttribute("aria-expanded",String(open));
  document.getElementById(button.getAttribute("aria-controls")).hidden=!open;
 });
}
function topicMenu(){
 const groups=projectGroups().sort((a,b)=>Number(b.id===p.design)-Number(a.id===p.design));
 return `<div class="label projects">${ui("我的项目 ·")} ${groups.length}${ib("design","plus",ui("新建项目"))}</div>
 <div class="project-tree">${groups.map(g=>`<div class="tree-group ${g.id===p.design?"active-group":""}">
 ${foldTitle(g,"tree")}
 <div id="tree-${h(g.id)}" class="tree-topics" ${expanded(g.id)?"":"hidden"}>
 ${g.topics.map(t=>`<button data-act="switch" data-id="${h(t.id)}" class="project ${t.id===p.id?"here":""}" ${t.id===p.id?'aria-current="page"':""}>${ic("file",15)}<span>${h(t.name)}</span>${t.demo?"<small>"+ui("示例")+"</small>":""}</button>`).join("")}
 ${btn("create",ui("新建课题"),"plus","new-project",g.id)}</div></div>`).join("")}</div>`;
}
function hub(){
 const groups=projectGroups(),categories=[...new Set(groups.map(g=>g.category||"其他"))];
 if(!categories.includes(groupFilter))groupFilter="";
 return `<div class="plate-filters project-types" role="group" aria-label="${ui("按项目类别筛选")}">
 ${["",...categories].map(k=>`<button data-act="groupFilter" data-id="${h(k)}" aria-pressed="${groupFilter===k}">${h(ui(k)||ui("全部项目"))} <span>${groups.filter(g=>!k||g.category===k).length}</span></button>`).join("")}</div>
 ${groups.filter(g=>!groupFilter||g.category===groupFilter).map(g=>{
 const local=storedImages().filter(m=>m.design===g.id&&!m.missing),count=(g.files||[]).filter(f=>!f.missing).length;
 return `<section class="block folder-block">
 <div class="project-meta"><span>${h(ui(g.category||"其他"))}</span>${h(g.kind||ui("待定类型"))}
 ${btn("groupFiles",local.length+" "+(interfaceLanguage==="en"&&local.length===1?"image ·":ui("张图 ·"))+" "+count+" "+(interfaceLanguage==="en"&&count===1?"file":ui("份文件")),"folder","text",g.id)}</div>
 <div class="line folder-head">${foldTitle(g,"hub")}
 <div class="actions">${["sample","unfiled"].includes(g.id)?"":ib("design","edit",ui("编辑项目"),g.id)}${btn("create",ui("新建课题"),"plus","outline",g.id)}</div></div>
 <div id="hub-${h(g.id)}" ${expanded(g.id)?"":"hidden"}>
 <p>${h(g.brief)}</p>
 ${g.topics.map(t=>`<div class="line record">
 <button data-act="switch" class="topic-row" data-id="${h(t.id)}"><b>${h(t.name)}</b>
 <p>${h(t.question)}</p></button><small>${t.saved} ${t.saved===1&&interfaceLanguage==="en"?"case":ui("案")}</small>${ib("move","edit",ui("编辑或移动课题"),t.id)}</div>`).join("")||"<p>"+ui("还没有课题，点击右上角新建。")+"</p>"}
 </div></section>`}).join("")}`;
}
function localPage(){
 const groups=projectGroups();
 const docs=groups.filter(g=>!filesGroup||g.id===filesGroup).flatMap(g=>(g.files||[]).map(f=>({...f,group:g})));
 const all=storedImages().filter(m=>!filesGroup||m.design===filesGroup);
 const images=all.filter(m=>!filesKind||m.kind===filesKind);
 const gone=[...all,...docs].filter(m=>m.missing).length;
 const art=images.map(m=>`<article>
 <button class="shelf-img" data-act="localPlate" data-id="${h(m.id)}" ${m.missing?"disabled":""}>
 ${m.missing?ui("本机文件缺失"):`<img loading="lazy" decoding="async" src="${h(m.url)}" class="${m.kind==="实景"?"photo":""}" alt="${h(m.caption)}">`}
 <span>${h(ui(m.kind))}</span></button>
 <b>${h(m.caption)}</b><small>${h(m.name)}</small>
 <button data-act="switch" class="text" data-id="${m.topic}">${h(designOf(m.design).name.replace(/^示例 · /,""))} · ${h(topicOf(m.topic)?.name)}</button></article>`).join("");
 const documents=docs.map(f=>{
  const link="/files/"+f.group.id+"/"+f.id;
  const inline=["txt","md","pdf"].includes(f.ext);
  return `<div class="doc-row"><span>${h(f.ext.toUpperCase())}</span><div><b>${h(f.name)}</b>
  <small>${h(f.group.name)} · ${Math.ceil(f.size/1024)} KB</small>
  ${f.report?`<a href="${h(reportLink(f))}">${ui("查看成果位置")}</a>`:""}</div>
  ${f.missing?ui("文件缺失"):`${inline?`<a href="${link}" target="_blank" rel="noopener">${ui("查看")}</a>`:""}
  <a href="${link}?download=1" download="${h(f.name)}">${ui("下载")}</a>`}</div>`;
 }).join("");
 return `<div class="shelf-summary">
 <div><b>${disconnected()?ui("离线模式"):ui("本地存储")}</b><p>${db.offline?ui("已暂停自动检索、复查、模型请求与原站预览。"):disconnected()?ui("未检测到外网，本机资料仍可使用。"):ui("只列出已经复制到本机的资料。切换离线模式可暂停整个工作台的网络请求。")}</p></div>
 ${offlineControl()}</div>
 ${typeof intakePanel==="function"?intakePanel():""}
 <div class="shelf-tools"><select aria-label="${ui("选择资料项目")}" id="filesGroup">
 <option value="">${ui("全部项目")}</option>${groups.map(g=>`<option value="${g.id}" ${filesGroup===g.id?"selected":""}>${h(g.name)}</option>`).join("")}</select>
 <small>${all.filter(m=>!m.missing).length} ${ui("张本地图件 ·")} ${docs.filter(d=>!d.missing).length} ${ui("份项目文件")}</small></div>
 ${gone?`<p class="warning">${gone} ${ui("个文件在本机缺失，请检查备份。")}</p>`:""}
 <div class="line"><h2>${ui("图件")}</h2>${btn("chooseTopic",ui("添加图件"),"plus","text")}</div>
 <div class="plate-filters" role="group" aria-label="${ui("本地图件类型")}">${["",...new Set(all.map(m=>m.kind))].map(k=>
 `<button data-act="filesKind" data-id="${k}" aria-pressed="${k===filesKind}">${ui(k)||ui("全部图件")} <span>${all.filter(m=>!k||k===m.kind).length}</span></button>`).join("")}</div>
 <div class="local-grid">${art||"<p>"+ui("还没有图件。到相应课题添加案例或在案例档案里点「补充资料」，选择本地图片。")+"</p>"}</div>
 <div class="line section"><h2>${ui("项目文件")}</h2>${btn("doc",ui("添加文件"),"plus","text")}</div>
 ${documents||"<p>"+ui("可保存设计任务书、调研笔记、CAD 图纸和模型等项目资料。")+"</p>"}
 <details class="shelf-path"><summary>${ui("数据位置与备份")}</summary><p>${h(db.root)}<br>${ui("停止本地服务后，复制整个目录可备份项目、图片、文件和笔记。案例导出的压缩包只用于阅读。")}</p></details>`;
}

document.addEventListener("change",e=>{
 if(e.target.id==="filesGroup"){filesGroup=e.target.value;filesKind="";render()}
});
function journal(){
 form("journal",ui("课题笔记 ·")+" "+p.name,
 area("text",ui("添加研究记录"),"",ui("记录已验证的空间做法、尚缺的图件或讨论结论。可在其他项目中搜到。"),true,5)+
 `<h3>${ui("相关课题")}</h3>${btn("go",ui("从研究库引用"),"recall","text","recall")}
 ${p.references.map(id=>`<div class="line record">${btn("switch",topicOf(id)?.name||ui("原课题"),"link","text",id)}${btn("reference",ui("取消引用"),"","outline",id)}</div>`).join("")}
 ${p.journal.map(n=>`<div class="record"><small>${stamp(n.at)}</small><p>${h(n.text)}</p></div>`).join("")}`,ui("保存笔记"));
}
function knowledgeExcerpt(e){
 const text=e.excerpt,lower=text.toLowerCase();
 const terms=(e.highlights||[]).filter(Boolean).sort((a,b)=>b.length-a.length);
 let out="",start=0;
 for(let i=0;i<text.length;){
  const word=terms.find(t=>lower.startsWith(t,i));
  if(!word){i++;continue}
  out+=h(text.slice(start,i))+"<mark>"+h(text.slice(i,i+word.length))+"</mark>";
  i+=word.length;start=i;
 }
 return out+h(text.slice(start));
}
function knowledgeJump(event){
 const button=event.target.closest("button[data-knowledge]");
 if(!button)return;
 const topic=recallResult?.hits.find(r=>r.id===button.dataset.topic);
 const e=topic?.evidence[Number(button.dataset.knowledge)];
 if(!e)return;
 return run(async()=>{
  await load(topic.id);
  const stale=ui("原记录已变更，请重新查找旧研究。");
  if(e.journal){
   const note=p.journal.find(n=>n.id===e.journal);
   if(!note)throw Error(stale);
   return modal(ui("课题笔记 ·")+" "+p.name,`<small>${stamp(note.at)}</small><p>${h(note.text)}</p>`,
    "",btn("journal",ui("全部课题笔记"),"file","outline"));
  }
  if(e.event){
   const d=p.decisions[e.event];
   if(d?.choice!=="采纳")throw Error(stale);
   return modal(ui("已采纳复核 ·")+" "+p.name,`<small>${ui("事件")} ${h(e.event)} · ${stamp(d.at)}</small><p>${h(d.note)}${period(d)}</p>`,
    "",db.history.events.some(x=>String(x.id)===String(e.event))?btn("review",ui("查看变化"),"file","outline",e.event):"");
  }
  const c=cBy(e.case),original=cBy(e.originCase||e.case);
  if(!c||c.shelved||c.parent||!original||original.shelved||(original.parent||original.id)!==c.id||
   !original.sources.some(s=>s.id===e.source))throw Error(stale);
  if(!e.media)return detail(c.id,e.source);
  // The album order can change when sources are refreshed or merged.
  const at=mediaOf(c).findIndex(m=>m.id===e.media&&m.source.id===e.source);
  if(at<0)throw Error(stale);
  return viewPlate(c.id+"|"+at);
 });
}
function knowledgeEvidence(r,e,i){
 const pending=e.pending||e.field==="待核实";
 const label={identity:ui("案例信息"),route:ui("动线"),access:ui("开放条件"),summary:ui("空间特点"),
  caption:ui("仅供定位"),locator:ui("出处定位")}[e.key];
 const link=e.media?ui("打开图件与读图记录"):e.source?ui("定位资料"):e.journal?ui("查看笔记"):e.event?ui("查看复核"):"";
 const info=[e.caseName,e.batch&&roundNumber(e.batch),e.event&&ui("事件")+" "+e.event,
  e.sourceLabel,e.locator,ui(e.kind),e.key==="observation"&&e.caption,ui(e.level),e.at&&stamp(e.at)];
 const origin=[...new Set(info.filter(t=>t&&t!==e.excerpt))].join(" · ");
 return `<div class="evidence${pending?" knowledge-pending":""}">
 <div class="knowledge-meta"><b>${h(ui(e.field))}</b>
 ${label?`<small>${h(label)}</small>`:""}
 ${pending?`<strong>${e.field==="待核实"?ui("尚无结论"):ui("待核实")}</strong>`:""}</div>
 ${origin?`<small>${h(origin)}</small>`:""}
 <p>${knowledgeExcerpt(e)}</p>
 ${link||e.case?`<div class="knowledge-links">
 ${link?`<button type="button" class="text" data-topic="${h(r.id)}" data-knowledge="${i}">${ic("file",15)}${h(link)}</button>`:""}
 ${e.case?btn("crossDetail",ui("查看原档案"),"link","text",r.id+"/"+e.case):""}</div>`:""}
 </div>`;
}
function knowledgeCard(r,i){
 const onlyQuestions=r.evidence.every(e=>e.pending||["topic","focus","identity","caption","label","locator"].includes(e.key));
 return `<section class="block knowledge-card">
 <div class="knowledge-meta"><span class="over">[${i+1}]　${h(r.design)}</span>
 ${r.cross?"<span>"+ui("可跨类型对照")+"</span>":""}
 ${r.partial?"<span>"+ui("仅匹配单个空间，供延伸阅读")+"</span>":""}
 ${onlyQuestions?"<strong>"+ui("匹配片段未给出结论")+"</strong>":""}</div>
 <h2>${h(r.name)}</h2>
 ${r.matches.length?`<div class="chips" aria-label="${ui("匹配主题")}">${r.matches.map(t=>`<span>${h(t)}</span>`).join("")}</div>`:""}
 ${r.evidence.map((e,n)=>knowledgeEvidence(r,e,n)).join("")}
 <div class="actions">${btn("switch",ui("回到课题"),"folder","outline",r.id)}
 ${p.id===r.id?"<small>"+ui("当前课题")+"</small>":btn("reference",p.references.includes(r.id)?ui("取消引用"):ui("引用到当前课题"),"link","outline",r.id)}</div></section>`;
}
function recallPage(){
 document.addEventListener("click",knowledgeJump);
 const cards=recallResult?.hits||[];
 return `<div class="askbox"><div class="knowledge-title"><h2>${ui("之前的项目里，哪些做法值得再看？")}</h2>
 ${typeof researchOutputButton==="function"?researchOutputButton():""}</div>
 <form id="recall-form" data-action="recall">${area("query",ui("跨项目查找课题、笔记和案例"),recallQuery,ui("例如，做博物馆入口时，我想找回之前酒店前广场的开阔感是怎么处理的。"),true,3,800)}
 <div class="line">${select("design",ui("查找范围"),[["","所有项目"],...db.designs.map(g=>[g.id,g.name])],recallScope)}
 <button type="submit" class="primary">${ic("search")}${ui("查找旧研究")}</button></div></form>
 <div class="prompts">${btn("example",ui("医院的四类动线"),"","text","hospital")}${btn("example",ui("从酒店前庭到博物馆"),"","text","plaza")}</div></div>
 <div class="line tools-line"><small>${ui("本地检索 ·")} ${h(modelLabel())}</small>
 ${cards.length&&modelOn()?btn("answerReview",ui("让模型归纳"),"layers","primary"):btn("model",modelOn()?ui("模型设置"):ui("接入大模型"),"settings","outline")}</div>
 ${replyText?`<div class="block"><h3>${ui("模型归纳 · 请按编号回看证据")}</h3><p>${h(replyText)}</p></div>`:""}
 ${!recallResult?`<p>${ui("可以描述一个做法，例如“几栋楼怎么连起来，下雨不用撑伞？”也可以用图名或笔记中的词查找。未选用、未批注的公共目录不会计入个人研究。")}</p>`:
 cards.length?`<h3 class="section" role="status">${ui("找到")} ${cards.length} ${ui("个相关课题")}${cards.length===15?ui("（最多显示 15 个）"):""}</h3>
 ${cards.map(knowledgeCard).join("")}`:
 empty(ui("没有匹配的个人记录"),ui("换一个空间或使用者关键词试试，也可以把研究结论保存到课题笔记。"),"journal",ui("记录一条笔记"),"file")}`;
}
function modelForm(){
 form("configure",ui("模型设置"),select("mode",ui("推理服务"),[["off","关闭，仅本地匹配"],["ollama","本机 Ollama"],["openai","OpenAI Responses API"]],db.model.mode)+
 input("model",ui("模型名称"),db.model.name,ui("填写服务中可用的模型名，如 gpt-4.1-mini"),false,"text",120)+
 `<label>${ui("OpenAI API 密钥")}<input name="secret" type="password" autocomplete="off" maxlength="512" placeholder="${db.model.key?ui("已配置，留空继续使用"):ui("使用本机 Ollama 时留空")}"></label>
 <p>${ui("配置仅在本次服务进程内生效。Ollama 连接本机 11434 端口。使用 OpenAI 时可能产生 API 费用。")}</p>
 <p>${ui("只在你主动请求规划或归纳时发送预览的文字。网页、图像和项目文件不会自动交给模型。自动订阅使用已确认的查询词。")}</p>`,ui("应用设置"));
}
function answerReview(){
 modal(ui("确认模型输入"),`<p>${ui("将以下问题与前")} ${recallResult.context.length} ${ui("条检索记录发给")} ${h(modelLabel())}${ui("。仅发送下列文字。")}</p>
 <h3>${h(recallQuery)}</h3>
 ${recallResult.context.map(r=>`<div class="record"><b>[${r.index}] ${h(r.project)} / ${h(r.topic)}</b>
 ${r.evidence.map(e=>`<p>${h(ui(e.field))}　${h(e.excerpt)}</p>`).join("")}</div>`).join("")}`,"",
 btn("close",ui("取消"),"","outline")+btn("answer",ui("确认并归纳"),"layers","primary"));
}
const siteNames=["ArchDaily","谷德","有方"];
function selectedSources(){
 return [...document.querySelectorAll('input[name="sites"]:checked')].map(e=>e.value);
}
function previewSources(plans,sites){
 return sites.map(k=>`<div class="web-row"><b>${k}</b><span>${h(plans[k]?decodeURI(plans[k]):ui("本站当前使用本地文章索引，配置 Brave 后可实时搜索"))}</span></div>`).join("");
}
// A batch owns the working selection. Cases, notes and the library belong to the topic.
function roundNumber(id){
 return interfaceLanguage==="en"?"Round "+id:`第 ${id} ${ui("批")}`;
}
function batchName(id){
 const name=p.batches?.find(b=>b.id===id)?.name;
 return id?`${roundNumber(id)}${name?" · "+name:""}`:ui("未分批");
}
const batchSaved=id=>p.library.filter(key=>(cBy(key).admittedIn||"unassigned")===id);
function batchCandidates(){
 const ids=new Set([...p.draft,...p.seeds]);
 for(const c of local())if(c.foundIn&&c.foundIn===p.activeBatch)ids.add(c.id);
 return [...ids].map(cBy).filter(c=>c&&!c.parent&&!c.shelved&&!p.library.includes(c.id));
}
function batchBar(){
 if(!p.activeBatch)return "";
 const saved=batchSaved(p.activeBatch);
 const count=p.rounds.filter(r=>r.batch===p.activeBatch&&r.action==="refine").length;
 return `<div class="batch-line">
  <button data-act="batches" class="current-batch" title="${ui("切换选案批次")}"><b>${h(batchName(p.activeBatch))}</b>${ic("chevron",14)}</button>
  <button data-act="scope" data-id="batch" aria-pressed="${scope==="batch"}">${ui("本批清单")} ${batchCandidates().length}</button>
  <span>${ui("精筛")} ${count} ${ui("次")}</span>
  ${saved.length?btn("batchLibrary",ui("入库")+" "+saved.length,"","text",p.activeBatch):"<span>"+ui("入库 0")+"</span>"}
 </div>`;
}
function batchHistory(){
 const list=[...(p.batches||[])].reverse().map(b=>{
  const active=b.id===p.activeBatch, selection=active?p:b.pending;
  const rounds=p.rounds.filter(r=>r.batch===b.id);
  const searches=p.runs.filter(r=>r.batch===b.id);
  const saved=batchSaved(b.id), refined=rounds.filter(r=>r.action==="refine").length;
  const date=b.started?new Date(b.started*1000).toLocaleDateString(interfaceLanguage,{year:"numeric",month:"long",day:"numeric"}):b.legacy?ui("历史草稿"):ui("待开始");
  const entries=[...rounds,...searches].sort((x,y)=>y.at-x.at);
  return `<section class="batch-entry${active?" active":""}">
   <div class="line"><h3>${h(batchName(b.id))}</h3>${ib("batchRename","edit",ui("重命名 ·")+" "+batchName(b.id),b.id)}</div>
   <small>${h(date)}　${ui("·　勾选")} ${selection.draft.length}　${ui("·　精筛")} ${refined} ${ui("次　·　入库")} ${saved.length}</small>
   ${selection.focus?`<p>${ui("精筛重点 ·")} ${h(selection.focus)}</p>`:""}
   ${selection.draft.length?`<p class="batch-draft">${selection.draft.map(id=>h(cBy(id).name)).join("、")}</p>`:""}
   ${entries.length?`<details><summary>${ui("查看过程 ·")} ${entries.length} ${ui("条")}</summary>
   ${entries.map(r=>`<div class="batch-event">
    <strong>${r.action==="refine"?ui("精筛"):r.action==="confirm"?ui("入库"):ui("联网检索")}</strong>　<small>${stamp(r.at)}</small>
    ${r.question&&r.question!==p.question?`<p>${ui("当时的问题 ·")} ${h(r.question)}</p>`:""}
    <p>${h(r.focus||r.queries?.join(" / "))}</p>
    ${(r.ids||r.new||[]).map(id=>btn("detail",cBy(id).name,"file","text",id)).join("")}
   </div>`).join("")}</details>`:""}
   <div class="actions">${active?btn("scope",ui("当前批次 · 查看清单"),"","text","batch"):btn("batchSwitch",ui("切换到这批"),"arrow","outline",b.id)}
   ${saved.length?btn("batchLibrary",ui("查看入库")+" "+saved.length,"library","text",b.id):""}</div>
  </section>`;
 }).join("");
 modal(ui("选案批次"),`<p>${h(p.name)} ${ui("· 切换时自动保存勾选和精筛重点。各批共用课题案例库，同一案例只入库一次。")}</p>${list}`,
  "drawer",btn("close",ui("关闭面板"),"","outline")+btn("batchNew",ui("新建批次"),"plus","primary"));
}
function batchSelect(){
 const options=[...new Set(p.library.map(id=>cBy(id).admittedIn||"unassigned"))];
 if(!options.some(id=>id!=="unassigned"))return "";
 return `<select class="batch-filter" aria-label="${ui("按选案批次筛选")}" id="batch-filter">
  <option value="rank">${ui("全部批次")}</option>${options.map(id=>`<option value="${h(id)}" ${scope===id?"selected":""}>${h(id==="unassigned"?ui("未分批"):batchName(id))}（${batchSaved(id).length}）</option>`).join("")}
 </select>`;
}
document.addEventListener("change",e=>{
 if(e.target.id==="batch-filter"){
  compareIds=[];go("library","",e.target.value);
 }
});
function searchForm(){
 lastMode="pro";
 const context={question:p.question,focus:p.focus,kind:designOf(p.design).kind,
   seeds:p.seeds.slice(0,5).map(k=>({name:cBy(k).name,tags:cBy(k).tags}))};
 form("search",ui("检索建筑资料"),`<p>${h(batchName(p.activeBatch))} · ${h(p.question)}<br>${h(p.focus)}</p>
 ${select("mode",ui("检索范围"),[["pro","建筑专业站"],["other",db.brave?ui("补充 · Brave 全网"):ui("补充 · 维基百科")]],"pro")}
 <div id="publisher-options"><div class="site-checks">${siteNames.map(k=>checkbox("sites",k,true,k)).join("")}</div></div>
 ${!db.proPlan.length?"<p class='warning'>"+ui("暂未识别出建筑类型或空间做法。请填写具体关键词，避免只搜到泛建筑资讯。")+"</p>":""}
 ${area("queries",ui("匹配词 · 最多四行"),db.proPlan.join("\n"),ui("例如：超高层 空中花园"),true,4,1500)}
 ${modelOn()?`<details><summary>${ui("用模型规划查词")}</summary><p>${ui("发送至")} ${h(modelLabel())} ${ui("的内容")}</p><pre>${h(JSON.stringify(context,null,2))}</pre>${btn("planAI",ui("生成可编辑查询"),"layers","outline")}</details>`:btn("model",ui("连接模型规划查询"),"settings","text")}
 <div id="request-preview"></div>
 ${checkbox("subscribe",p.subscription.length?ui("用此次设置替换原订阅，每周重查"):ui("每周重查这组条件"))}
 <p>${ui("最多加入 10 条候选。专业站会自动检查每站至多一篇新文章的图件链接，其他可在档案里提取。订阅不调用模型。")}</p>`,ui("开始检索"));
 updatePreview(db.plans);
}
let previewToken=0;
async function updatePreview(plans){
 const target=$("#request-preview"), f=$("#edit");
 if(!target||!f)return;
 const token=++previewToken;
 const mode=f.elements.mode.value;
 if(mode!==lastMode){
   f.elements.queries.value=(mode==="pro"?db.proPlan:db.plan).join("\n");
   lastMode=mode;
 }
 $("#publisher-options").hidden=mode!=="pro";
 if(mode!=="pro"){
  target.innerHTML="<p>"+ui("以上各行将按原文发送。请检查是否包含私密内容。")+"</p>";return;
 }
 const sites=selectedSources();
 const queries=f.elements.queries.value;
 target.dataset.confirmed="";
 if(!queries.trim()||!sites.length){target.textContent=ui("请选择来源并填写查询");return}
 try{
  const data=plans?{plans}:await api({project:p.id,action:"preview",queries});
  if(previewToken!==token)return;
  target.innerHTML=`<small>${db.brave?ui("经 Brave 发送以下站内查询"):ui("公开检索入口 · 其余词在本地筛选")}</small>${previewSources(data.plans,sites)}`;
  target.dataset.confirmed=JSON.stringify([queries,sites]);
 }catch(e){if(previewToken===token)target.textContent=e.message}
}
document.addEventListener("input",e=>{
 if($("#request-preview")&&["mode","sites","queries"].includes(e.target.name))updatePreview();
});

function publisher(url){
 if(!url)return "";
 let host;
 try{host=new URL(url).hostname}catch{return ""}
 return {"www.archdaily.com":"ArchDaily","www.gooood.cn":"谷德","www.archiposition.com":"有方"}[host]||"";
}
function mediaOf(c){
 const sources=materials(c).sort((a,b)=>Number(publisher(a.url)==="有方")-Number(publisher(b.url)==="有方"));
 return sources.flatMap(s=>(s.media||[]).map(m=>({...m,source:s})));
}
// The run history is bounded. Keep earlier candidates discoverable through their case records.
function codexCandidates(){
 return local().filter(c=>c.codex).sort((a,b)=>b.discovered-a.discovered);
}
function codexAlbum(c){
 const n=mediaOf(c).length;
 return n?btn("album",ui("查看图集 ·")+" "+n,"grid","text",c.id,ui("查看图集 ·")+" "+c.name+" · "+n+" "+ui("张")):"<small>"+ui("暂无图件")+"</small>";
}
function codexRow(id,change,latest){
 const item=cBy(id),c=item?.parent?cBy(item.parent):item;
 if(!c)return `<div class="codex-row"><small>${ui(change)} ${ui("· 案例已移除")}</small></div>`;
 const status=p.library.includes(c.id)?ui("已入库"):c.shelved?ui("已移除"):ui("候选");
 const unread=latest&&view==="update"&&isLead(item);
 return `<div class="codex-row"><small>${ui(change)} · ${item.parent?ui("已合并 ·")+" ":""}${status}</small>
 ${btn("detail",c.name,"file","text",c.id,ui("查看档案 ·")+" "+c.name)}
 ${codexAlbum(c)}${unread?btn("seen",ui("标为已读"),"","text",c.id):""}</div>`;
}
function codexRun(r,latest){
 const compact=view==="explore";
 const tally=r.new.length||r.updated.length?`${ui("新增")} ${r.new.length} ${ui("案 ·")} ${r.updated.length} ${ui("案补图 · 新增")} ${r.images} ${ui("张图")}`:
   r.errors.length?ui("未新增案例或图件"):ui("无变化");
 const inGallery=new Set(compact?pool().map(c=>c.id):[]);
 const rows=[...r.updated.map(id=>[id,"补图"]),...r.new.filter(id=>!inGallery.has(id)).map(id=>[id,"新增"])];
 const shown=compact?rows.filter(([id])=>!cBy(cBy(id)?.parent||id)?.shelved).slice(0,3):rows;
 const warnings=compact&&r.errors.length>1?h(r.errors[0])+ui("（共")+" "+r.errors.length+" "+ui("项）"):r.errors.map(h).join("<br>");
 return `<div class="codex-summary">
 ${latest?`<b class="over">${ic("update",16)}${ui("Codex 同步")}</b>`:""}<small>${stamp(r.at)}</small>
 <span>${tally}${r.skipped?" "+ui("· 跳过")+" "+r.skipped+" "+ui("案"):""}</span>
 ${compact?btn("go",rows.length>shown.length?ui("全部同步记录"):ui("同步记录"),"arrow","text","update"):latest?btn("inbox",ui("Codex 候选 ·")+" "+codexCandidates().length,"arrow","text"):""}</div>
 ${warnings?`<div class="warning">${ui("同步提示 ·")} ${warnings}</div>`:""}
 ${shown.map(([id,type])=>codexRow(id,type,latest)).join("")}`;
}
function codexPanel(){
 const [latest,...earlier]=p.codexRuns||[];
 if(!latest)return "";
 return `<section class="codex-panel" aria-label="${ui("Codex 同步")}">
 ${codexRun(latest,true)}
 ${view==="update"&&earlier.length?`<details><summary>${ui("此前同步 ·")} ${earlier.length} ${ui("轮")}</summary>
 ${earlier.map(r=>`<div class="record">${codexRun(r,false)}</div>`).join("")}</details>`:""}</section>`;
}
const imageUrl=(m,large)=>large&&m.url.startsWith("https://oss.gooood.cn/")?m.url:m.preview;
const visibleImage=m=>m.local||(pictures&&!disconnected());
const imageSource=m=>m.local?ui("本地图件"):publisher(m.source.url);
const picture=(m,large=false)=>`<img loading="${large?"eager":"lazy"}" referrerpolicy="no-referrer" alt="${h(m.caption)}" data-preview="${h(m.preview)}" class="published ${m.kind==="实景"?"photo":"drawing"}" src="${h(imageUrl(m,large))}">`;
document.addEventListener("error",e=>{
 if(e.target.classList?.contains("published")){
   const img=e.target;
   if(img.getAttribute("src")!==img.dataset.preview){
    img.src=img.dataset.preview;return;
   }
   const box=img.closest(".lightbox");
   const placeholder=Object.assign(document.createElement("span"),{className:"missing-image",
    textContent:img.dataset.preview.startsWith("/images/")?ui("未能读取本地图件 · 请检查课题图片目录"):ui("原站图片未能加载 · 请查看原文")});
   if(box){
    const retry=Object.assign(document.createElement("button"),{className:"outline",type:"button",textContent:ui("重新加载")});
    retry.onclick=()=>{placeholder.replaceWith(img);img.src=img.dataset.preview};
    placeholder.append(retry);
   }
   img.replaceWith(placeholder);
 }
},true);
let mediaKind="";
const mainMedia=["实景","平面","剖面","总图"];
function hasMedia(c,kind){
 if(!kind)return true;
 const types=new Set(mediaOf(c).map(m=>m.kind));
 return kind==="图纸与实景"?mainMedia.slice(0,3).every(k=>types.has(k)):types.has(kind);
}
function mediaFilters(){
 const list=pool();
 if(!list.length)return "";
 return `<div class="plate-filters" role="group" aria-label="${ui("按图件筛选")}">
 ${["",...mainMedia,"图纸与实景"].map(k=>{
   const n=k?list.filter(c=>hasMedia(c,k)).length:list.length;
   return `<button type="button" data-act="mediaFilter" data-id="${k}" aria-pressed="${mediaKind===k}" ${n===0&&k!==mediaKind?"disabled":""}>${k==="图纸与实景"?ui("实景＋平面＋剖面"):ui(k)||ui("不限图件")} <span>${n}</span></button>`;
 }).join("")}</div>`;
}
const comparedMedia=new Map();
function mediaCell(c,k){
 const list=mediaOf(c).filter(m=>m.kind===k);
 if(!list.length)return ui("待补");
 const key=c.id+"/"+k;
 const available=list.filter(visibleImage);
 const ground=k==="平面"&&available.find(m=>/^(?:一层|首层|地面层|ground floor|1f\b)/i.test(m.caption));
 const m=list.find(x=>x.id===comparedMedia.get(p.id+"/"+key))||ground||available.find(x=>p.observations[x.id]?.text)||available[0]||list[0];
 const title=x=>h(x.caption==="photo"?ui("建筑实景"):x.caption);
 const options=list.map((x,i)=>`<option value="${x.id}" ${x===m?"selected":""}>${i+1} · ${title(x)} · ${imageSource(x)}</option>`).join("");
 return `<select class="compare-select" data-plate="${key}" aria-label="${h(c.name)} · ${ui(k)}${ui("图件")}">${options}</select>
   <button class="compare-plate" data-act="look" aria-label="${ui("放大")}${h(c.name)} · ${title(m)}" data-id="${key}|${list.indexOf(m)}">
   ${visibleImage(m)?picture(m):ui("查看图题 ·")+" "+title(m)}</button>
   <p>${h(p.observations[m.id]?.text||"")}</p>
   ${btn("album",ui("查看全部")+" "+ui(k)+" "+list.length,"grid","text",key)}`;
}
document.addEventListener("change",e=>{
 const key=e.target.dataset.plate;
 if(!key)return;
 const [id,k]=key.split("/");
 comparedMedia.set(p.id+"/"+key,e.target.value);
 const cell=e.target.closest("td");
 cell.innerHTML=mediaCell(cBy(id),k);
 cell.querySelector("select").focus({preventScroll:true});
});
function mediaComparison(cases){
 const kinds=["平面","剖面","总图","实景"].filter(k=>cases.some(c=>hasMedia(c,k)));
 return kinds.map(k=>`<tr><th>${ui(k)}</th>${cases.map(c=>`<td>${mediaCell(c,k)}</td>`).join("")}</tr>`).join("");
}
function coverImage(list,kind){
 const shown=list.filter(visibleImage);
 const preferred=k=>shown.find(m=>m.local&&m.kind===k)||shown.find(m=>m.kind===k);
 return (mainMedia.includes(kind)&&preferred(kind))||preferred("实景")||preferred("平面")||shown[0];
}
function cover(c,kind=""){
 const real=coverImage(mediaOf(c),kind);
 if(real)return picture(real);
 if(c.origin==="精选")return `<img src="/plates/${h(c.plate)}.svg" alt="${ui("建筑概念示意图")}" title="${ui("概念图版，仅作索引，非项目实测图")}">`;
 return `<div class="snippet"><span>${h(c.sources[0].excerpt||c.sources[0].label)}</span></div>`;
}
function amounts(c){
 const list=mediaOf(c);
 const kinds=["实景","平面","剖面"].map(k=>[k,list.filter(m=>m.kind===k).length]).filter(x=>x[1]);
 const shown=list.some(visibleImage);
 if(!list.length&&c.origin!=="精选")return "";
 return `<small class="amounts">${!shown&&c.origin==="精选"?ui("示意")+"　":""}${kinds.map(([k,n])=>ui(k)+" "+n).join("　")||(!list.length?ui("暂无图件"):ui("图件")+" "+list.length)}</small>`;
}
function mediaSummary(c){
 const list=mediaOf(c),shown=coverImage(list);
 const coverHTML=shown||c.origin==="精选"?`<div class="cover">${cover(c)}<small>${shown?.local?ui("本地图件"):shown?ui("原站预览 · 以原文为准"):ui("概念示意 · 非实测图")}</small></div>`:"";
 const types=["实景","平面","剖面","总图","图解","其他"].map(k=>[k,list.filter(m=>m.kind===k).length]);
 if(!list.length)return coverHTML+`<div class="missing">${ui("暂无图件 · 可在「补充资料」添加本地图片")}${materials(c).some(s=>publisher(s.url))?ui("，或从下方专业站来源提取"):""}</div>`;
 return coverHTML+`<div class="line"><b>${ui("图件索引 ·")} ${list.length}</b>${btn("album",ui("查看图集"),"grid","text",c.id)}</div>
 <div class="media-chips">${types.filter(x=>x[1]).map(([k,n])=>btn("album",ui(k)+" "+n,"","outline",c.id+"/"+k)).join("")}</div>
 <p class="tiny">${types.slice(0,3).filter(t=>!t[1]).map(t=>ui(t[0])+(interfaceLanguage==="en"?" ":"")+ui("待补 ·")+" ").join("")}${ui("分类依据图题或文件名。只有手动标记才算已读。")}</p>`;
}
function album(key){
 const [id,kind]=key.split("/"),c=cBy(id),all=mediaOf(c),rows=all.filter(m=>!kind||kind===m.kind);
 const types=["",...new Set(all.map(m=>m.kind))];
 modal(c.name+" "+ui("· 图件"),`<div class="media-chips">${types.map(t=>btn("album",ui(t)||ui("全部"),"",((kind||"")===t?"primary":"outline"),id+(t?"/"+t:""))).join("")}</div>
 <p>${ui("点击图片放大查看。")}${rows.some(m=>m.local)?ui("本地图件仅保存在本机。"):""}
 ${rows.some(m=>!m.local)?disconnected()?ui("原站图件需联网。"):btn("albumImages",pictures?ui("关闭原站图"):ui("显示原站图"),"","text",key):""}</p>
 <div class="album">${rows.map((m,i)=>`<article><button data-act="look" data-id="${key}|${i}">
 ${visibleImage(m)?picture(m):`<span class="missing-image">${ic("file",26)} ${ui("已关闭预览")}</span>`}
 <b>${h(m.caption==="photo"&&!m.local?ui("建筑实景"):m.caption)} · ${i+1}</b></button><small>${ui(m.kind)}　·　${h(imageSource(m))}　·　${h(ui(p.observations[m.id]?.level)||ui("尚未读图"))}</small>
 <div class="line">${ext(m,m.local?ui("打开原图"):ui("原图出处"))} ${m.original?ext({url:m.original},ui("出处")):m.source.url?ext(m.source,ui("原文")):""} ${btn("look",ui("读图记录"),"edit","text",key+"|"+i)}</div></article>`).join("")}</div>`,"collection",btn("detail",ui("返回档案"),"file","outline",id));
}
function guideMedia(id){
 const row=db.guide?.cases.find(c=>c.id===id),c=cBy(id);
 if(!db.showcase||db.guide?.project!==p.id||!row||!c||!p.library.includes(id))throw Error(ui("调研指引已更新，请重新打开。"));
 const all=mediaOf(c);
 return row.plates.map(plate=>{
  const matches=all.filter(m=>m.id===plate.id&&m.source.url===plate.source&&m.url===plate.url&&m.preview===plate.preview);
  if(matches.length!==1)throw Error(ui("图件已变更，请从案例库重新核对。"));
  return {...matches[0],check:plate.check};
 });
}
function researchGuide(){
 const g=db.guide;
 if(!db.showcase||!g||g.project!==p.id)throw Error(ui("当前课题没有调研指引。"));
 modal(ui("调研指引 ·")+" "+g.topic,`<h3>${h(g.question)}</h3>
 ${g.cases.map(c=>`<section class="record">
 <h3>${h(c.name)}</h3><p>${h(c.finding)}</p>
 <p>${ext({url:c.source},ui("原文 ·")+" "+publisher(c.source))}　${h(c.locator)}</p>
 ${guideMedia(c.id).map(m=>`<div class="evidence">
 ${btn("look",ui(m.kind)+" · "+m.caption,"file","text",c.id+"/guide|"+m.id)}
 <p>${h(m.check)}</p></div>`).join("")}
 <p><b>${ui("待核实")}</b>　${h(c.gap)}</p></section>`).join("")}
 <section class="record"><h3>${ui("跨课题追问")}</h3><p>${h(g.bridge.question)}</p>
 ${g.bridge.project?btn("switch",g.bridge.topic,"arrow","text",g.bridge.project):""}</section>`,"drawer");
}
function viewPlate(key){
 const [part,number]=key.split("|"),[id,kind]=part.split("/");
 const guided=kind==="guide";
 const items=guided?guideMedia(id):mediaOf(cBy(id)).filter(m=>!kind||kind===m.kind);
 const i=guided?items.findIndex(m=>m.id===number):Number(number),m=items[i];
 if(!m)throw Error(ui("未找到对应图件，请重新打开。"));
 const record=p.observations[m.id],jump=n=>part+"|"+(guided?items[n].id:n);
 viewer={part:guided?id:part,key,id,mid:m.id};
 modal(ui(m.kind)+" · "+(i+1)+" / "+items.length,`<div class="view-grid">
 <div class="drawing-pane">
 <div class="lightbox" tabindex="0" aria-label="${ui("图件预览，放大后可滚动查看")}">${visibleImage(m)?picture(m,true):disconnected()?ui("原站图件需联网"):btn("openPreview",ui("显示原站图"),"box","outline",key)}</div>
 ${visibleImage(m)?`<div class="zoom-tools" role="group" aria-label="${ui("预览缩放")}">
 ${btn("zoom","−","","outline","out",ui("缩小图件"))}<output aria-live="polite">100%</output>${btn("zoom","＋","","outline","in",ui("放大图件"))}
 ${btn("zoom",ui("适应窗口"),"","text","fit")}${ext(m,ui("打开原图"))}</div>`:""}</div>
 <form id="plate-note" data-action="observe" data-id="${id}">
 <h3>${h(m.caption==="photo"&&!m.local?ui("建筑实景"):m.caption)}</h3>
 ${guided?`<p class="highlight">${h(m.check)}</p>`:""}
 <p>${h(m.local?ui("本地图件 ·")+" "+(m.source.locator||m.source.label):m.credit?"© "+m.credit:ui("署名见发布方原文"))}</p>
 <div class="line">${visibleImage(m)?"":ext(m,ui("打开原图"))}${m.original?ext({url:m.original},ui("原始出处")):m.source.url?ext(m.source,[ui("原文"),publisher(m.source.url)].filter(Boolean).join(" · ")):""}</div>
 <p>${ui("图纸预览仅用于定位，比例与标注请核对原图。")}</p>
 ${select("level",ui("阅读状态"),[m.local?"尚未读图":"仅有链接","已看原图","已核对细节"],record?.level)}
 ${area("text",ui("读图记录"),record?.text,ui("如图号、入口位置及仍不确定的判断"),false,5,2000)}
 <button type="submit" class="primary">${ui("保存记录")}</button><p id="error" class="warning"></p></form>
 </div>`,"collection",(guided?btn("guide",ui("返回指引"),"layers","outline"):btn("album",ui("返回图集"),"grid","outline",part))+
 (i>0?btn("look",ui("上一张"),"","outline",jump(i-1)):"")+
 (i<items.length-1?btn("look",ui("下一张"),"","outline",jump(i+1)):""));
}
function zoomDrawing(step){
 const box=$(".lightbox"),img=box?.querySelector("img");
 if(!img||!img.naturalWidth){say(ui("请等待图件加载，或从原文查看"));return}
 const last=Number(box.dataset.zoom||1);
 const next=step==="fit"?1:Math.max(1,Math.min(5,last+(step==="in"?0.5:-0.5)));
 const centerX=(box.scrollLeft+box.clientWidth/2)/box.scrollWidth;
 const centerY=(box.scrollTop+box.clientHeight/2)/box.scrollHeight;
 box.dataset.zoom=next;
 img.style.width=(next*100)+"%";img.style.height=(next*100)+"%";
 box.scrollLeft=centerX*box.scrollWidth-box.clientWidth/2;
 box.scrollTop=centerY*box.scrollHeight-box.clientHeight/2;
 $(".zoom-tools output").textContent=Math.round(next*100)+"%";
}
async function busyModel(msg,fn){
 const el=dialog.open?dialog.querySelector(".body"):$("#page");
 const status=document.createElement("p");status.className="highlight";status.textContent=msg;
 el.prepend(status);
 try{return await fn()}finally{status.remove()}
}
async function researchAction(a,id){
 switch(a){
 case "groupFilter":groupFilter=id;render();return;
 case "groupFiles":filesGroup=id;filesKind="";go("vault");return;
 case "filesKind":filesKind=id;render();return;
 case "offline":{
  await mutate("offline",{enabled:!db.offline});dialog.close();render();
  say(db.offline?ui("工作台已切换到离线模式"):ui("工作台已恢复联网功能"));return;
 }
 case "localPlate":{
  const img=storedImages().find(m=>m.id===id);
  if(!img||img.missing)throw Error(ui("请检查本地文件或备份"));
  if(p.id!==img.topic)await load(img.topic);
  go("vault");
  const at=mediaOf(cBy(img.case)).findIndex(m=>m.id===id);
  viewPlate(img.case+"|"+at);return;
 }
 case "chooseTopic":{
  const choices=db.projects.filter(t=>!filesGroup||filesGroup===t.design);
  if(!choices.length)throw Error(ui("请先在项目与课题中为该项目新建课题"));
  return form("chooseTopic",ui("选择图件所属课题"),select("topic",ui("项目 / 课题"),choices.map(t=>[t.id,designOf(t.design).name+" / "+t.name]),p.id)+
   "<p>"+ui("可以带图新建案例。给已有案例补图时，请打开该案例的「补充资料」。")+"</p>",ui("添加案例"));
 }
 case "doc":return form("doc",ui("添加项目文件"),
   select("design",ui("所属项目"),projectGroups().map(g=>[g.id,g.name]),filesGroup||p.design)+`<label>${ui("选择文件")}<input type="file" name="document" required accept=".txt,.md,.pdf,.docx,.xlsx,.pptx,.dwg,.dxf,.skp,.rvt"></label>
   <p>${ui("单份不超过 100 MB。PDF、TXT、MD 可直接查看，Office 文件、DWG、DXF、SKP、RVT 可下载后在本机打开。同名文件分别保留。")}</p>`,ui("保存到本机"));
 case "examples":await mutate("examples");groupFilter=filesGroup=filesKind="";go("vault");say(ui("离线示例已添加"));return;
 case "design":{
   const g=designOf(id);
   return form("design",id?ui("编辑项目"):ui("新建项目"),
     input("name",ui("项目名称"),id?g.name:"",ui("如南区综合医院"),true,"text",64)+
     select("category",ui("项目类别"),[["","按建筑类型归类"],...(db.categories||[])],g.category)+
     input("kind",ui("建筑类型"),g.kind,ui("如综合医院、酒店、博物馆"),false,"text",60)+
     area("brief",ui("项目说明"),g.brief,ui("场地、规模与设计目标，保留在本机"),false,3,800),id?ui("保存项目"):ui("创建项目"),id);
 }
 case "move":if(id!==p.id)await load(id);return act("project",id);
 case "journal":return journal();
 case "model":return modelForm();
 case "example":{
  const f=$("#recall-form");
  f.elements.query.value=id==="hospital"?"以前研究医院时，医生、病人、救护车和紧急逃生的流程各怎么走？":"博物馆前广场怎样获得开阔感？之前酒店前庭与前厅是如何衔接的？";
  return submit(f);
 }
 case "reference":{
  await mutate("reference",{id});render();if(dialog.open)journal();say(ui("已更新课题引用"));return;
 }
 case "crossDetail":{
  const [pid,cid]=id.split("/");await load(pid);return detail(cid);
 }
 case "answerReview":return answerReview();
 case "answer":{
   replyText=(await busyModel(ui("正在根据原始记录归纳…"),()=>api({action:"answer",project:p.id,query:recallQuery,design:recallScope,context:recallResult.context}))).answer;
   dialog.close();render();return;
 }
 case "planAI":{
   const context=JSON.parse($("#edit pre").textContent);
   const result=await busyModel(ui("正在规划中英文查询…"),()=>api({action:a,project:p.id,context}));
  if($("#request-preview")){
   $("#edit").elements.queries.value=result.queries.join("\n");
   await updatePreview();say(ui("已生成查询，请核对后检索"));
  }return;
 }
 case "guide":return researchGuide();
 case "zoom":return zoomDrawing(id);
 case "album":return album(id);
 case "look":return viewPlate(id);
 case "pictures":case "albumImages":case "openPreview":{
  if(disconnected())throw Error(ui("当前为离线模式，本地图件仍可查看"));
  const draft=a==="openPreview"?new FormData($("#plate-note")):null;
  pictures=a==="openPreview"||!pictures;localStorage.atlasOriginals=pictures?"yes":"no";render();
  if(a==="albumImages")album(id);
  if(draft){
   viewPlate(id);
   for(const [name,value] of draft)$("#plate-note").elements.namedItem(name).value=value;
  }
  return;
 }
 case "drawings":{
   const cid=await busyModel(ui("正在读取原文图件链接…"),()=>mutate("drawings",{id}));
   render();
   const source=sBy(id);
   if(!dialog.open)return;
   if(source.mediaError||!source.media?.length)return detail(cid,id);
   return album(cid);
 }
 }
}
async function researchSubmit(a,data,values){
 switch(a){
 case "chooseTopic":await load(data.topic);addForm("");return true;
 case "doc":{
  const file=values.get("document");
  if(!file?.size||file.size>100*1024*1024)throw Error(ui("请选择不超过 100 MB 的非空文件"));
  const body=new Blob([JSON.stringify({project:p.id,design:data.design,name:file.name})+"\n",file],{type:"application/octet-stream"});
  const response=await fetch("/api/files",{method:"POST",headers:{"X-Studio":"1"},body});
  const result=await response.json();
  if(!response.ok)throw Error(result.error);
  setData(result);filesGroup=data.design;filesKind="";go("vault");
  document.querySelector(".doc-row")?.scrollIntoView({block:"center"});say(ui("项目文件已保存至本机"));return true;
 }
 case "recall":{
  recallQuery=data.query;recallScope=data.design;replyText="";
  recallResult=await api({project:p.id,...data,action:"recall"});render();return true;
 }
 case "observe":{
  await mutate(a,{...data,media:viewer.mid});render();album(viewer.part);return true;
 }
 case "configure":await mutate(a,data);dialog.close();render();say(ui("本次会话 ·")+" "+modelLabel());return true;
 case "design":{
  const group=await mutate(a,data);dialog.close();groupFilter="";go("hub");
  if(!data.id)act("create",group);
  else say(ui("项目已更新"));
  return true;
 }
 case "journal":await mutate(a,data);dialog.close();render();say(ui("已记录到本课题"));return true;
 case "search":{
  if(data.mode==="pro"){
   data.sites=values.getAll("sites");
   if(!data.sites.length)throw Error(ui("请选择专业站"));
   if($("#request-preview").dataset.confirmed!==JSON.stringify([data.queries,data.sites]))throw Error(ui("请核对检索入口，等待预览更新后重试"));
  }
  break;
 }
 }
 return false;
}
