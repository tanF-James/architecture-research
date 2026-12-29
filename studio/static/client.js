// One wire format for the local server. No view state or DOM access.
async function atlasRequest(url,body,contentType="application/json"){
 const response=await fetch(url,{
  method:body===undefined?"GET":"POST",
  headers:{"X-Studio":"1","Content-Type":contentType},body
 });
 if(!response.ok)throw Error(ui((await response.json()).error));
 return response;
}

async function api(payload,project,images=[]){
 if(images.length){
  const response=await atlasRequest("/api/images",imageBody(payload,images),"application/octet-stream");
  return response.json();
 }
 const url="/api"+(project?"?project="+encodeURIComponent(project):"");
 const response=await atlasRequest(url,payload?JSON.stringify(payload):undefined);
 if(payload?.action==="export")return response.blob();
 if(payload?.action==="generate"){
  const file=response.headers.get("Content-Disposition")?.split("''")[1];
  return {name:file?decodeURIComponent(file):"",blob:await response.blob()};
 }
 return response.json();
}

async function uploadDocument(project,design,file){
 const body=new Blob([JSON.stringify({project,design,name:file.name})+"\n",file],{type:"application/octet-stream"});
 const response=await atlasRequest("/api/files",body,"application/octet-stream");
 return response.json();
}

// See local_images.receive. The browser streams the File parts without base64 encoding.
function imageBody(payload,images){
 const fields=images.map(({caption,kind,file})=>({caption,kind,size:file.size}));
 return new Blob([JSON.stringify({...payload,images:fields})+"\n",...images.map(m=>m.file)],
  {type:"application/octet-stream"});
}
