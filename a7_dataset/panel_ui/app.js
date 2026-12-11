"use strict";
const $=id=>document.getElementById(id);
let caps=null,last=null,appearanceRuns=[],directionJob=null;
const msg=s=>{$("status").textContent=s;};
async function api(path,data){
  const base=document.querySelector('meta[name="a7-api-base"]').content;
  const response=await fetch(base+path,{method:data===undefined?"GET":"POST",
    headers:{"Authorization":"Bearer "+$("token").value,"Content-Type":"application/json"},
    ...(data===undefined?{}:{body:JSON.stringify(data)})});
  const value=await response.json();
  if(!response.ok)throw Error(value.error||response.status);
  return value;
}
function options(node,values){node.replaceChildren(...values.map(v=>{const o=document.createElement("option");o.value=v;o.textContent=v;return o;}));}
function familyOptions(){options($("family"),caps.presets[$("profile").value].map(x=>x.family));}
function num(id){const n=Number($(id).value);if(!$(id).value.trim()||!Number.isInteger(n))throw Error("Informe um inteiro em "+id);return n;}
function recipe(){return JSON.parse($("recipe").value);}
function currentPart(r){return r.parts?r.parts[Number($("part").value)].primitive:r;}
function controls(){
  const r=recipe(),p=currentPart(r),node=$("controls");node.replaceChildren();
  $("attachmentResize").hidden=!(r.version===2&&Array.isArray(r.sockets)&&Array.isArray(r.parts));
  $("attachmentRx").value=p.rx??"";$("attachmentRy").value=p.ry??"";
  const fields=[["rx","Largura (raio X)"],["ry","Altura (raio Y)"],["depth","Relevo"],["angle","Rotação (rad)"]];
  if(p.center)fields.push(["center.0","Centro X"],["center.1","Centro Y"]);
  for(const [key,label] of fields){
    const l=document.createElement("label"),i=document.createElement("input");
    l.textContent=label;i.type="number";i.step=".01";
    i.value=key.startsWith("center.")?p.center[Number(key.at(-1))]:p[key];
    i.addEventListener("change",()=>{
      const updated=recipe(),part=currentPart(updated),v=Number(i.value);
      if(!i.value.trim()||!Number.isFinite(v))return;
      if(key.startsWith("center."))part.center[Number(key.at(-1))]=v;else part[key]=v;
      $("recipe").value=JSON.stringify(updated,null,2);
      $("review").textContent="Alteração pendente de validação.";
    });l.append(i);node.append(l);
  }
}
function showPreview(){
  if(!last)return;
  const k=$("map").value,p=k==="image"?last.image:last.maps[k];
  if(!p){$("preview").removeAttribute("src");$("review").textContent="Mapa indisponível nesta prévia.";return;}
  $("preview").src="data:image/png;base64,"+p.png_base64;
  $("review").textContent="Prévia válida · revisão artística necessária.";
}
function setPreview(v,selectedPart){
  last=v;$("recipe").value=JSON.stringify(v.recipe,null,2);
  $("part").replaceChildren(...(v.recipe.parts||[{id:"Superfície"}]).map((p,i)=>{const o=document.createElement("option");o.value=String(i);o.textContent=p.id;return o;}));
  const at=v.recipe.parts?.findIndex(p=>p.id===selectedPart);
  if(at>=0)$("part").value=String(at);
  const labels={image:"Sprite",mask:"Máscara",depth:"Profundidade",normal:"Normais",parts:"Partes visíveis"};
  options($("map"),["image",...Object.keys(v.maps)]);
  for(const o of $("map").options){
    const match=/^part-(\d+)$/.exec(o.value);
    o.textContent=match?"Máscara visível · "+v.recipe.parts[Number(match[1])-1].id:labels[o.value]||o.value;
  }
  controls();$("map").value="image";showPreview();
}
function bind(id,fn){$(id).addEventListener("click",async()=>{try{await fn();}catch(e){msg(e.message);}});}
async function refresh(){
  const [jobs,catalog]=await Promise.all([api("jobs"),api("catalog")]);
  $("jobs").replaceChildren();
  for(const j of jobs){
    const a=document.createElement("article"),t=document.createElement("strong");
    t.textContent=j.id+" · "+j.status+" · "+j.phase;a.append(t);
    if(j.total!==null&&j.total>0){const p=document.createElement("progress");p.max=j.total;p.value=j.done;a.append(p);const s=document.createElement("span");s.textContent=j.done+" / "+j.total;a.append(s);}
    if(j.error){const p=document.createElement("p");p.textContent=j.error;a.append(p);}
    if(j.status==="queued"){const b=document.createElement("button");b.textContent="Cancelar pendente";b.addEventListener("click",async()=>{try{await api("cancel",{id:j.id});await refresh();}catch(e){msg(e.message);}});a.append(b);}
    $("jobs").append(a);
  }
  if(!jobs.length)$("jobs").textContent="Nenhum trabalho.";
  const selected=$("appearanceRun").value;
  appearanceRuns=catalog.runs.filter(r=>r.kind==="appearance"&&r.status==="completed");
  options($("appearanceRun"),appearanceRuns.map(r=>r.id));
  if(appearanceRuns.some(r=>r.id===selected))$("appearanceRun").value=selected;
  $("catalog").replaceChildren();
  for(const [label,records] of [["Datasets",catalog.datasets],["Treinos",catalog.runs],["Registros inválidos",catalog.invalid]]){
    const h=document.createElement("h3");h.textContent=label+" ("+records.length+")";$("catalog").append(h);
    for(const r of records){const a=document.createElement("article");a.textContent=r.id+" · "+(r.kind||"")+" · "+(r.status||r.reason||"");if(r.splits)a.textContent+=" · "+Object.entries(r.splits).map(([k,v])=>k+": "+v.count).join(" / ");$("catalog").append(a);}
  }
}
bind("connect",async()=>{caps=await api("capabilities");options($("profile"),Object.keys(caps.profiles));options($("generationProfile"),Object.keys(caps.generation_profiles));options($("appearanceStyle"),caps.appearance_styles);options($("directionFamily"),caps.directional_preview_families);familyOptions();await refresh();msg("Conectado · "+caps.version);});
$("profile").addEventListener("change",()=>{if(caps)familyOptions();});
$("part").addEventListener("change",()=>{try{controls();}catch(e){msg(e.message);}});
$("map").addEventListener("change",showPreview);
$("recipe").addEventListener("input",()=>{$("review").textContent="Alteração pendente de validação.";});
bind("preset",async()=>setPreview(await api("preset",{profile:$("profile").value,family:$("family").value,seed:num("seed"),size:num("size")})));
bind("validate",async()=>setPreview(await api("preview",{recipe:recipe()})));
bind("applyAttachmentResize",async()=>{
  const r=recipe(),part=r.parts?.[Number($("part").value)]?.id;
  const fields=[$("attachmentRx"),$("attachmentRy")];
  if(!part||!fields.every(f=>f.reportValidity()))throw Error("Selecione uma peça e informe raios válidos.");
  const b=$("applyAttachmentResize");b.disabled=true;
  try{
    const v=await api("resize-attached",{recipe:r,part,radii:{rx:fields[0].valueAsNumber,ry:fields[1].valueAsNumber}});
    setPreview(v,part);msg("Peça redimensionada com os encaixes preservados.");
  }finally{b.disabled=false;}
});
function downloadBlob(blob,name){
  const a=document.createElement("a"),url=URL.createObjectURL(blob);
  a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
const jsonBlob=x=>new Blob([JSON.stringify(x,null,2)],{type:"application/json"});
async function validatedPreview(){
  const v=await api("preview",{recipe:recipe()});setPreview(v);return v;
}
bind("download",async()=>{
  const v=await validatedPreview();
  downloadBlob(jsonBlob(v.recipe),"recipe-"+v.recipe_sha256.slice(0,12)+".json");
});
bind("downloadPng",async()=>{
  const key=$("map").value;
  const v=await validatedPreview(), p=key==="image"?v.image:v.maps[key];
  if(!p)throw Error("Mapa indisponível na receita validada.");
  $("map").value=key;showPreview();
  downloadBlob(new Blob([Uint8Array.from(atob(p.png_base64),c=>c.charCodeAt(0))],{type:"image/png"}),
    "preview-"+v.recipe_sha256.slice(0,12)+"-"+key+".png");
});
bind("downloadPackage",async()=>{
  const v=await validatedPreview();
  downloadBlob(jsonBlob({schema:"A7_PANEL_PREVIEW_BUNDLE_V1",...v}),
    "preview-"+v.recipe_sha256.slice(0,12)+".json");
});
async function enqueue(operation,parameters){await api("jobs",{id:$("job").value,request:{operation,parameters}});await refresh();msg("Trabalho enfileirado; execução ainda não iniciada.");}
bind("generate",async()=>{const profile=$("generationProfile").value,kind=caps.generation_profiles[profile];const p={name:$("dataset").value,kind,profile,seed:num("seed"),size:num("size"),recipes_only:$("recipesOnly").checked};if(kind==="anatomy"||kind==="appearance")p.count=num("count");else Object.assign(p,{train_count:num("count"),validation_count:num("valCount"),test_count:num("testCount")});await enqueue("generate",p);});
bind("train",async()=>enqueue("train",{dataset:$("dataset").value,run:$("run").value,epochs:num("epochs"),batch_size:num("batch")}));
bind("refresh",refresh);
bind("execute",async()=>{if(!confirm("Executar o próximo trabalho pendente agora?"))return;$("execute").disabled=true;const timer=setInterval(()=>refresh().catch(()=>{}),2000);try{const r=await api("run-next",{confirm:true});msg(r?"Resultado: "+r.status:"Fila vazia.");await refresh();}finally{clearInterval(timer);$("execute").disabled=false;}});
bind("appearancePredict",async()=>{
  $("appearanceImage").removeAttribute("src");
  $("appearanceOutfit").value="";
  $("appearanceStatus").textContent="Validando e prevendo...";
  try{
    const body=recipe();
    const run=appearanceRuns.find(r=>r.id===$("appearanceRun").value);
    if(!run)throw Error("Selecione um treino de aparência concluído.");
    if(body.schema!=="A7_ANATOMY_RECIPE_V1")throw Error("Escolha e valide uma prévia de anatomia.");
    const r=await api("appearance-inference",{body,style:$("appearanceStyle").value,run:run.id,
      report_sha256:run.report_sha256,weights_sha256:run.weights_sha256});
    $("appearanceOutfit").value=r.outfit?JSON.stringify(r.outfit,null,2):"";
    $("appearanceStatus").textContent=r.preview?.status==="review_required"?"Prévia válida; revisão necessária.":r.preview?.reason||r.reason||r.status;
    if(r.preview?.png_base64)$("appearanceImage").src="data:image/png;base64,"+r.preview.png_base64;
  }catch(e){$("appearanceStatus").textContent=e.message;throw e;}
});

const directionLabels={south:"Sul — frente",east:"Leste — perfil",north:"Norte — costas",west:"Oeste — perfil"};
function directionReset(){
  directionJob=null;$("directionExport").disabled=true;
  $("directionViews").replaceChildren();
}
for(const id of ["directionFamily","directionSeed","directionSize"]){
  $(id).addEventListener("input",()=>{directionReset();$("directionStatus").textContent="Parâmetros alterados; avalie novamente.";});
}
bind("directionPreview",async()=>{
  directionReset();
  const button=$("directionPreview");
  const inputs=["directionFamily","directionSeed","directionSize"].map($);
  button.disabled=true;inputs.forEach(el=>el.disabled=true);
  $("directionStatus").textContent="Avaliando as projeções...";
  try{
    const r=await api("directional-preview",{family:$("directionFamily").value,seed:num("directionSeed"),size:num("directionSize")});
    directionJob=r.job;
    $("directionExport").disabled=!directionJob;
    $("directionStatus").textContent=directionJob?"Conjunto completo para revisão local.":"Conjunto bloqueado: "+(r.proposal.reason||"rejeição");
    for(const d of ["south","east","north","west"]){
      const v=r.views[d],a=document.createElement("article"),h=document.createElement("h3");
      h.textContent=directionLabels[d];a.append(h);
      if(v.image){const im=document.createElement("img");im.alt="Diagnóstico "+directionLabels[d];im.src="data:image/png;base64,"+v.image.png_base64;a.append(im);}
      const state=document.createElement("p");state.textContent=v.result.status==="review_required"?"Vista local válida; revisão necessária.":"Rejeitada: "+v.result.reason;a.append(state);
      for(const [key,label] of [["fully_occluded","Partes ocultas"],["clipped","Cortadas"],["disconnected","Desconectadas"],["contact_outside_tolerance","Contato fora da tolerância"]]){
        const p=document.createElement("p");p.textContent=label+": "+(v.geometry[key].join(", ")||"nenhuma");a.append(p);
      }
      $("directionViews").append(a);
    }
  }catch(e){$("directionStatus").textContent=e.message;throw e;}
  finally{button.disabled=false;inputs.forEach(el=>el.disabled=false);}
});
bind("directionExport",async()=>{
  if(!directionJob)throw Error("Nenhum conjunto completo.");
  const a=document.createElement("a"),url=URL.createObjectURL(new Blob([JSON.stringify(directionJob,null,2)],{type:"application/json"}));
  a.href=url;a.download=directionJob.characterId+"-views.json";a.click();URL.revokeObjectURL(url);
});
