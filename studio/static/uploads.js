"use strict";

const uploadKinds=["实景","平面","剖面","总图","图解","其他"];
function imageKind(name){
 const t=name.replace(/[-_]/g," ");
 if(/总平|總平|总图|site plan|master ?plan/i.test(t))return "总图";
 if(/剖面|剖视|\bsections?\b/i.test(t))return "剖面";
 if(/平面|层图|層圖|\bplans?\b/i.test(t))return "平面";
 if(/图解|示意|轴测|透视|效果图|渲染|分析图|立面|diagram|render|axonomet|elevation/i.test(t))return "图解";
 if(/实景|摄影|实拍|照片|建成照|\bphoto(s|graphy)?\b/i.test(t))return "实景";
 return "其他";
}

function imagePicker(){
 return `<section class="upload-box" aria-label="${ui("本地图件")}">
 <div class="line"><b>${ui("照片与图纸")}</b><small aria-live="polite" class="upload-count">${ui("仅保存在本机")}</small></div>
 <label class="upload-drop">
 <input type="file" aria-label="${ui("选择图片")}" multiple accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp">
 <span>${ic("image",21)} ${ui("选择图片")}</span> ${ui("或拖入、粘贴图片")}
 <small>${ui("JPG、PNG、WebP · 最多 20 张，单张 20 MB，共 60 MB")}</small>
 </label>
 <div class="upload-alert warning" role="alert"></div>
 <div class="upload-list"></div></section>`;
}

function bindImagePicker(form){
 const box=form.querySelector(".upload-box"),picker=box.querySelector("input");
 const drop=box.querySelector(".upload-drop"),list=box.querySelector(".upload-list");
 const count=box.querySelector(".upload-count"),error=box.querySelector(".upload-alert");
 const selected=new Map(),mb=1024*1024;
 const size=()=>[...selected.values()].reduce((n,item)=>n+item.file.size,0);
 function update(){
  const bytes=size();
  const unit=bytes<mb?Math.ceil(bytes/1024)+" KB":(bytes/mb).toFixed(1)+" MB";
  count.textContent=selected.size?`${ui("已选")} ${selected.size} ${ui("张 ·")} ${unit}`:ui("仅保存在本机");
 }
 function addFiles(files){
  const issues=new Set();
  for(const file of files){
   if(selected.size>=20){issues.add(ui("一次最多选择 20 张图片"));break}
   if(!file.size||file.size>20*mb){issues.add(ui("请检查空文件或超过 20 MB 的图片"));continue}
   if(size()+file.size>60*mb){issues.add(ui("图片合计不能超过 60 MB"));continue}
   if(!/^image\/(jpeg|png|webp)$/i.test(file.type)&&!/\.(jpe?g|png|webp)$/i.test(file.name)){
    issues.add(ui("请选择 JPG、PNG 或 WebP 图片"));continue;
   }
   const title=file.name.replace(/\.[^.]+$/,"").trim().slice(0,240)||"图件";
   const kind=imageKind(title),url=URL.createObjectURL(file);
   const row=document.createElement("div");
   row.className="upload-row";
   row.innerHTML=`<img alt="${h(title)}" src="${h(url)}">
    <input aria-label="${ui("图名")}" maxlength="240" placeholder="${ui("图名")}" value="${h(title)}" required>
    <select aria-label="${ui("图件类型")}">${uploadKinds.map(k=>`<option value="${k}" ${k===kind?"selected":""}>${ui(k)}</option>`).join("")}</select>
    <button type="button" class="icon" aria-label="${ui("移除图片")} ${h(title)}" title="${ui("移除图片")}">${ic("x",17)}</button>`;
   list.append(row);
   const valid=row.querySelector("img").decode().then(()=>true,()=>{
    row.classList.add("invalid");
    row.querySelector("img").alt=ui("无法预览");
    return false;
   });
   selected.set(row,{file,url,valid});
   row.querySelector("button").onclick=()=>{
    selected.delete(row);URL.revokeObjectURL(url);row.remove();update();
    error.textContent="";
   };
  }
  error.textContent=[...issues].join("。");update();
 }
 picker.onchange=()=>{addFiles(picker.files);picker.value=""};
 drop.ondragover=e=>{e.preventDefault();drop.classList.add("over-file")};
 drop.ondragleave=()=>drop.classList.remove("over-file");
 drop.ondrop=e=>{e.preventDefault();drop.classList.remove("over-file");addFiles(e.dataTransfer.files)};
 const paste=e=>{
  if(dialog.open&&form.isConnected&&e.clipboardData?.files.length){e.preventDefault();addFiles(e.clipboardData.files)}
 };
 dialog.addEventListener("paste",paste);
 dialog.addEventListener("close",()=>{
  dialog.removeEventListener("paste",paste);
  for(const {url} of selected.values())URL.revokeObjectURL(url);
  selected.clear();
 },{once:true});
 form.readImages=async()=>{
  const images=[];
  for(const [row,{file,valid}] of selected){
   if(!await valid)throw Error(file.name+" "+ui("无法预览，请移除后重新选择"));
   const caption=row.querySelector("input").value.trim();
   if(!caption)throw Error(ui("请填写每张图片的图名"));
   images.push({file,caption,kind:row.querySelector("select").value});
  }
  return images;
 };
}

// See local_images.receive. The browser streams the File parts without base64 encoding.
function imageBody(payload,images){
 const fields=images.map(({caption,kind,file})=>({caption,kind,size:file.size}));
 return new Blob([JSON.stringify({...payload,images:fields})+"\n",...images.map(m=>m.file)],
  {type:"application/octet-stream"});
}
