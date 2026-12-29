// Optional offline UI regression checks. Run with node --test tests/test_navigation.cjs
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const source=["i18n.js","research.js"].map(file=>fs.readFileSync(path.join(__dirname,"../studio/static",file),"utf8")).join("\n");

function session(store=new Map()){
 const localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)};
 const context=vm.createContext({
  localStorage,document:{addEventListener(){},querySelectorAll:()=>[]},
  db:{designs:[{id:"sample"},{id:"a",name:"医院"},{id:"b",name:"博物馆"}],
   projects:[{id:"1",design:"a",name:"流线"},{id:"2",design:"b",name:"展厅采光"}]},
  p:{id:"2",design:"b"},ic:()=>"",btn:()=>"",ib:()=>"",h:String
 });
 vm.runInContext(source,context);
 return expression=>vm.runInContext(expression,context);
}

test("a first visit displays publisher images and an explicit opt-out survives",()=>{
 const store=new Map(), cover='cover({sources:[{label:"原文"}]})';
 const load=()=>{
  const run=session(store);
  run('materials=()=>[{media:[{kind:"平面",caption:"一层",preview:"https://oss.gooood.cn/plan.jpg"}]}]');
  return run(cover);
 };
 assert.match(load(),/src="https:\/\/oss\.gooood\.cn\/plan\.jpg"/);
 store.set("atlasOriginals","no");
 assert.doesNotMatch(load(),/<img/);
 store.set("atlasOriginals","yes");
 assert.match(load(),/no-referrer/);
});

test("sidebar keeps active project first and hides unused empty built-ins",()=>{
 const html=session()("topicMenu()");
 assert.ok(html.indexOf("博物馆")>=0 && html.indexOf("博物馆")<html.indexOf("医院"));
 assert.doesNotMatch(html,/tree-sample/);
 assert.match(html,/aria-expanded="true" aria-controls="tree-b"/);
 assert.match(html,/aria-current="page"/);
});

test("folder state survives reload and is shared with the project overview",()=>{
 const store=new Map();
 let run=session(store);
 run('toggleGroup("a"); toggleGroup("b")');
 run=session(store);
 assert.equal(run('expanded("b")'),false);
 assert.equal(run('expanded("a")'),true);
 assert.match(run("hub()"),/id="hub-b" hidden/);
 assert.match(run("topicMenu()"),/id="tree-b" class="tree-topics" hidden/);
 run('toggleGroup("b")');
 assert.equal(run('expanded("b") && expanded("a")'),true);
});

test("drawing zoom stays bounded and supports fit to window",()=>{
 const run=session();
 run('const img={naturalWidth:960,style:{}},box={dataset:{},querySelector:()=>img}; const $=()=>box;');
 run('for(let i=0;i<12;i++)zoomDrawing("in")');
 assert.equal(run("img.style.width"),"500%");
 run('zoomDrawing("fit");zoomDrawing("out")');
 assert.equal(run("img.style.width"),"100%");
});
