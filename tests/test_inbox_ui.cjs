// Offline UI checks. Run with node --test tests/test_inbox_ui.cjs
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const staticPath=path.join(__dirname,"../studio/static");
const html=fs.readFileSync(path.join(staticPath,"index.html"),"utf8");
const scripts=[...html.matchAll(/<script defer src="\/([\w-]+\.js)"><\/script>/g)]
 .map(([,file])=>fs.readFileSync(path.join(staticPath,file),"utf8"));

test("local client handles headers, errors, binary uploads and both download formats without the DOM",async()=>{
 const calls=[],file=new Blob(["local\nfile"]),reply=new Blob(["report"]);
 const context=vm.createContext({Blob,ui:key=>key,async fetch(url,opts){
  calls.push({url,...opts});
  return {ok:!url.includes("missing"),json:()=>({error:"课题不存在"}),blob:()=>reply,
   headers:{get:()=>"attachment; filename*=UTF-8''%E5%85%A5%E5%8F%A3.html"}};
 }});
 vm.runInContext(fs.readFileSync(path.join(staticPath,"client.js"),"utf8"),context);
 await context.api(null,"a b");
 assert.equal(calls[0].url,"/api?project=a%20b");
 assert.equal(calls[0].method,"GET");
 await context.uploadDocument("a","d",Object.assign(file,{name:"说明.txt"}));
 assert.equal(calls[1].url,"/api/files");
 assert.equal(await calls[1].body.text(),'{"project":"a","design":"d","name":"说明.txt"}\nlocal\nfile');
 await context.api({action:"add"},null,[{caption:"首层",kind:"平面",file}]);
 assert.equal(calls[2].url,"/api/images");
 assert.equal(calls[2].headers["Content-Type"],"application/octet-stream");
 const generated=await context.api({action:"generate"});
 assert.equal(generated.name,"入口.html");
 assert.equal(generated.blob,reply);
 assert.equal(await context.api({action:"export"}),reply);
 await assert.rejects(context.api(null,"missing"),/课题不存在/);
 assert.ok(calls.every(call=>call.headers["X-Studio"]==="1"));
});

function building(id,name){
 const url="https://www.gooood.cn/"+id+".htm",image="https://oss.gooood.cn/"+id+".jpg";
 return {id,name,origin:"联网",tags:[],sources:[{url,fields:[],label:"原文",media:[
  {id,kind:"剖面",url:image,preview:image,caption:name+"剖面"}
 ]}]};
}
function receipt(id,fields={}){
 return {id:String(id).padStart(16,"0"),at:1700000000,new:[],updated:[],images:0,skipped:0,errors:[],...fields};
}
function topic(id="a"){
 return {id,design:"d",name:"课题"+id,question:"如何采光",cases:[building("old","旧馆")],
  library:["old"],draft:[],seeds:[],runs:[],rounds:[],subscription:[],observations:{},decisions:{}};
}
const candidate=()=>({...building("new","新馆"),codex:true,reason:"侧窗采光，朝向待核",discovered:1700000000});

async function session(project,search="?topic=a&inbox=1"){
 const topics={a:project,b:topic("b")},requests=[];
 const dialog={close(){this.open=false},showModal(){this.open=true},querySelector:()=>({})};
 const elements={dialog,"#page":{},"#side":{},"#bar":{},"#tray":{},"#gallery":{},"#toast":{},"#edit":{dataset:{}}};
 const document={body:{classList:{remove(){}}},addEventListener(){},querySelector(key){
  if(key==="#gallery"&&!elements["#page"].innerHTML.includes('id="gallery"'))return null;
  return elements[key];
 }};
 const location={search};
 const context=vm.createContext({URL,URLSearchParams,Blob,document,window:{scrollTo(){}},location,
  history:{replaceState(a,b,query){location.search=query}},localStorage:{getItem:()=>null,setItem(){}},setTimeout(){},clearTimeout(){},
  async fetch(url,opts){
   const data=opts.body&&JSON.parse(opts.body);
   const p=topics[data?.project||new URL(url,"http://local").searchParams.get("project")];
   requests.push(data||p.id);
   if(data?.action==="draft")p.draft=[...data.ids];
   if(["dismiss","restore"].includes(data?.action)){
    for(const c of p.cases)if(data.ids.includes(c.id))c.shelved=data.action==="dismiss";
    p.draft=p.draft.filter(id=>!p.cases.find(c=>c.id===id).shelved);
   }
   return {ok:true,json:()=>structuredClone({project:p,projects:Object.values(topics),designs:[{id:"d",name:"设计"}],
    order:[],history:{sources:[],events:[]},showcase:true,model:{mode:"off"},reasons:{}})};
  }});
 const run=code=>vm.runInContext(code,context);
 for(const source of scripts)await run(source);
 assert.equal(elements["#toast"].textContent,undefined);
 return {run,requests,dialog,document,elements,page:()=>elements["#page"].innerHTML,gallery:()=>elements["#gallery"].innerHTML};
}

test("report link keeps the right file in focus, escapes metadata and links to the source cases",async()=>{
 const {run,page,elements,requests}=await session(topic(),"?topic=a&view=reports&file=report1");
 assert.match(page(),/找不到链接指定的成果/);
 run(`db.designs[0].files=[2,1].map(n=>({id:"report"+n,at:n,name:"馆.docx",ext:"docx",location:"F:/馆"+n+".docx",size:42,
  report:{title:"比较<示例>"+n,topicName:p.name,topic:"a",cases:1,template:"comparison",query:"看海",sources:[{topic:"b",case:"old",name:"前厅",project:"宾馆"}]}}));render()`);
 assert.match(page(),/selected-report/);
 assert.match(page(),/href="\?topic=b&amp;case=old"/);
 assert.match(page(),/比较&lt;示例&gt;1/);
 assert.match(page(),/href="\/files\/d\/report1\?download=1"/);
 assert.ok(page().indexOf("馆1.docx")<page().indexOf("馆2.docx"));
 assert.match(elements["#side"].innerHTML,/项目成果/);
 await run('act("reportFolder","d/report1")');
 assert.equal(requests.at(-1).action,"openReportFolder");
 assert.equal(requests.at(-1).id,"report1");
 await run('let copied; const navigator={clipboard:{writeText:text=>copied=text}};act("copyReport","report1")');
 assert.equal(run("copied"),"F:/馆1.docx");
 await run('act("go","reports")');
 assert.ok(page().indexOf("馆1.docx")>page().indexOf("馆2.docx"));
 run('go("vault")');
 assert.match(page(),/查看成果位置/);
});

test("offline library never loads remote images and project files remain visible without topics",async()=>{
 const {run,page,dialog,elements}=await session(topic(),"?topic=a&view=vault");
 run(`db.offline=true;pictures=true;db.designs[0].category="私人住宅";
 db.designs.push({id:"unfiled",name:"未归档",category:"其他",files:[
 {id:"doc",name:"设计任务书.txt",size:120,ext:"txt"}]});
 db.localImages=[{id:"photo",design:"d",topic:"a",url:"/images/topic/id.png",kind:"实景",caption:"庭院",name:"住居"}];
 render()`);
 assert.match(page(),/1 张本地图件 · 1 份项目文件/);
 assert.match(page(),/href="\/files\/unfiled\/doc"/);
 assert.match(page(),/src="\/images\/topic\/id.png"/);
 assert.match(page(),/恢复联网/);
 await run('researchAction("groupFiles","d")');
 assert.match(page(),/1 张本地图件 · 0 份项目文件/);
 assert.doesNotMatch(page(),/设计任务书\.txt|\/files\/unfiled\/doc/);
 assert.doesNotMatch(elements["#bar"].innerHTML,/课题a/);
 run('go("hub")');
 await run('researchAction("groupFilter","私人住宅")');
 assert.match(page(),/data-id="d"/);
 assert.doesNotMatch(page(),/data-id="unfiled"/);
 run('album("old")');
 assert.match(dialog.innerHTML,/原站图件需联网/);
 assert.doesNotMatch(dialog.innerHTML,/src="https:|显示原站图/);
 assert.doesNotMatch(run('cover(cBy("old"))+mediaCell(cBy("old"),"剖面")'),/src="https:/);
});

test("outputs bind same named cases to the exact topic and never preselect unlinked results",async()=>{
 const {run,page}=await session(topic(),"?topic=a");
 run('go("recall")');
 assert.match(page(),/生成成果/);
 run('recallResult={hits:[{id:"b",evidence:[{case:"old"}]},{id:"a",evidence:[{case:"not-saved"}]}]}');
 const rows=run('reportOptions(["a","b"].map(topic=>({topic,name:"研究",project:"课题"+topic,cases:[{case:"old",name:"旧馆",local:2}]})),"recall")');
 assert.equal(rows[0].key,"b/old");
 assert.equal(rows[0].checked,true);
 assert.equal(rows[1].checked,false);
 run('recallResult={hits:["a","b","c","d"].map(id=>({id,partial:id==="c",evidence:[{case:"old",pending:id==="d"}]}))}');
 const next=run('reportOptions(["a","b","c","d"].map(topic=>({topic,name:"题目",project:topic,cases:[{case:"old",name:"ab".includes(topic)?"同名建筑":topic}]})),"recall")');
 assert.equal(next.length,4);
 assert.deepEqual(Array.from(next.filter(r=>r.checked),r=>r.key),["a/old"]);
 assert.equal(run('reportOptions([{topic:"b",name:"一",project:"测试",cases:[]}],"recall").length'),0);
 run('db.intake={enabled:true,root:"D:/<文件>",cases:1,skipped:0,imported:1,errors:[]};go("vault")');
 assert.match(page(),/每 8 秒检查/);
 assert.match(page(),/打开文件夹/);
 assert.match(page(),/D:\/&lt;文件&gt;/);
});

test("local uploads keep binary data outside JSON and support per-file naming and classification",async()=>{
 const {run}=await session(topic(),"?topic=a");
 assert.match(run("imagePicker()"),/type="file".*multiple/);
 for(const [name,kind] of [["首层平面图","平面"],["site_plan","总图"],["住宅实景","实景"],
                           ["横剖面","剖面"],["立面分析","图解"],["IMG_247","其他"]]){
  assert.equal(run("imageKind("+JSON.stringify(name)+")"),kind);
 }
 const packet=await run('imageBody({action:"add"},[{caption:"首层",kind:"平面",file:new Blob(["x\\ny"])}]).text()');
 const line=packet.indexOf("\n");
 assert.deepEqual(JSON.parse(packet.slice(0,line)),{action:"add",images:[{caption:"首层",kind:"平面",size:3}]});
 assert.equal(packet.slice(line+1),"x\ny");
});

test("disabling publisher previews keeps local originals in cards, comparisons, galleries and viewer",async()=>{
 const p=topic(),url="/images/topic/id.png";
 p.cases[0].sources.push({url:"",label:"原图",fields:[],media:[
  {id:"local",kind:"剖面",local:true,url,preview:url,caption:"入口<剖面>"}
 ]});
 const {run,dialog}=await session(p,"?topic=a");
 run('pictures=false');
 for(const code of ['cover(cBy("old"))','mediaCell(cBy("old"),"剖面")','mediaSummary(cBy("old"))']){
  assert.match(run(code),/src="\/images\/topic\/id.png"/);
 }
 run('album("old")');
 assert.match(dialog.innerHTML,/入口&lt;剖面&gt;/);
 assert.match(dialog.innerHTML,/本地图件/);
 assert.doesNotMatch(dialog.innerHTML,/src="https:/);
 run('viewPlate("old|1")');
 assert.match(dialog.innerHTML,/预览缩放/);
 assert.match(dialog.innerHTML,/尚未读图/);
 assert.doesNotMatch(dialog.innerHTML,/显示原站图|署名见发布方原文/);
});

test("old topics, kind links and case links still work and switching topics clears the inbox",async()=>{
 const a=topic();
 a.cases.push(candidate());
 a.codexRuns=[receipt(1,{new:["new"],images:1})];
 const {run,page,requests,dialog}=await session(a);
 assert.match(page(),/data-id="codex" class="current"/);
 assert.equal(run("location.search"),"?topic=a&inbox=1");
 await run('act("switch","b")');
 assert.equal(run("location.search"),"?topic=b");
 run('go("explore")');
 assert.doesNotMatch(page(),/Codex|新馆/);
 run('go("update")');
 assert.match(page(),/还没有检查记录/);
 await run('load("b",new URLSearchParams("inbox=1"))');
 assert.match(run('$("#gallery").innerHTML'),/暂无待入库/);
 await run('load("b",new URLSearchParams("kind=剖面"))');
 assert.equal(run('scope==="rank"&&mediaKind==="剖面"'),true);
 await run('load("b",new URLSearchParams("case=old&kind=剖面"))');
 assert.match(dialog.innerHTML,/旧馆剖面/);
 assert.deepEqual(requests,["a","b","b","b","b"]);
});

test("new candidates offer publisher, album and existing manual draft and confirmation flow",async()=>{
 const p=topic();
 p.cases.push(candidate(),building("other","普通线索"));
 p.codexRuns=[receipt(1,{new:["new"],images:1})];
 const {run,page,gallery,requests,dialog}=await session(p);
 assert.match(page(),/新增 1 案 · 0 案补图 · 新增 1 张图/);
 assert.match(gallery(),/src="https:\/\/oss.gooood.cn\/new.jpg"/);
 assert.match(gallery(),/侧窗采光，朝向待核/);
 assert.match(gallery(),/data-act="album" data-id="new"/);
 assert.match(gallery(),/href="https:\/\/www.gooood.cn\/new.htm"/);
 assert.doesNotMatch(gallery(),/旧馆|普通线索/);
 run('go("update")');
 assert.match(page(),/新增 · 候选/);
 assert.equal(page().match(/data-act="seen" data-id="new"/g).length,1);
 await run('act("inbox")');
 assert.equal(run("location.search"),"?topic=a&inbox=1");
 await run('act("pick","new")');
 assert.match(gallery(),/aria-pressed="true"/);
 await run('act("confirm")');
 assert.match(dialog.innerHTML,/仅以上案例进入案例库/);
 assert.match(dialog.innerHTML,/新馆/);
 assert.deepEqual(requests,["a",{ids:["new"],action:"draft",project:"a"}]);
 assert.deepEqual(p.library,["old"]);
});

test("a batch isolates pending candidates and labels history, admission and library filters",async()=>{
 const p=topic();
 p.activeBatch="2";
 p.batches=[{id:"1",name:"首层",started:1700000000,pending:{draft:[],seeds:[],focus:"临海入口"}},
            {id:"2",name:"空中<花园>",started:1700100000}];
 p.rounds=[{action:"confirm",ids:["old"],at:1700000000,batch:"1",focus:"临海入口"},
           {action:"refine",ids:["new"],at:1700100000,batch:"2",focus:"退台"}];
 p.cases[0].admittedIn="1";
 p.cases.push(candidate(),{...building("hit","新线索"),foundIn:"2"},building("other","其他批次"));
 p.draft=["new"];p.seeds=["new"];p.focus="退台";
 const {run,page,gallery,dialog,requests}=await session(p,"?topic=a");
 assert.match(page(),/第 2 批 · 空中&lt;花园&gt;/);
 assert.match(page(),/本批清单 2/);
 assert.doesNotMatch(page(),/class="steps"/);
 await run('act("scope","batch")');
 assert.match(gallery(),/新线索/);
 assert.match(gallery(),/新馆/);
 assert.doesNotMatch(gallery(),/其他批次|旧馆/);
 await run('act("confirm")');
 assert.match(dialog.innerHTML,/name="admit" value="new" checked/);
 assert.deepEqual([...dialog.innerHTML.matchAll(/name="admit" value="([^"]+)"/g)].map(m=>m[1]),["new"]);
 await run('act("batches")');
 assert.match(dialog.innerHTML,/第 1 批 · 首层/);
 assert.match(dialog.innerHTML,/查看过程 · 1 条/);
 assert.match(dialog.innerHTML,/切换到这批/);
 await run('act("batchLibrary","1")');
 assert.match(page(),/按选案批次筛选/);
 assert.match(gallery(),/旧馆/);
 assert.doesNotMatch(gallery(),/新线索|新馆/);
 assert.deepEqual(requests,["a"]);
});

test("review candidate removals without modifying the draft or including the library",async()=>{
 const p=topic();
 p.cases.push(candidate(),building("lead","步行桥 <旧线索>"));
 p.draft=["new","lead"];
 const {run,page,gallery,dialog,requests,elements}=await session(p);
 run('db.offTopic=["lead"];go("explore")');
 assert.match(page(),/查看并移除/);
 assert.match(elements["#tray"].innerHTML,/移除所选/);
 await run('act("reviewUnmatched")');
 assert.match(dialog.innerHTML,/步行桥 &lt;旧线索&gt;/);
 assert.doesNotMatch(dialog.innerHTML,/新馆|旧馆/);
 await run('act("dismissSelected")');
 assert.equal((dialog.innerHTML.match(/type="checkbox"/g)||[]).length,2);
 await run('act("close");act("scope","online")');
 assert.match(gallery(),/data-act="dismiss" data-id="lead"/);
 assert.doesNotMatch(gallery(),/新馆/);
 await run('act("dismiss","lead")');
 assert.match(dialog.innerHTML,/确认移除/);
 assert.equal((dialog.innerHTML.match(/type="checkbox"/g)||[]).length,1);
 assert.deepEqual(requests,["a"]);
 run('go("library")');
 assert.doesNotMatch(gallery()+elements["#tray"].innerHTML,/移除所选|data-act="dismiss"/);
});

test("removed cases only appear in removed view, can be restored and stay out of compact sync",async()=>{
 const p=topic();
 p.cases.push({...candidate(),shelved:true},building("lead","步行桥"));
 p.codexRuns=[receipt(1,{new:["new"],images:1})];
 const {run,page,gallery,requests}=await session(p);
 assert.doesNotMatch(page()+gallery(),/新馆/);
 await run('act("scope","all")');
 assert.doesNotMatch(gallery(),/新馆/);
 assert.equal(run('leads().length'),1);
 await run('act("scope","removed")');
 assert.match(gallery(),/data-act="restore" data-id="new"/);
 assert.doesNotMatch(gallery(),/data-act="pick"|步行桥/);
 await run('act("restore","new")');
 assert.deepEqual(requests.at(-1),{ids:["new"],action:"restore",project:"a"});
 assert.equal(run("codexCandidates().length"),1);
 assert.match(gallery(),/新馆/);
});

test("an image-only update opens the saved case album without a codex flag",async()=>{
 const p=topic();
 p.codexRuns=[receipt(2,{updated:["old"],images:1})];
 const {run,page,gallery,dialog}=await session(p);
 assert.match(page(),/新增 0 案 · 1 案补图 · 新增 1 张图/);
 assert.match(page(),/补图 · 已入库/);
 assert.match(page(),/data-act="album" data-id="old"/);
 assert.doesNotMatch(gallery(),/data-act="pick"/);
 run('go("update")');
 assert.doesNotMatch(page(),/还没有检查记录/);
 assert.match(page(),/data-act="detail" data-id="old"/);
 await run('act("album","old")');
 assert.match(dialog.innerHTML,/旧馆剖面/);
 assert.match(dialog.innerHTML,/原文/);
});

test("unchanged and failed runs retain older candidates and escape messages",async()=>{
 const p=topic();
 p.cases.push({...candidate(),seen:true});
 p.codexRuns=[receipt(3,{skipped:2}),receipt(2,{errors:["<b>站点不可用</b>"]})];
 const {run,page,gallery}=await session(p);
 assert.match(page(),/无变化.*2 案/);
 assert.match(gallery(),/新馆/);
 run('go("update")');
 assert.match(page(),/此前同步 · 1 轮/);
 assert.match(page(),/同步提示 · &lt;b&gt;站点不可用&lt;\/b&gt;/);
 assert.doesNotMatch(page(),/<b>站点不可用/);
});

test("a merged candidate links only to its current parent, and missing cases offer no stale actions",async()=>{
 const p=topic();
 p.cases.push({...candidate(),parent:"old"});
 p.codexRuns=[receipt(4,{new:["new","removed"],images:2})];
 const {run,page,gallery,dialog}=await session(p);
 assert.match(gallery(),/暂无待入库/);
 run('go("update")');
 assert.match(page(),/已合并 · 已入库/);
 assert.match(page(),/案例已移除/);
 assert.match(page(),/data-act="album" data-id="old"/);
 assert.doesNotMatch(page(),/data-id="(new|removed)"/);
 await run('act("album","old")');
 assert.match(dialog.innerHTML,/旧馆剖面/);
 assert.match(dialog.innerHTML,/新馆剖面/);
});

test("same-second refresh keeps scope, selection, filter caret, modal and unsent recall query",async()=>{
 const p=topic();
 p.cases.push(candidate());
 p.draft=["new"];
 p.codexRuns=[receipt(1,{new:["new"],images:1})];
 const {run,page,gallery,dialog,document,elements}=await session(p);
 let caret;
 document.activeElement=elements["#filter"]={id:"filter",selectionStart:0,selectionEnd:1,selectionDirection:"forward",
  focus(){},setSelectionRange(...args){caret=args}};
 run('filter="新";mediaKind="剖面";compareIds=["old"];limit=20');
 p.codexRuns.unshift(receipt(2,{skipped:1}));
 await run("refresh()");
 assert.match(page(),/无变化/);
 assert.match(gallery(),/aria-pressed="true"/);
 assert.equal(run('scope==="codex"&&mediaKind==="剖面"&&filter==="新"&&limit===20&&compareIds[0]==="old"'),true);
 assert.deepEqual(caret,[0,1,"forward"]);
 document.activeElement=null;
 await run('act("edit","new")');
 dialog.innerHTML="未保存的批注";
 p.codexRuns.unshift(receipt(3,{errors:["来源无法访问"]}));
 await run("refresh()");
 assert.match(page(),/来源无法访问/);
 assert.equal(dialog.open,true);
 assert.equal(dialog.innerHTML,"未保存的批注");
 run('go("recall")');
 elements["#page"].innerHTML="尚未提交的问题";
 p.codexRuns.unshift(receipt(4));
 await run("refresh()");
 assert.equal(page(),"尚未提交的问题");
 assert.equal(elements["#toast"].textContent,undefined);
});

test("switch the interface without translating user input or enum values",async()=>{
 const {run,elements,requests}=await session({...topic(),name:"保存",question:"图件"});
 const count=requests.length;
 run('setInterfaceLanguage("en");render()');
 assert.match(elements["#side"].innerHTML,/Case library/);
 assert.match(elements["#bar"].innerHTML,/保存/);
 assert.match(elements["#page"].innerHTML,/图件/);
 assert.match(run('select("reading","",["已读"],"已读")'),/value="已读" selected>Read</);
 assert.match(run('select("design","",[["x","保存"]],"x")'),/value="x" selected>保存</);
 run('setInterfaceLanguage("ja");render()');
 assert.match(elements["#side"].innerHTML,/事例ライブラリ/);
 run('setInterfaceLanguage("invalid")');
 assert.equal(run("interfaceLanguage"),"ja");
 run('setInterfaceLanguage("zh-CN");render()');
 assert.match(elements["#side"].innerHTML,/案例库/);
 assert.equal(requests.length,count);
});

test("every fixed interface string has English and Japanese text, including navigation and image filters",async()=>{
 const {run}=await session(topic());
 const translated=run('messages');
 const terms=[...new Set(scripts.flatMap(script=>[...script.matchAll(/\bui\("([^"]+)"\)/g)].map(m=>m[1])))];
 for(const label of [...terms,...run('[...Object.values(nav),...Object.values(fields),...uploadKinds]')]){
  assert.ok(Object.hasOwn(translated,label),label);
  assert.equal(translated[label].length,2,label);
  for(const text of translated[label])assert.ok(text.trim(),label);
 }
});
