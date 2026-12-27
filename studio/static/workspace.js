"use strict";

let reportFile="";
function reportLink(f){
 return "?topic="+encodeURIComponent(f.report.topic)+"&view=reports&file="+encodeURIComponent(f.id);
}
function reportsPage(){
 const group=designOf(p.design);
 const files=(group.files||[]).filter(f=>f.report).sort((a,b)=>
  Number(b.id===reportFile)-Number(a.id===reportFile)||b.at-a.at);
 const others=db.designs.filter(g=>g.id!==p.design).map(g=>{
  const f=g.files?.find(x=>x.report);
  return f?`<a href="${h(reportLink(f))}">${h(g.name)}</a>`:"";
 }).filter(Boolean);
 const cards=files.map(f=>{
  const r=f.report, focus=f.id===reportFile;
  const kind={comparison:"对比分析",report:"调研报告",atlas:"建筑图册"}[r.template]||"研究成果";
  return `<article class="result-sheet${focus?" selected-report":""}">
   <div class="result-meta"><span>${kind}</span><b>${h(r.topicName)}</b> · ${h(r.cases)} 个案例
    <small>${new Date(f.at*1000).toLocaleString("zh-CN")}</small></div>
   <h2><a href="${h(reportLink(f))}">${h(r.title)}</a></h2>
   ${r.query?`<p>${h(r.query)}</p>`:""}
   ${r.sources?.length?`<div class="report-origins">研究来源${r.sources.map(s=>
    `<a href="?topic=${encodeURIComponent(s.topic)}&amp;case=${encodeURIComponent(s.case)}">${h(s.project.replace(/^示例 · /,""))} / ${h(s.name)} ${ic("open",14)}</a>`).join("")}</div>`:""}
   ${f.missing?`<p class="warning">本机文件缺失，请检查备份 · ${h(f.name)}</p>`:`
   <div class="result-file"><b>${ic("file",16)} 本机文件</b><code>${h(f.location)}</code></div>
   <div class="result-actions">
    ${btn("reportFolder","打开所在文件夹","folder","outline",group.id+"/"+f.id)}
    ${btn("copyReport","复制路径","","text",f.id)}
    <a href="/files/${h(group.id)}/${h(f.id)}?download=1" download="${h(f.name)}">${ic("down",17)} 下载 Word</a>
   </div>`}</article>`;
 }).join("");
 return `<section class="report-space">
  <div class="report-head"><b>${h(group.name.replace(/^示例 · /,""))} · ${files.length} 份成果</b>
  ${btn("groupFiles","查看项目文件","vault","text",group.id)}</div>
  ${reportFile&&!files.some(f=>f.id===reportFile)?'<p class="warning">在本项目中找不到链接指定的成果。</p>':""}
  ${cards||'<p class="out-help">本项目还没有成果。点击「生成成果」选择已入库案例，保存后可以在此查看文件位置。之前上传的文件可在「本地资料」查找。</p>'}
  ${others.length?`<div class="report-origins">其他项目的成果${others.join("")}</div>`:""}
 </section>`;
}

function intakePanel(){
 const s=db.intake;
 if(!s)return "";
 const errors=(s.errors||[]).map(msg=>`<li>${h(msg)}</li>`).join("");
 return `<section class="intake-box" aria-label="文件夹同步">
 <div class="intake-title"><h3>${ic("folder",18)} 文件夹同步</h3><small>${!s.enabled?"未启用":s.busy?"正在扫描":"每 8 秒检查"}</small>
 ${btn("folderToggle",s.enabled?"暂停同步":"启用同步","","text")}</div>
 <p>把 JPG、PNG 或 WebP 放到「项目 / 课题 / 已入库案例 / 图件类型」下，工作台会复制到本机。删除投放文件会保留已导入的图件。</p>
 ${s.enabled?`<div class="intake-path"><code>${h(s.root)}</code>${btn("folderOpen","打开文件夹","folder","outline")}</div>
 <div class="intake-title"><small>${s.cases} 个案例 · 本轮新增 ${s.imported} 张 · 待写完 ${s.pending||0} 张 · 跳过 ${s.skipped||0} 张</small>
 ${btn("folderNow","立即扫描","","text")}</div>`:""}
 ${errors?`<details class="warning"><summary>有 ${s.errorCount||s.errors.length} 项需要检查</summary><ul>${errors}</ul></details>`:""}</section>`;
}
async function manageFolder(a){
 const enable=!db.intake?.enabled;
 const action=a==="folderToggle"?"setFolder":a==="folderNow"?"scanFolder":"openFolder";
 const result=await api({project:p.id,action,enabled:enable});
 if(a==="folderOpen")return;
 setData(await api(null,p.id));render();
 say(a==="folderToggle"?(result.enabled?"已启用投放目录，文件写完后自动导入":"已暂停同步，已有文件保持不变"):
   result.busy?"正在扫描，请稍后查看":`新增 ${result.imported} 张，待写完 ${result.pending} 张，异常 ${result.errorCount} 项`);
}

function researchOutputButton(){
 return btn("makeReport","生成成果","down","outline","recall");
}
function reportOptions(rows,source){
 const rank=new Map((source==="recall"?recallResult?.hits||[]:[]).map((r,i)=>[r.id,i]));
 const wanted=new Set();
 if(source==="recall"){
  for(const hit of recallResult?.hits||[]){
   if(hit.partial)continue;
   for(const e of hit.evidence)if(e.case&&!e.pending)wanted.add(hit.id+"/"+e.case);
  }
 }else {
  const selected=source==="reports"?p.library:view==="compare"?compareIds:compareIds.length?compareIds:pool().map(c=>c.id);
  for(const id of selected)wanted.add(p.id+"/"+id);
 }
 const score=r=>rank.get(r.topic)??(r.topic===p.id?20:21);
 const seen=new Set(),names=new Set();
 return rows.slice().sort((x,y)=>score(x)-score(y)).flatMap(r=>r.cases.map(c=>{
  const key=r.topic+"/"+c.case;
  const repeat=source==="recall"&&names.has(c.name);
  const checked=wanted.has(key)&&seen.size<12&&!repeat;
  if(checked){seen.add(key);names.add(c.name)}
  return {key,checked,caseName:c.name,group:r.project+" / "+r.name,local:c.local};
 })).sort((a,b)=>Number(b.checked)-Number(a.checked));
}
async function chooseReport(source){
 const catalog=await api({action:"outputCatalog",project:p.id});
 const rows=reportOptions(catalog.topics,source);
 if(!rows.length)throw Error("还没有正式案例，请先把案例放入案例库");
 const query=source==="recall"?recallQuery:p.question;
 const list=rows.map(r=>`<label><input type="checkbox" name="item" value="${h(r.key)}" ${r.checked?"checked":""}>
 <span><b>${h(r.caseName)}</b><small>${h(r.group)}</small></span><small>${r.local?r.local+" 张本地图":"仅文字"}</small></label>`).join("");
 const legacy=source==="recall"?"":btn("export","下载原档案 ZIP","","text");
 modal("生成研究成果",`<form id="edit" data-action="generate">
 <fieldset class="out-kinds"><legend>成果类型</legend>${[["report","调研报告","课题与研究记录"],["comparison","案例对比","同一维度并排看"],["atlas","建筑图册","按案例阅读图件"]].map(([k,t,d])=>
 `<label><input type="radio" name="template" value="${k}" ${k===(view==="compare"?"comparison":"report")?"checked":""}>${t}<small>${d}</small></label>`).join("")}</fieldset>
 ${area("query","研究问题",query,"可补充本次输出的重点",false,2,800)}
 ${select("destination","输出方式",[["save","保存 Word 到「"+designOf(p.design).name+"」的项目文件"],["docx","下载可编辑 Word 文档"],["html","下载离线网页，可打印为 PDF"]],"save")}
 <p class="out-destination" id="save-hint"></p>
 <div class="intake-title"><b>跨项目选案</b><small id="out-count"></small></div>
 <input id="out-filter" type="search" placeholder="筛选项目、课题或案例" aria-label="筛选可用案例">
 <div class="out-list">${list}</div>
 <p class="out-help">${source==="recall"?"优先选择相关正式案例，同名案例只预选一次，可自行调整。":""}每次最多 12 案。图件使用本地原件，外部图片保留出处。</p>
 <p class="warning" id="error"></p></form>`,"out-dialog",legacy+btn("close","取消","","outline")+
 '<button type="submit" form="edit" class="primary">生成成果</button>');
 const choices=Array.from(dialog.querySelectorAll('.out-list input'));
 function update(){
  const n=choices.filter(b=>b.checked).length;
  $("#out-count").textContent=`已选 ${n} / 12`;
  for(const b of choices)b.disabled=n>=12&&!b.checked;
  const button=dialog.querySelector('button[type="submit"]');
  button.disabled=n===0;
  const destination=dialog.querySelector('[name="destination"]').value;
  button.textContent={save:"保存到项目",docx:"下载 Word",html:"下载网页"}[destination];
  $("#save-hint").textContent=destination==="save"?
   `保存位置　项目成果 → ${designOf(p.design).name} → ${p.name}。保存后可直接打开所在文件夹。`:
   "仅下载到浏览器指定的位置，项目中不留副本。";
 }
 $("#out-filter").addEventListener("input",e=>{
  const q=e.target.value.trim().toLowerCase();
  choices.forEach(b=>b.parentElement.hidden=!b.parentElement.textContent.toLowerCase().includes(q));
 });
 $("#edit").addEventListener("change",update);
 update();
}
async function submitReport(values){
 const save=values.get("destination")==="save",format=save?"docx":values.get("destination");
 const items=values.getAll("item").map(v=>{const [topic,id]=v.split("/");return {topic,case:id}});
 if(!items.length||items.length>12)throw Error("请选择 1 至 12 个正式案例");
 const data={project:p.id,action:save?"saveReport":"generate",template:values.get("template"),query:values.get("query"),items,format};
 if(save){
  const result=await api(data);
  setData(await api(null,p.id));reportFile=result.id;go("reports");
  say("已保存到「"+result.project+"」的项目成果");
  return;
 }
 const response=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json","X-Studio":"1"},body:JSON.stringify(data)});
 if(!response.ok)throw Error((await response.json()).error);
 const file=response.headers.get("Content-Disposition")?.split("''")[1];
 const a=document.createElement("a");a.href=URL.createObjectURL(await response.blob());
 a.download=file?decodeURIComponent(file):"筑迹研究成果."+format;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),60000);dialog.close();say("已生成 "+a.download);
}
