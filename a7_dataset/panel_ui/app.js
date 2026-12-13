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
bind("connect",async()=>{const connectionToken=$("token").value;caps=await api("capabilities");if(connectionToken!==$("token").value)throw Error("Token alterado durante a conexão; conecte novamente.");graphicsConfigure(caps.graphics_core);gmConfigure(caps.graphics_surface_passes,caps.graphics_lighting,caps.graphics_bundle);geaConfigure(caps.graphics_effect_animation);volumeConfigure(caps.volume_animation);compareConfigure(caps.volume_comparison);foundationConfigure(caps.geometry_authoring,caps.foundation_composition,caps.foundation_extrusion_preview,caps.foundation_assembly);options($("profile"),Object.keys(caps.profiles));options($("generationProfile"),Object.keys(caps.generation_profiles));options($("appearanceStyle"),caps.appearance_styles);options($("directionFamily"),caps.directional_preview_families);familyOptions();await refresh();msg("Conectado · "+caps.version);});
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


// Native volumetric animation lab. All renders use the authenticated API.
let volumeCaps=null, volumeBusy=false, volumeClips=[], volumeResultData=null;
const volumeDownloadIds=["volumeDownloadAtlas","volumeDownloadGif","volumeDownloadZip","volumeDownloadManifest"];
const volumeMessage=s=>{$("volumeStatus").textContent=s;};
function volumeClear(){
  volumeResultData=null;
  volumeDownloadIds.forEach(id=>$(id).disabled=true);
  $("volumeInspector").hidden=true;
  $("volumeAtlas").removeAttribute("src");
  $("volumeAtlasScroll").hidden=false;
  $("volumeFrameCanvas").width=1;
  $("volumeFrameCanvas").height=1;
  $("volumeFrameInfo").textContent="";
  $("volumeInspectStatus").textContent="";
  $("volumeFileSizes").textContent="";
  $("volumeResult").hidden=true;
  $("volumeOverview").removeAttribute("src");
  $("volumeSummary").textContent="";
  $("volumeManifest").textContent="";
}
function volumeObject(value, contract, label){
  if(!value||typeof value!=="object"||Array.isArray(value)||value.contract!==contract)
    throw Error(label+": contrato esperado "+contract);
  return value;
}
function volumeUpdateButton(){
  $("volumeRender").disabled=volumeBusy||compareBusy||!volumeCaps||!volumeClips.length;
}
function volumeConfigure(config){
  volumeCaps=config?.contract==="A7_PANEL_VOLUME_ANIMATION_PREVIEW_V1"?config:null;
  if(volumeCaps){
    const size=$("volumeSize");
    [size.min,size.max]=volumeCaps.sizeRange.map(String);
    if(!size.reportValidity())size.value=String(volumeCaps.defaultSize);
    volumeMessage("Carregue a receita e selecione um movimento.");
  }else volumeMessage("O servidor não anuncia a API volumétrica.");
  volumeUpdateButton();
}
function volumeTimeline(){
  const c=volumeClips.find(clip=>clip.id===$("volumeClip").value);
  $("volumeTimeline").textContent=c?
    c.frameCount+" quadros · "+c.frameDurationMs+" ms/quadro · "+(c.loop?"cíclica":"não cíclica"):
    "Carregue os movimentos para selecionar um clip.";
}
function volumeReadClips(){
  const selected=$("volumeClip").value;
  volumeClips=[];
  try{
    const text=$("volumeClips").value.trim();
    if(text){
      const value=JSON.parse(text),list=Array.isArray(value)?value:[value];
      if(!list.length)throw Error("A lista de movimentos está vazia.");
      for(const clip of list){
        volumeObject(clip,"A7_VOLUME_CLIP_V1","Movimento");
        if(typeof clip.id!=="string"||!clip.id||!Number.isInteger(clip.frameCount)||
           !Number.isInteger(clip.frameDurationMs)||typeof clip.loop!=="boolean")
          throw Error("Movimento sem ID ou linha do tempo válida.");
      }
      if(new Set(list.map(c=>c.id)).size!==list.length)throw Error("IDs de movimentos duplicados.");
      volumeClips=list;
    }
    options($("volumeClip"),volumeClips.map(c=>c.id));
    if(volumeClips.some(c=>c.id===selected))$("volumeClip").value=selected;
    volumeMessage(volumeClips.length?"Movimentos carregados; gere a prévia para validar.":"Informe um movimento.");
  }catch(e){
    options($("volumeClip"),[]);
    volumeMessage(e.message);
  }
  $("volumeClip").disabled=!volumeClips.length;
  volumeTimeline();
  volumeUpdateButton();
}
function volumeMaskControls(){
  const enabled=$("volumeUseMasks").checked;
  $("volumeMaskFields").hidden=!enabled;
  $("volumeMaskFile").disabled=!enabled;
  $("volumeMaskSpec").disabled=!enabled;
  $("volumeMaskSpec").required=enabled;
}
function volumeSetBusy(busy){
  volumeBusy=busy;
  $("volumeInputs").disabled=busy;
  volumeUpdateButton();
  compareUpdateButton();
}
for(const id of ["volumeRecipe","volumeClips","volumeClip","volumeSize","volumeUseMasks","volumeMaskSpec"]){
  $(id).addEventListener("input",()=>{
    volumeClear();
    volumeMessage("Parâmetros alterados; gere novamente.");
    if(id==="volumeClips")volumeReadClips();
    if(id==="volumeClip")volumeTimeline();
    if(id==="volumeUseMasks")volumeMaskControls();
  });
}
for(const [fileId,target] of [["volumeRecipeFile","volumeRecipe"],["volumeClipsFile","volumeClips"],["volumeMaskFile","volumeMaskSpec"]]){
  $(fileId).addEventListener("change",async()=>{
    const input=$(fileId),file=input.files[0];
    if(!file||volumeBusy)return;
    volumeClear();volumeSetBusy(true);
    try{
      // The existing HTTP JSON body budget is 1 MiB. Do not read larger files.
      if(file.size>1024*1024)throw Error("Arquivo excede o orçamento de formato HTTP de 1 MiB.");
      const raw=await file.text();
      JSON.parse(raw); // Keep original JSON text, not a silently edited recipe.
      $(target).value=raw;
      volumeMessage("Arquivo carregado; valide gerando a prévia.");
      if(target==="volumeClips")volumeReadClips();
    }catch(e){volumeMessage("Falha ao carregar: "+e.message);}
    finally{input.value="";volumeSetBusy(false);}
  });
}
// Keep original encoded artifacts for downloads; decoding occurs only when requested.
function volumeValidateArtifact(payload,media){
  if(!payload||payload.media_type!==media||typeof payload.base64!=="string"||
     !Number.isSafeInteger(payload.bytes)||payload.bytes<=0||
     typeof payload.sha256!=="string"||!/^([0-9a-f]{64})$/.test(payload.sha256))
    throw Error("Artefato de exportação inválido: "+media);
  const encoded=payload.base64;
  if(encoded.length!==4*Math.ceil(payload.bytes/3))
    throw Error("Tamanho Base64 incompatível.");
}
function volumeValidateAtlas(manifest,clip,size){
  if(manifest.contract!=="A7_VOLUME_ANIMATION_PREVIEW_V1"||
     manifest.frameCount!==clip.frameCount||manifest.frameDurationMs!==clip.frameDurationMs||
     manifest.loop!==clip.loop||manifest.artApproved!==false||manifest.runtimePromotion!==false||
     !Array.isArray(manifest.rowOrder)||manifest.rowOrder.join(",")!=="south,east,north,west"||
     !Number.isInteger(size)||size<32||size>1024||
     !Number.isInteger(manifest.frameCount)||manifest.frameCount<4||manifest.frameCount>32)
    throw Error("Manifesto do atlas incompatível.");
  for(const direction of manifest.rowOrder){
    const frames=manifest.directions?.[direction];
    if(!Array.isArray(frames)||frames.length!==manifest.frameCount||
       frames.some(name=>typeof name!=="string"||!name.endsWith(".png")))
      throw Error("Lista de quadros inválida.");
  }
}
function volumeDrawFrame(){
  const m=volumeResultData?.manifest;
  if(!m||$("volumeInspector").hidden)return;
  const atlas=$("volumeAtlas"),direction=$("volumeViewDirection").value;
  const row=m.rowOrder.indexOf(direction),field=$("volumeViewFrame");
  const frame=Number(field.value);
  const valid=row>=0&&field.value.trim()&&Number.isInteger(frame)&&frame>=1&&frame<=m.frameCount;
  $("volumePreviousFrame").disabled=!valid||frame<=1;
  $("volumeNextFrame").disabled=!valid||frame>=m.frameCount;
  const canvas=$("volumeFrameCanvas");
  canvas.width=m.size;canvas.height=m.size;
  if(!valid){
    $("volumeFrameInfo").textContent="Selecione um quadro entre 1 e "+m.frameCount+".";
    return;
  }
  const ctx=canvas.getContext("2d");
  if(!ctx)throw Error("Canvas indisponível neste navegador.");
  ctx.imageSmoothingEnabled=false;
  ctx.drawImage(atlas,(frame-1)*m.size,row*m.size,m.size,m.size,0,0,m.size,m.size);
  $("volumeFrameInfo").textContent=directionLabels[direction]+" · "+frame+"/"+m.frameCount+
    " · "+m.directions[direction][frame-1]+" · "+m.size+" × "+m.size+" px";
}
function volumeFrameChanged(){
  try{volumeDrawFrame();}
  catch(e){$("volumeInspectStatus").textContent=e.message;}
}
for(const id of ["volumeViewDirection","volumeViewFrame"])
  $(id).addEventListener("input",volumeFrameChanged);
for(const [id,delta] of [["volumePreviousFrame",-1],["volumeNextFrame",1]]){
  $(id).addEventListener("click",()=>{
    const m=volumeResultData?.manifest;
    if(!m)return;
    const field=$("volumeViewFrame"),next=Number(field.value)+delta;
    if(Number.isInteger(next)&&next>=1&&next<=m.frameCount){field.value=String(next);volumeFrameChanged();}
  });
}
async function volumeShowResult(result){
  volumeResultData=result;
  const m=result.manifest,atlas=$("volumeAtlas");
  $("volumeOverview").src="data:image/gif;base64,"+result.overview.base64;
  $("volumeSummary").textContent=m.id+" · "+m.frameCount+
    " quadros por direção · "+m.size+" px · revisão artística necessária.";
  $("volumeManifest").textContent=JSON.stringify(m,null,2);
  const bytes=n=>new Intl.NumberFormat("pt-BR").format(n)+" bytes";
  $("volumeFileSizes").textContent="PNG: "+bytes(result.spritesheet.bytes)+
    " · GIF: "+bytes(result.overview.bytes)+" · ZIP: "+bytes(result.bundle.bytes);
  $("volumeResult").hidden=false;
  volumeDownloadIds.forEach(id=>$(id).disabled=false);
  // Image decoding may fail at browser-specific maximum atlas dimensions.
  // Preserve the original downloads even when inspection is unsupported.
  atlas.src="data:image/png;base64,"+result.spritesheet.base64;
  try{
    await atlas.decode();
    if(atlas.naturalWidth!==m.size*m.frameCount||atlas.naturalHeight!==m.size*m.rowOrder.length)
      throw Error("Dimensões do PNG não correspondem ao manifesto.");
    options($("volumeViewDirection"),m.rowOrder);
    for(const option of $("volumeViewDirection").options)
      option.textContent=directionLabels[option.value];
    $("volumeViewFrame").max=String(m.frameCount);
    $("volumeViewFrame").value="1";
    $("volumeInspector").hidden=false;
    volumeDrawFrame();
  }catch(e){
    $("volumeInspector").hidden=true;
    $("volumeAtlasScroll").hidden=true;
    atlas.removeAttribute("src");
    $("volumeInspectStatus").textContent="Não foi possível inspecionar o atlas neste navegador: "+
      e.message+". Os downloads originais permanecem disponíveis.";
  }
}
function volumeArtifactBlob(payload){
  // Decode on demand, in chunks aligned to Base64 quartets.
  const chunks=[];
  let total=0;
  for(let i=0;i<payload.base64.length;i+=65536){
    const raw=atob(payload.base64.slice(i,i+65536)),bytes=new Uint8Array(raw.length);
    for(let j=0;j<raw.length;j++)bytes[j]=raw.charCodeAt(j);
    chunks.push(bytes);total+=bytes.length;
  }
  if(total!==payload.bytes)throw Error("Tamanho do arquivo não corresponde ao recibo.");
  return new Blob(chunks,{type:payload.media_type});
}
for(const [id,key,suffix] of [
  ["volumeDownloadAtlas","spritesheet","-spritesheet.png"],
  ["volumeDownloadGif","overview","-overview.gif"],
  ["volumeDownloadZip","bundle","-preview.zip"]
]){
  $(id).addEventListener("click",()=>{
    try{
      if(!volumeResultData)throw Error("Gere a prévia primeiro.");
      const payload=volumeResultData[key];
      downloadBlob(volumeArtifactBlob(payload),volumeResultData.manifest.id+suffix);
    }catch(e){volumeMessage(e.message);}
  });
}
$("volumeDownloadManifest").addEventListener("click",()=>{
  if(volumeResultData)downloadBlob(jsonBlob(volumeResultData.manifest),
    volumeResultData.manifest.id+"-animation.json");
});
$("volumeForm").addEventListener("submit",async event=>{
  event.preventDefault();
  if(volumeBusy||compareBusy||!volumeCaps)return;
  volumeClear();
  try{
    const recipe=volumeObject(JSON.parse($("volumeRecipe").value),volumeCaps.recipeContract,"Receita");
    volumeObject(recipe.rig,volumeCaps.rigContract,"Rig");
    const clip=volumeClips.find(c=>c.id===$("volumeClip").value);
    if(!clip)throw Error("Selecione um movimento.");
    const size=num("volumeSize"),[min,max]=volumeCaps.sizeRange;
    if(size<min||size>max)throw Error("Resolução fora do intervalo anunciado.");
    const request={recipe,clip,size};
    if($("volumeUseMasks").checked)
      request.mask_spec=volumeObject(JSON.parse($("volumeMaskSpec").value),volumeCaps.maskContract,"Máscaras");
    if(new TextEncoder().encode(JSON.stringify(request)).length>1024*1024)
      throw Error("Pedido excede o orçamento de formato HTTP de 1 MiB.");
    volumeSetBusy(true);
    volumeMessage("Renderizando por CPU; não há progresso por quadro nesta API.");
    const result=await api("volume-animation-preview",request);
    if(result.contract!==volumeCaps.contract||result.status!=="review_required"||
       result.art_approved!==false||result.training_approved!==false||result.runtime_promotion!==false||
       result.manifest?.id!==clip.id||result.manifest.size!==size||
       result.overview?.media_type!=="image/gif"||typeof result.overview.base64!=="string")
      throw Error("Resposta incompatível com a prévia solicitada.");
    volumeValidateAtlas(result.manifest,clip,size);
    volumeValidateArtifact(result.spritesheet,"image/png");
    volumeValidateArtifact(result.overview,"image/gif");
    volumeValidateArtifact(result.bundle,"application/zip");
    await volumeShowResult(result);
    volumeMessage("Prévia gerada; ainda não aprovada.");
  }catch(e){volumeClear();volumeMessage(e.message);}
  finally{volumeSetBusy(false);}
});


// Paired animation review: no new render algorithms or quality decisions.
let compareCaps=null, compareBusy=false, compareData=null;
const compareDownloads=["compareDownloadBoard","compareDownloadMetrics","compareDownloadZip"];
const compareFields=["compareBeforeRecipe","compareBeforeClip","compareAfterRecipe","compareAfterClip","compareSize"];
const compareMessage=s=>{$("compareStatus").textContent=s;};
function compareClear(){
  compareData=null;
  $("compareResult").hidden=true;
  $("compareBoard").removeAttribute("src");
  $("compareMetrics").replaceChildren();
  for(const id of ["compareSummary","compareBudget","compareReport"])$(id).textContent="";
  compareDownloads.forEach(id=>$(id).disabled=true);
}
function compareUpdateButton(){
  $("compareRender").disabled=compareBusy||volumeBusy||!compareCaps;
}
function compareConfigure(config){
  compareClear();
  compareCaps=config?.contract==="A7_PANEL_VOLUME_ANIMATION_COMPARISON_V1"?config:null;
  if(compareCaps){
    const size=$("compareSize");
    [size.min,size.max]=compareCaps.sizeRange.map(String);
    if(!size.checkValidity())size.value=String(compareCaps.defaultSize);
  }
  compareMessage(compareCaps?"Carregue as duas revisões.":"O servidor não anuncia a API de comparação.");
  compareUpdateButton();
}
function compareSetBusy(value){
  compareBusy=value;
  $("compareInputs").disabled=value;
  compareUpdateButton();
  volumeUpdateButton();
}
function compareRequest(){
  const variants={};
  for(const [label,id] of [["before","Before"],["after","After"]]){
    const recipe=volumeObject(JSON.parse($("compare"+id+"Recipe").value),compareCaps.recipeContract,"Receita "+label);
    volumeObject(recipe.rig,compareCaps.rigContract,"Rig "+label);
    const clip=volumeObject(JSON.parse($("compare"+id+"Clip").value),compareCaps.clipContract,"Clip "+label);
    if(typeof clip.id!=="string"||!/^[_a-zA-Z][_a-zA-Z0-9]*$/.test(clip.id)||
       typeof clip.loop!=="boolean"||!Number.isInteger(clip.frameCount)||
       !Number.isInteger(clip.frameDurationMs))throw Error("Linha do tempo inválida em "+label);
    variants[label]={recipe,clip};
  }
  for(const key of ["id","loop","frameCount","frameDurationMs"])
    if(variants.before.clip[key]!==variants.after.clip[key])
      throw Error("As duas revisões devem ter a mesma linha do tempo: "+key);
  const size=num("compareSize"),[min,max]=compareCaps.sizeRange;
  if(size<min||size>max)throw Error("Resolução fora do intervalo anunciado.");
  const request={...variants,size};
  if(new TextEncoder().encode(JSON.stringify(request)).length>1024*1024)
    throw Error("Pedido excede o orçamento HTTP de 1 MiB.");
  return request;
}
for(const id of compareFields)$(id).addEventListener("input",()=>{
  compareClear();compareMessage("Parâmetros alterados; compare novamente.");
});
for(const side of ["Before","After"]){
  $("compareCopy"+side).addEventListener("click",()=>{
    if(compareBusy)return;
    compareClear();
    try{
      const recipe=volumeObject(JSON.parse($("volumeRecipe").value),"A7_VOLUMETRIC_V1","Receita");
      const clip=volumeClips.find(c=>c.id===$("volumeClip").value);
      if(!clip)throw Error("Selecione um movimento no estúdio.");
      $("compare"+side+"Recipe").value=JSON.stringify(recipe,null,2);
      $("compare"+side+"Clip").value=JSON.stringify(clip,null,2);
      compareMessage("Seleção copiada; compare quando as duas revisões estiverem prontas.");
    }catch(e){compareMessage(e.message);}
  });
  for(const kind of ["Recipe","Clip"]){
    const id="compare"+side+kind;
    $(id+"File").addEventListener("change",async()=>{
      const field=$(id+"File"),file=field.files[0];
      if(!file||compareBusy)return;
      compareClear();compareSetBusy(true);
      try{
        if(file.size>1024*1024)throw Error("Arquivo excede o orçamento HTTP de 1 MiB.");
        const raw=await file.text();
        volumeObject(JSON.parse(raw),kind==="Recipe"?"A7_VOLUMETRIC_V1":"A7_VOLUME_CLIP_V1",kind);
        $(id).value=raw;
        compareMessage("Arquivo carregado.");
      }catch(e){compareMessage("Falha ao carregar: "+e.message);}
      finally{field.value="";compareSetBusy(false);}
    });
  }
}
const compareMetricLabels={
  footSlip:"Deslizamento dos pés (malha)",footAnchorError:"Erro de âncora (malha)",
  footTargetError:"Erro de alvo do tornozelo (malha)",groundPenetration:"Penetração no chão (malha)",
  limbLengthError:"Erro de comprimento dos membros (malha)",vertexStep:"Deslocamento entre quadros (malha)",
  jointLimitError:"Limite articular (graus)",equipmentGap:"Separação de equipamento (malha)",
  velocityChange:"Variação de velocidade (malha/quadro)",loopStep:"Passagem do último ao primeiro quadro (malha)",
  loopEndpointError:"Erro de fechamento do ciclo (malha)"
};
const compareNumber=value=>typeof value==="number"&&Number.isFinite(value)?String(value):"Não medido";
function compareMetricValues(before,after,key){
  // The original diagnostic reports zero maxima for some unobserved cases.
  // Explicit evidence counters are honored; unknown coverage is not a pass.
  const observed=(v)=>{
    if(key==="footTargetError"&&!v.ankleTargetSamples)return null;
    if((key==="footSlip"||key==="footAnchorError")&&!v.fullSupportSamples)return null;
    return v.metrics[key];
  };
  return [observed(before),observed(after)];
}
function compareRow(label,a,b){
  const tr=document.createElement("tr"),th=document.createElement("th");
  th.scope="row";th.textContent=label;tr.append(th);
  const delta=typeof a==="number"&&Number.isFinite(a)&&typeof b==="number"&&Number.isFinite(b)?b-a:null;
  for(const value of [a,b,delta]){
    const td=document.createElement("td");td.textContent=compareNumber(value);tr.append(td);
  }
  $("compareMetrics").append(tr);
}
function compareValidateResult(result,request,contract){
  if(result.contract!==contract||result.status!=="review_required"||
     result.art_approved!==false||result.training_approved!==false||result.runtime_promotion!==false||
     result.clip_id!==request.before.clip.id||result.report?.frameSize!==request.size||
     result.report.artApproved!==false||result.report.runtimePromotion!==false)
    throw Error("Resposta de comparação incompatível.");
  const pair=result.report.clips?.[result.clip_id];
  if(!pair?.before?.metrics||!pair?.after?.metrics||
     !Array.isArray(pair.before.findings)||!Array.isArray(pair.after.findings)||
     typeof result.report.partMaterialTopologyPreserved!=="boolean"||
     !Number.isSafeInteger(result.report.budgetBytes)||result.report.budgetBytes<=0)
    throw Error("Relatório de comparação incompleto.");
  for(const variant of [pair.before,pair.after]){
    if(variant.sampleCount!==request.before.clip.frameCount||
       !Number.isSafeInteger(variant.fullSupportSamples)||variant.fullSupportSamples<0||
       !Number.isSafeInteger(variant.ankleTargetSamples)||variant.ankleTargetSamples<0)
      throw Error("Amostras de diagnóstico incompatíveis.");
    for(const key of Object.keys(compareMetricLabels)){
      const value=variant.metrics[key];
      if(value!==null&&(typeof value!=="number"||!Number.isFinite(value)))
        throw Error("Métrica inválida: "+key);
    }
    for(const key of ["rgbaBytes","rgb565Bytes","sampleCpuMs","exportCpuMs"])
      if(typeof variant[key]!=="number"||!Number.isFinite(variant[key])||variant[key]<0)
        throw Error("Métrica inválida: "+key);
    if(variant.rgbaWithinDefaultBudget!==(variant.rgbaBytes<=result.report.budgetBytes)||
       variant.withinDefaultBudget!==(variant.rgb565Bytes<=result.report.budgetBytes))
      throw Error("Indicador de orçamento inconsistente.");
  }
  for(const [key,media] of [["board","image/png"],["metrics","application/json"],["bundle","application/zip"]])
    volumeValidateArtifact(result[key],media);
  return pair;
}
function compareShow(result,pair){
  const {before,after}=pair;
  for(const [key,label] of Object.entries(compareMetricLabels))
    compareRow(label,...compareMetricValues(before,after,key));
  for(const [key,label] of [
    ["sampleCount","Quadros avaliados"],["fullSupportSamples","Observações de apoio completo"],
    ["ankleTargetSamples","Observações de alvo do tornozelo"],["rgbaBytes","PNG RGBA (bytes)"],
    ["rgb565Bytes","PNG RGB565 simulado (bytes)"],["sampleCpuMs","CPU de amostragem (ms)"],
    ["exportCpuMs","CPU de exportação (ms)"]
  ])compareRow(label,before[key],after[key]);
  compareRow("Ocorrências registradas",before.findings.length,after.findings.length);
  $("compareBoard").src="data:image/png;base64,"+result.board.base64;
  $("compareSummary").textContent=result.clip_id+" · "+result.report.frameSize+
    " px por quadro · identidade de peças/materiais/topologia: "+
    (result.report.partMaterialTopologyPreserved?"preservada":"alterada")+" · revisão necessária.";
  const budget=result.report.budgetBytes,flag=x=>x?"dentro":"acima";
  $("compareBudget").textContent="Orçamento de "+budget+" bytes por atlas: RGBA antes "+
    flag(before.rgbaWithinDefaultBudget)+", depois "+flag(after.rgbaWithinDefaultBudget)+
    "; RGB565 simulado antes "+flag(before.withinDefaultBudget)+", depois "+
    flag(after.withinDefaultBudget)+". Tempos de CPU são observacionais.";
  $("compareReport").textContent=JSON.stringify({report:result.report,input_sha256:result.input_sha256},null,2);
  compareData=result;
  $("compareResult").hidden=false;
  compareDownloads.forEach(id=>$(id).disabled=false);
}
$("compareForm").addEventListener("submit",async event=>{
  event.preventDefault();
  if(compareBusy||volumeBusy||!compareCaps)return;
  compareClear();
  try{
    const request=compareRequest();
    const contract=compareCaps.contract;
    compareSetBusy(true);
    compareMessage("Renderizando as duas revisões por CPU; sem progresso por quadro.");
    const result=await api("volume-animation-compare",request);
    const pair=compareValidateResult(result,request,contract);
    compareShow(result,pair);
    compareMessage("Comparação gerada; nenhuma versão aprovada automaticamente.");
  }catch(e){compareClear();compareMessage(e.message);}
  finally{compareSetBusy(false);}
});
for(const [id,key,suffix] of [
  ["compareDownloadBoard","board","-comparison.png"],
  ["compareDownloadMetrics","metrics","-metrics.json"],
  ["compareDownloadZip","bundle","-comparison.zip"]
]){
  $(id).addEventListener("click",()=>{
    try{
      if(!compareData)throw Error("Gere a comparação primeiro.");
      downloadBlob(volumeArtifactBlob(compareData[key]),compareData.clip_id+suffix);
    }catch(e){compareMessage(e.message);}
  });
}


// Foundation authoring: server validates geometry and renders the actual RGBA.
const foundationNames={point:"Ponto",segment:"Segmento",polyline:"Polilinha",
  quadratic:"Bézier quadrática",cubic:"Bézier cúbica",circle:"Círculo",
  ellipse:"Elipse",rectangle:"Retângulo",triangle:"Triângulo",regular_polygon:"Polígono regular"};
const foundationOpen=new Set(["point","segment","polyline","quadratic","cubic"]);
const foundationDefaults={
  point:{position:[.5,.5]},segment:{start:[.2,.3],end:[.8,.7]},
  polyline:{vertices:[[.2,.3],[.4,.6],[.7,.4]]},
  quadratic:{control_points:[[.2,.5],[.5,.2],[.8,.5]]},
  cubic:{control_points:[[.2,.5],[.3,.2],[.7,.8],[.8,.5]]},
  circle:{center:[.5,.5],radius:.2},ellipse:{center:[.5,.5],radii:[.3,.15],angle:0},
  rectangle:{origin:[.25,.25],width:.5,height:.5},
  triangle:{vertices:[[.2,.7],[.5,.2],[.8,.7]]},
  regular_polygon:{center:[.5,.5],radius:.2,angle:0,sides:6}
};
let foundationCaps=null,foundationBusy=false,foundationEpoch=0;
let foundationParts=[],foundationSelected=null,foundationResultData=null,foundationNextId=1;
const foundationMessage=s=>{$("foundationStatus").textContent=s;};
const foundationClone=v=>JSON.parse(JSON.stringify(v));
const foundationSelectedPart=()=>foundationParts.find(p=>p.id===foundationSelected);
function foundationClear(){
  foundationResultData=null;
  $("foundationResult").hidden=true;
  $("foundationImage").removeAttribute("src");
  $("foundationSummary").textContent="";
  $("foundationReceipt").textContent="";
  $("foundationDownloadPNG").disabled=true;
  $("foundationDownloadJSON").disabled=true;
  foundationExtrusionClear();
}
function foundationUpdate(){
  const active=!!foundationCaps&&!foundationBusy;
  const index=foundationParts.findIndex(p=>p.id===foundationSelected);
  $("foundationInputs").disabled=!active;
  $("foundationLayerFields").disabled=index<0;
  for(const id of ["foundationReplace","foundationDuplicate","foundationRemove"])
    $(id).disabled=index<0;
  $("foundationBack").disabled=index<=0;
  $("foundationFront").disabled=index<0||index>=foundationParts.length-1;
  $("foundationRender").disabled=!foundationParts.length;
  foundationTransformUpdate();
  foundationRegionUpdate();
  foundationBooleanUpdate();
  foundationExtrusionUpdate();
  foundationAssemblyUpdate();
}
function foundationConfigure(geometry,composition,extrusionPreview=null,assembly=null){
  foundationEpoch++;
  foundationClear();
  const families=geometry?.foundation?.families;
  foundationCaps=geometry?.schema==="A7_GEOMETRY_OPERATION_V1"&&
    composition?.schema==="A7_FOUNDATION_COMPOSITION_V1"&&
    composition.resultSchema==="A7_FOUNDATION_COMPOSITION_PREVIEW_V1"&&
    families&&Array.isArray(composition.families)&&Array.isArray(composition.sizeRange)&&
    Array.isArray(composition.supersamples)?{geometry,composition}:null;
  if(foundationCaps){
    const family=$("foundationFamily"),previous=family.value;
    const available=composition.families.filter(f=>Object.hasOwn(foundationDefaults,f)&&Object.hasOwn(families,f));
    options(family,available);
    for(const o of family.options)o.textContent=foundationNames[o.value];
    if(available.includes(previous))family.value=previous;
    const size=$("foundationSize");
    [size.min,size.max]=composition.sizeRange.map(String);
    const ss=$("foundationSS"),old=ss.value;
    options(ss,composition.supersamples.map(String));
    for(const o of ss.options)o.textContent=o.value+"x";
    ss.value=composition.supersamples.map(String).includes(old)?old:String(composition.defaultSupersample);
    foundationBuildParameters();
  }
  foundationTransformConfigure();
  foundationRegionConfigure();
  foundationBooleanConfigure();
  foundationExtrusionConfigure(extrusionPreview);
  foundationAssemblyConfigure(assembly);
  foundationUpdate();
  foundationMessage(foundationCaps?"Adicione uma forma ou importe uma composição.":"O servidor não anuncia a composição geométrica.");
}
function foundationInvalidate(message){
  foundationClear();
  foundationMessage(message||"Composição alterada; renderize novamente.");
}
function foundationNumber(input){
  if(!input.value.trim()||!input.checkValidity()||!Number.isFinite(Number(input.value)))
    throw Error("Valor inválido: "+(input.getAttribute("aria-label")||input.id));
  return Number(input.value);
}
function foundationParamInput(parent,label,path,value,limits={}){
  const l=document.createElement("label"),i=document.createElement("input");
  l.textContent=label;i.type="number";i.step=limits.integer?"1":"any";
  i.value=String(value);i.required=true;i.dataset.path=JSON.stringify(path);
  i.setAttribute("aria-label",label);
  if(limits.min!==undefined)i.min=String(limits.min);
  if(limits.max!==undefined)i.max=String(limits.max);
  l.append(i);parent.append(l);
}
function foundationBuildParameters(family=$("foundationFamily").value,container="foundationParameters"){
  const node=$(container);
  node.replaceChildren();
  if(!Object.hasOwn(foundationDefaults,family))return;
  const defaults=foundationClone(foundationDefaults[family]);
  const fields=document.createElement("div");fields.className="fields";
  const labels={position:"Posição",start:"Início",end:"Fim",vertices:"Vértice",
    control_points:"Controle",center:"Centro",radii:"Raio",origin:"Origem",
    radius:"Raio",angle:"Ângulo (rad)",width:"Largura",height:"Altura",sides:"Lados"};
  const render=values=>{
    fields.replaceChildren();
    for(const [key,value] of Object.entries(values)){
      const label=labels[key];
      if(Array.isArray(value)){
        if(Array.isArray(value[0])){
          value.forEach((p,n)=>p.forEach((v,i)=>foundationParamInput(fields,
            label+" "+(n+1)+" "+(i?"Y":"X"),[key,n,i],v,{min:.01,max:.99})));
        }else value.forEach((v,i)=>foundationParamInput(fields,label+" "+(i?"Y":"X"),[key,i],v,
            key==="radii"?{min:0,max:1}:{min:.01,max:.99}));
      }else foundationParamInput(fields,label,[key],value,key==="sides"?{min:5,max:10,integer:true}:
          key==="angle"?{}:{min:0,max:1});
    }
  };
  if(family==="polyline"){
    const l=document.createElement("label"),select=document.createElement("select");
    l.textContent="Número de vértices";options(select,["3","4","5","6"]);
    select.addEventListener("change",()=>{
      try{
        const previous=foundationReadParameters();
        const n=Number(select.value);
        previous.vertices=Array.from({length:n},(_,i)=>previous.vertices[i]||
          [.2+.6*i/(n-1),i%2?.6:.3]);
        render(previous);
      }catch(e){
        select.value=String(fields.querySelectorAll("input[data-path]").length/2);
        foundationMessage(e.message);
      }
    });
    l.append(select);node.append(l);
  }
  node.append(fields);render(defaults);
}
function foundationReadParameters(container="foundationParameters"){
  const values={};
  for(const i of $(container).querySelectorAll("input[data-path]")){
    const path=JSON.parse(i.dataset.path),key=path[0],n=foundationNumber(i);
    if(path.length===1)values[key]=n;
    else if(path.length===2){values[key]??=[];values[key][path[1]]=n;}
    else{values[key]??=[];values[key][path[1]]??=[];values[key][path[1]][path[2]]=n;}
  }
  return values;
}
function foundationNewId(){
  let id;do{id="layer-"+foundationNextId++;}while(foundationParts.some(p=>p.id===id));
  return id;
}
function foundationDefaultStyle(family){
  return foundationOpen.has(family)?{fill:null,stroke:[65,140,210,255],stroke_width:2}:
    {fill:[65,140,210,255],stroke:null,stroke_width:0};
}
function foundationLoadLayer(){
  const p=foundationSelectedPart();
  $("foundationProgram").textContent=p?JSON.stringify(p.shape_boolean?{program:p.program,shape_boolean:p.shape_boolean}:p.region?{program:p.program,region:p.region}:p.program,null,2):"";
  foundationTransformInspect();
  foundationRegionLoad();
  foundationBooleanLoad();
  foundationExtrusionLoad();
  if(!p){foundationUpdate();return;}
  $("foundationId").value=p.id;
  $("foundationX").value=String(p.offset[0]);$("foundationY").value=String(p.offset[1]);
  $("foundationOpacity").value=String(p.opacity);$("foundationVisible").checked=p.visible;
  for(const [key,prefix,fallback] of [["fill","foundationFill",[65,140,210,255]],
                                     ["stroke","foundationStroke",[32,43,55,255]]]){
    const rgba=p.style[key]||fallback;
    $(prefix+"On").checked=p.style[key]!==null;
    $(prefix).value="#"+rgba.slice(0,3).map(v=>v.toString(16).padStart(2,"0")).join("");
    $(prefix+"Alpha").value=String(rgba[3]);
  }
  $("foundationWidth").value=String(p.style.stroke_width||2);
  $("foundationFillOn").disabled=foundationOpen.has(p.family);
  foundationPaintControls();foundationUpdate();
}
function foundationPaintControls(){
  for(const prefix of ["foundationFill","foundationStroke"]){
    const on=$(prefix+"On").checked;
    $(prefix).disabled=!on;$(prefix+"Alpha").disabled=!on;
  }
  $("foundationWidth").disabled=!$("foundationStrokeOn").checked;
}
function foundationList(){
  const list=$("foundationLayers");
  options(list,foundationParts.map(p=>p.id));
  for(const option of list.options){
    const p=foundationParts.find(x=>x.id===option.value);
    option.textContent=p.id+" · "+foundationNames[p.family]+(p.shape_boolean?" · booleana "+p.shape_boolean.operation:"")+(p.region?" · região "+p.region.operation:"")+(p.visible?"":" · oculto");
  }
  if(!foundationSelectedPart())foundationSelected=foundationParts.at(-1)?.id??null;
  list.value=foundationSelected??"";foundationLoadLayer();
}
function foundationRecipe(){
  const size=foundationNumber($("foundationSize"));
  if(!Number.isInteger(size))throw Error("Canvas deve ter tamanho inteiro.");
  return {schema:foundationCaps.composition.schema,size,supersample:Number($("foundationSS").value),
          layers:foundationClone(foundationParts)};
}
async function foundationCall(fn){
  if(foundationBusy||!foundationCaps)return;
  foundationBusy=true;foundationUpdate();
  const epoch=foundationEpoch;
  try{await fn(()=>{if(epoch!==foundationEpoch)throw Error("Conexão alterada; repita a operação.");});}
  catch(e){if(epoch===foundationEpoch)foundationMessage(e.message);}
  finally{foundationBusy=false;foundationUpdate();}
}
async function foundationCreate(replaceSelected){
  return foundationCall(async check=>{
    const current=foundationSelectedPart(),family=$("foundationFamily").value;
    if(replaceSelected&&!current)throw Error("Selecione uma camada.");
    if(replaceSelected&&current.shape_boolean)throw Error("Remova a booleana antes de trocar a geometria base.");
    if(replaceSelected&&current.region)throw Error("Remova a região no editor antes de substituir a geometria base.");
    const parameters=foundationReadParameters();
    foundationMessage("Calculando geometria...");
    const result=await api("geometry-operation",{schema:foundationCaps.geometry.schema,
      kernel:"foundation",source:{family,parameters}});
    check();
    if(result.schema!==foundationCaps.geometry.schema||result.kernel!=="foundation"||
       result.art_approved!==false||result.training_approved!==false||
       result.result?.family!==family||result.result.program?.schema!==foundationCaps.geometry.foundation.program)
      throw Error("Resposta geométrica incompatível.");
    const program=result.result.program;
    if(replaceSelected){
      current.program=program;
      if(foundationOpen.has(current.family)!==foundationOpen.has(family))
        current.style=foundationDefaultStyle(family);
      current.family=family;
    }else{
      const part={id:foundationNewId(),family,program,style:foundationDefaultStyle(family),
        offset:[0,0],opacity:1,visible:true};
      foundationParts.push(part);foundationSelected=part.id;
    }
    foundationInvalidate("Geometria aplicada; renderize a composição.");
    foundationList();
  });
}
function foundationRGBA(prefix){
  if(!$(prefix+"On").checked)return null;
  const hex=$(prefix).value;
  return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).concat(foundationNumber($(prefix+"Alpha")));
}
function foundationApply(){
  const p=foundationSelectedPart();
  if(!p)return;
  const id=$("foundationId").value;
  if(!/^[A-Za-z0-9_-]{1,64}$/.test(id)||foundationParts.some(x=>x!==p&&x.id===id))
    throw Error("ID inválido ou repetido.");
  const fill=foundationRGBA("foundationFill"),stroke=foundationRGBA("foundationStroke");
  if((!fill&&!stroke)||(foundationOpen.has(p.family)&&(fill||!stroke)))throw Error("Pintura incompatível com a forma.");
  const width=stroke?foundationNumber($("foundationWidth")):0;
  if(width>foundationNumber($("foundationSize")))throw Error("Traço maior que o canvas.");
  const next={...p,id,offset:[foundationNumber($("foundationX")),foundationNumber($("foundationY"))],
    opacity:foundationNumber($("foundationOpacity")),visible:$("foundationVisible").checked,
    style:{fill,stroke,stroke_width:width}};
  foundationParts[foundationParts.indexOf(p)]=next;foundationSelected=id;
  foundationInvalidate();foundationList();
}
function foundationEdit(action){
  if(foundationBusy||!foundationCaps)return;
  const i=foundationParts.findIndex(p=>p.id===foundationSelected);
  if(i<0)return;
  if(action==="duplicate"){
    const p=foundationClone(foundationParts[i]);p.id=foundationNewId();
    foundationParts.splice(i+1,0,p);foundationSelected=p.id;
  }else if(action==="remove"){
    foundationParts.splice(i,1);foundationSelected=foundationParts[Math.min(i,foundationParts.length-1)]?.id??null;
  }else{
    const j=i+(action==="front"?1:-1);
    if(j<0||j>=foundationParts.length)return;
    [foundationParts[i],foundationParts[j]]=[foundationParts[j],foundationParts[i]];
  }
  foundationInvalidate();foundationList();
}
function foundationStable(x){
  if(Array.isArray(x))return x.map(foundationStable);
  if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,foundationStable(x[k])]));
  return x;
}
function foundationValidateReceipt(result,recipe){
  const p=result.image;
  if(result.schema!==foundationCaps.composition.resultSchema||result.status!=="review_required"||
     result.art_approved!==false||result.training_approved!==false||result.runtime_promotion!==false||
     JSON.stringify(foundationStable(result.recipe))!==JSON.stringify(foundationStable(recipe))||
     !/^[a-f0-9]{64}$/.test(result.recipe_sha256||"")||
     !p||p.media_type!=="image/png"||!Number.isSafeInteger(p.bytes)||p.bytes<=0||
     typeof p.png_base64!=="string"||p.png_base64.length!==4*Math.ceil(p.bytes/3)||
     !/^[a-f0-9]{64}$/.test(p.sha256||""))
    throw Error("Resposta de renderização incompatível.");
}
async function foundationRender(importing=false){
  return foundationCall(async check=>{
    const recipe=importing?JSON.parse($("foundationImportText").value):foundationRecipe();
    if(new TextEncoder().encode(JSON.stringify(recipe)).length>1024*1024)
      throw Error("Composição excede o orçamento HTTP de 1 MiB.");
    foundationClear();foundationMessage("Renderizando por CPU...");
    const result=await api("foundation-composition-preview",recipe);
    check();foundationValidateReceipt(result,recipe);
    if(importing){
      foundationParts=foundationClone(result.recipe.layers);
      $("foundationSize").value=String(result.recipe.size);
      $("foundationSS").value=String(result.recipe.supersample);
      foundationSelected=foundationParts.at(-1)?.id??null;foundationList();
    }
    foundationResultData=result;
    $("foundationImage").src="data:image/png;base64,"+result.image.png_base64;
    $("foundationSummary").textContent=result.recipe.size+" × "+result.recipe.size+" px · "+
      result.recipe.layers.length+" camadas · "+result.image.bytes+" bytes · "+
      (result.alpha_bbox?"revisão necessária":"imagem inteiramente transparente");
    $("foundationReceipt").textContent=JSON.stringify(result.recipe,null,2);
    $("foundationResult").hidden=false;
    $("foundationDownloadPNG").disabled=false;$("foundationDownloadJSON").disabled=false;
    foundationMessage("Prévia das camadas aplicadas. Nenhuma aprovação automática.");
  });
}
$("token").addEventListener("input",()=>foundationConfigure(null,null));
$("foundationFamily").addEventListener("change",foundationBuildParameters);
$("foundationLayers").addEventListener("change",()=>{
  foundationSelected=$("foundationLayers").value;foundationLoadLayer();
});
for(const id of ["foundationSize","foundationSS"])
  $(id).addEventListener("input",()=>foundationInvalidate());
for(const id of ["foundationFillOn","foundationStrokeOn"])
  $(id).addEventListener("change",foundationPaintControls);
$("foundationAdd").addEventListener("click",()=>foundationCreate(false));
$("foundationReplace").addEventListener("click",()=>foundationCreate(true));
$("foundationApply").addEventListener("click",()=>{
  try{if(!foundationBusy&&foundationCaps)foundationApply();}catch(e){foundationMessage(e.message);}
});
for(const [id,action] of [["foundationBack","back"],["foundationFront","front"],
                         ["foundationDuplicate","duplicate"],["foundationRemove","remove"]])
  $(id).addEventListener("click",()=>foundationEdit(action));
$("foundationRender").addEventListener("click",()=>foundationRender());
$("foundationImport").addEventListener("click",()=>foundationRender(true));
$("foundationImportFile").addEventListener("change",()=>foundationCall(async check=>{
  const field=$("foundationImportFile"),file=field.files[0];
  try{
    if(!file)return;
    if(file.size>1024*1024)throw Error("Arquivo excede o orçamento HTTP de 1 MiB.");
    const raw=await file.text();check();JSON.parse(raw);
    $("foundationImportText").value=raw;
    foundationMessage("Arquivo carregado; valide para substituir a composição.");
  }finally{field.value="";}
}));
$("foundationDownloadPNG").addEventListener("click",()=>{
  try{
    const result=foundationResultData;if(!result)return;
    const p=result.image,blob=volumeArtifactBlob({...p,base64:p.png_base64});
    downloadBlob(blob,"geometry-"+result.recipe_sha256.slice(0,12)+".png");
  }catch(e){foundationMessage(e.message);}
});
$("foundationDownloadJSON").addEventListener("click",()=>{
  const result=foundationResultData;
  if(result)downloadBlob(jsonBlob(result.recipe),"geometry-"+result.recipe_sha256.slice(0,12)+".json");
});


// Affine operations are calculated by the server's Lot 002 kernel.
const foundationIdentity=[1,0,0,1,0,0];
const foundationTransformSpecs={
  translate:{label:"Translação",params:{offset:[.1,0]}},
  rotate:{label:"Rotação",params:{angle:Math.PI/4,pivot:[.5,.5]}},
  uniform_scale:{label:"Escala uniforme",params:{scale:1.25,pivot:[.5,.5]}},
  anisotropic_scale:{label:"Escala por eixo",params:{scale:[1.25,.75],pivot:[.5,.5]}},
  reflect:{label:"Reflexão por eixo",params:{axis_angle:Math.PI/2,pivot:[.5,.5]}},
  shear:{label:"Cisalhamento horizontal",params:{shear_x:.3,pivot:[.5,.5]}},
  compose:{label:"Compor duas matrizes",params:{first:[1,0,0,1,0,0],second:[1,0,0,1,0,0]}},
  inverse:{label:"Aplicar inversa de uma matriz",params:{matrix:[1,0,0,1,0,0]}}
};
let foundationTransformCaps=null;
function foundationTransformMatrixValid(value,config){
  return Array.isArray(value)&&value.length===6&&value.every(v=>typeof v==="number"&&
    Number.isFinite(v)&&v>=config.coefficientRange[0]&&v<=config.coefficientRange[1])&&
    Math.abs(value[0]*value[3]-value[1]*value[2])>config.minAbsDeterminantExclusive;
}
function foundationTransformConfigure(){
  const geo=foundationCaps?.geometry?.layer_transform,comp=foundationCaps?.composition;
  foundationTransformCaps=null;
  const select=$("foundationTransformOp"),previous=select.value;
  if(geo&&comp?.optionalLayerFields?.includes("transform")&&
     geo.matrixOrder==="a,b,c,d,e,f"&&geo.compositionOrder==="operation_after_current"&&
     geo.offsetOrder==="after_matrix"&&geo.angleUnit==="radians"&&
     Array.isArray(geo.coefficientRange)&&geo.coefficientRange.length===2&&
     geo.coefficientRange.every(Number.isFinite)&&
     Number.isFinite(geo.minAbsDeterminantExclusive)&&geo.minAbsDeterminantExclusive>=0&&
     JSON.stringify(geo.identity)===JSON.stringify(foundationIdentity)&&
     foundationTransformMatrixValid(geo.identity,geo)&&
     JSON.stringify(foundationStable(geo))===JSON.stringify(foundationStable(comp.transform))){
    const operations=Object.keys(foundationTransformSpecs).filter(op=>{
      const declared=geo.operations?.[op];
      return Array.isArray(declared)&&
        JSON.stringify([...declared].sort())===JSON.stringify(Object.keys(foundationTransformSpecs[op].params).sort());
    });
    if(operations.length){
      foundationTransformCaps=geo;
      options(select,operations);
      for(const option of select.options)option.textContent=foundationTransformSpecs[option.value].label;
      if(operations.includes(previous))select.value=previous;
    }
  }
  if(!foundationTransformCaps)options(select,[]);
  foundationTransformBuild();
  foundationTransformInspect();
}
function foundationTransformUpdate(){
  const part=foundationSelectedPart(),active=!!foundationCaps&&!foundationBusy&&!!part&&!!foundationTransformCaps;
  $("foundationTransformFields").disabled=!active;
  $("foundationTransformApply").disabled=!active||!$("foundationTransformOp").value;
  $("foundationTransformReset").disabled=!active||!Object.hasOwn(part,"transform");
}
function foundationTransformBuild(){
  const node=$("foundationTransformParams"),op=$("foundationTransformOp").value;
  node.replaceChildren();
  if(!foundationTransformCaps||!Object.hasOwn(foundationTransformSpecs,op))return;
  const specs=foundationTransformSpecs[op].params;
  const labels={offset:"Translação",angle:"Ângulo (rad)",pivot:"Pivô",scale:"Escala",
    axis_angle:"Ângulo do eixo (rad)",shear_x:"Fator horizontal",
    first:"Primeira matriz",second:"Segunda matriz",matrix:"Matriz a inverter"};
  for(const [key,value] of Object.entries(specs)){
    const label=labels[key];
    if(Array.isArray(value)){
      const names=value.length===6?["a","b","c","d","e","f"]:["X","Y"];
      value.forEach((v,i)=>foundationParamInput(node,label+" "+names[i],[key,i],v));
    }else foundationParamInput(node,label,[key],value);
  }
  const explanations={
    reflect:"Ângulo 0 reflete em torno do eixo horizontal; π/2, em torno do vertical.",
    compose:"Calcula a segunda matriz após a primeira e aplica o resultado após a matriz atual.",
    inverse:"Calcula a inversa da matriz informada e aplica após a matriz atual. Para zerar todas as transformações, use Restaurar.",
    shear:"Desloca X proporcionalmente à distância vertical ao pivô."
  };
  $("foundationTransformHelp").textContent=explanations[op]||
    "A operação usa a matriz já aplicada à camada. Os valores são um rascunho até aplicar.";
}
function foundationTransformInspect(){
  const part=foundationSelectedPart();
  $("foundationTransformMatrix").textContent=part?JSON.stringify(part.transform??foundationIdentity,null,2):"";
  if(!part){
    $("foundationTransformInfo").textContent="Nenhuma camada selecionada.";
    return;
  }
  const matrix=part.transform??foundationIdentity;
  const det=matrix[0]*matrix[3]-matrix[1]*matrix[2];
  $("foundationTransformInfo").textContent="Camada "+part.id+" · determinante "+String(det)+
    (det<0?" · orientação invertida":" · orientação preservada")+
    (foundationTransformCaps?"":" · servidor sem controles de transformação compatíveis");
}
async function foundationTransformApply(){
  if(!foundationTransformCaps)return;
  return foundationCall(async check=>{
    const part=foundationSelectedPart(),operation=$("foundationTransformOp").value;
    if(!part||!Object.hasOwn(foundationTransformCaps.operations,operation))
      throw Error("Selecione uma camada e uma operação.");
    const config=foundationTransformCaps;
    const current=foundationClone(part.transform??foundationIdentity);
    if(!foundationTransformMatrixValid(current,config))throw Error("Matriz atual inválida.");
    const parameters=foundationReadParameters("foundationTransformParams");
    foundationMessage("Calculando transformação...");
    const response=await api("geometry-operation",{schema:foundationCaps.geometry.schema,
      kernel:"layer_transform",source:{operation,parameters,current}});
    check();
    const result=response.result;
    if(response.schema!==foundationCaps.geometry.schema||response.kernel!=="layer_transform"||
       response.art_approved!==false||response.training_approved!==false||
       !result||!foundationTransformMatrixValid(result.matrix,config)||
       !foundationTransformMatrixValid(result.operation_matrix,config)||
       !Number.isFinite(result.determinant))
      throw Error("Resposta de transformação incompatível.");
    // Validate before changing the selected layer; retain unsubmitted style drafts.
    const [a,b,c,d]=result.matrix,det=a*d-b*c;
    if(Math.abs(det-result.determinant)>1e-9*Math.max(1,Math.abs(det),Math.abs(result.determinant)))
      throw Error("Determinante incompatível.");
    if(part!==foundationSelectedPart())throw Error("Seleção alterada.");
    part.transform=foundationClone(result.matrix);
    foundationInvalidate("Transformação aplicada à camada; renderize novamente.");
    foundationTransformInspect();
  });
}
$("foundationTransformOp").addEventListener("change",()=>{
  foundationTransformBuild();foundationTransformUpdate();
});
$("foundationTransformApply").addEventListener("click",foundationTransformApply);
$("foundationTransformReset").addEventListener("click",()=>{
  const part=foundationSelectedPart();
  if(foundationBusy||!foundationCaps||!foundationTransformCaps||!part)return;
  delete part.transform;
  foundationInvalidate("Matriz restaurada; deslocamento e programa preservados.");
  foundationTransformInspect();foundationTransformUpdate();
});


// Exact rectangle operations: preview the mathematical result on the server.
const foundationRegionLabels={union:"União A ∪ B",intersection:"Interseção A ∩ B",
  difference:"Diferença A − B",xor:"Diferença simétrica (XOR)"};
const foundationRegionInputs=["foundationRegionX","foundationRegionY","foundationRegionXX","foundationRegionYY"];
let foundationRegionCaps=null;
function foundationRegionConfigure(){
  const geo=foundationCaps?.geometry?.layer_region,comp=foundationCaps?.composition;
  foundationRegionCaps=null;
  if(geo&&comp?.optionalLayerFields?.includes("region")&&
     geo.grid===1000&&geo.baseFamily==="rectangle"&&geo.space==="before_transform_and_offset"&&
     geo.representation==="exact_rectangular_partition"&&geo.emptyAllowed===true&&
     Array.isArray(geo.operations)&&JSON.stringify(foundationStable(geo))===JSON.stringify(foundationStable(comp.region))){
    const operations=geo.operations.filter(op=>Object.hasOwn(foundationRegionLabels,op));
    if(operations.length)foundationRegionCaps=geo;
    options($("foundationRegionOp"),operations);
    for(const o of $("foundationRegionOp").options)o.textContent=foundationRegionLabels[o.value];
  }else options($("foundationRegionOp"),[]);
  foundationRegionLoad();
}
function foundationRegionUpdate(){
  const p=foundationSelectedPart(),active=!!foundationRegionCaps&&!foundationBusy&&p?.family==="rectangle"&&!p.shape_boolean;
  $("foundationRegionFields").disabled=!active;
  $("foundationRegionApply").disabled=!active||!$("foundationRegionOp").value;
  $("foundationRegionReset").disabled=!active||!p.region;
  if(p?.region||p?.shape_boolean)$("foundationReplace").disabled=true;
}
function foundationRegionLoad(){
  const p=foundationSelectedPart(),rect=p?.family==="rectangle";
  $("foundationRegionBase").textContent="";
  $("foundationRegionInfo").textContent="";
  $("foundationRegionHelp").textContent=!foundationRegionCaps?"Servidor sem suporte à edição de regiões.":
    !rect?"Selecione uma camada retangular.":"A região é aplicada sem modificar o programa original.";
  if(!rect)return;
  const [x,y,w,h]=p.program.commands[0].args;
  const scaled=[x,y,x+w,y+h].map(v=>v*1000);
  const aligned=scaled.every(v=>Math.abs(v-Math.round(v))<=1e-9);
  $("foundationRegionBase").textContent=aligned?"A · ["+scaled.map(Math.round).join(", ")+"]":
    "A não está alinhado à grade de 1/1000. Ajuste a geometria base; não haverá arredondamento automático.";
  const operations=Array.from($("foundationRegionOp").options,o=>o.value);
  $("foundationRegionOp").value=operations.includes(p.region?.operation)?p.region.operation:
    operations.includes("difference")?"difference":operations[0]??"";
  const b=p.region?.b_rect_grid??[400,400,600,600];
  foundationRegionInputs.forEach((id,i)=>$(id).value=String(b[i]));
  if(p.region)$("foundationRegionInfo").textContent="Região aplicada: "+foundationRegionLabels[p.region.operation]+".";
}
function foundationRegionRefresh(p){
  $("foundationProgram").textContent=JSON.stringify(p.region?{program:p.program,region:p.region}:p.program,null,2);
  const option=Array.from($("foundationLayers").options).find(o=>o.value===p.id);
  if(option)option.textContent=p.id+" · "+foundationNames[p.family]+
    (p.region?" · região "+p.region.operation:"")+(p.visible?"":" · oculto");
  foundationUpdate();
}
async function foundationRegionApply(){
  if(!foundationRegionCaps)return;
  return foundationCall(async check=>{
    const p=foundationSelectedPart(),operation=$("foundationRegionOp").value;
    if(p?.family!=="rectangle"||p.shape_boolean||!foundationRegionCaps.operations.includes(operation))
      throw Error("Selecione uma camada retangular e uma operação.");
    const b=foundationRegionInputs.map(id=>foundationNumber($(id)));
    if(b.some(v=>!Number.isInteger(v)||v<0||v>1000)||b[0]>=b[2]||b[1]>=b[3])
      throw Error("B precisa ter limites inteiros e área positiva.");
    const region={operation,b_rect_grid:b};
    foundationMessage("Calculando região exata...");
    const response=await api("geometry-operation",{schema:foundationCaps.geometry.schema,
      kernel:"layer_region",source:{program:p.program,region}});
    check();
    const result=response.result;
    if(response.schema!==foundationCaps.geometry.schema||response.kernel!=="layer_region"||
       response.art_approved!==false||response.training_approved!==false||
       !result||JSON.stringify(foundationStable(result.region))!==JSON.stringify(foundationStable(region))||
       !Array.isArray(result.cells_grid)||!Number.isSafeInteger(result.area_grid2)||
       result.area_grid2<0||result.area_grid2>1000000||
       !/^[a-f0-9]{64}$/.test(result.program_sha256||""))
      throw Error("Resposta de região incompatível.");
    if(p!==foundationSelectedPart())throw Error("Seleção alterada.");
    p.region=foundationClone(region);
    foundationBooleanLoad();
    foundationInvalidate("Região aplicada; renderize a composição.");
    foundationRegionRefresh(p);
    $("foundationRegionInfo").textContent=result.cells_grid.length+" células · "+
      result.area_grid2+" unidades de área na grade"+
      (result.area_grid2===0?" · resultado vazio":"");
  });
}
$("foundationRegionOp").addEventListener("change",foundationRegionUpdate);
$("foundationRegionApply").addEventListener("click",foundationRegionApply);
$("foundationRegionReset").addEventListener("click",()=>{
  const p=foundationSelectedPart();
  if(foundationBusy||!foundationCaps||!foundationRegionCaps||p?.family!=="rectangle"||!p.region)return;
  delete p.region;
  foundationInvalidate("Região removida; programa original preservado.");
  foundationRegionLoad();
  foundationBooleanLoad();
  foundationRegionRefresh(p);
});


// Closed shape booleans: author operand B, then validate both programs server-side.
let foundationBooleanCaps=null;
function foundationBooleanConfigure(){
  const geo=foundationCaps?.geometry?.layer_shape_boolean,comp=foundationCaps?.composition;
  foundationBooleanCaps=null;
  const op=$("foundationBooleanOp"),fam=$("foundationBooleanFamily");
  options(op,[]);options(fam,[]);
  if(geo&&comp?.optionalLayerFields?.includes("shape_boolean")&&
     geo.space==="before_transform_and_offset"&&geo.exactVector===false&&
     geo.emptyAllowed===true&&geo.representation==="analytic_membership_on_supersampled_grid"&&
     Array.isArray(geo.operations)&&Array.isArray(geo.families)&&
     JSON.stringify(foundationStable(geo))===JSON.stringify(foundationStable(comp.shape_boolean))){
    const ops=geo.operations.filter(x=>Object.hasOwn(foundationRegionLabels,x));
    const families=geo.families.filter(x=>Object.hasOwn(foundationDefaults,x)&&
      !foundationOpen.has(x)&&Object.hasOwn(foundationCaps.geometry.foundation.families,x));
    if(ops.length&&families.length){
      foundationBooleanCaps={operations:ops,families};
      options(op,ops);options(fam,families);
      for(const o of op.options)o.textContent=foundationRegionLabels[o.value];
      for(const o of fam.options)o.textContent=foundationNames[o.value];
    }
  }
  foundationBooleanLoad();
}
function foundationBooleanLoad(){
  const p=foundationSelectedPart(),spec=p?.shape_boolean,cap=foundationBooleanCaps;
  const source=$("foundationBooleanSource"),op=$("foundationBooleanOp"),family=$("foundationBooleanFamily");
  options(source,spec?["saved","new"]:["new"]);
  for(const o of source.options)o.textContent=o.value==="saved"?"Reutilizar B aplicado":"Construir novo B";
  source.value=spec?"saved":"new";
  if(cap){
    op.value=cap.operations.includes(spec?.operation)?spec.operation:
      cap.operations.includes("difference")?"difference":cap.operations[0];
    family.value=cap.families.includes(spec?.operand?.family)?spec.operand.family:
      cap.families.includes("circle")?"circle":cap.families[0];
  }
  foundationBuildParameters(family.value,"foundationBooleanParams");
  $("foundationBooleanInfo").textContent=spec?
    "Aplicada: "+foundationRegionLabels[spec.operation]+" · B: "+foundationNames[spec.operand.family]:"";
  $("foundationBooleanHelp").textContent=!cap?"Servidor sem suporte a esta edição.":
    p?.region?"Remova primeiro a região retangular exata.":
    !cap.families.includes(p?.family)?"Selecione uma camada de forma fechada.":
    "A: "+p.id+" · "+foundationNames[p.family]+". O programa original é preservado.";
  foundationBooleanUpdate();
}
function foundationBooleanUpdate(){
  const p=foundationSelectedPart(),cap=foundationBooleanCaps;
  const active=!!cap&&!foundationBusy&&!!p&&!p.region&&cap.families.includes(p.family);
  const useSaved=$("foundationBooleanSource").value==="saved";
  $("foundationBooleanFields").disabled=!active;
  $("foundationBooleanNew").hidden=useSaved;
  $("foundationBooleanApply").disabled=!active||!$("foundationBooleanOp").value||
    (useSaved?!p?.shape_boolean:!$("foundationBooleanFamily").value);
  $("foundationBooleanReset").disabled=!active||!p?.shape_boolean;
  if(p?.shape_boolean)$("foundationReplace").disabled=true;
}
function foundationBooleanRefresh(p){
  $("foundationProgram").textContent=JSON.stringify(p.shape_boolean?
    {program:p.program,shape_boolean:p.shape_boolean}:p.program,null,2);
  const option=Array.from($("foundationLayers").options).find(o=>o.value===p.id);
  if(option)option.textContent=p.id+" · "+foundationNames[p.family]+
    (p.shape_boolean?" · booleana "+p.shape_boolean.operation:"")+(p.visible?"":" · oculto");
  foundationRegionLoad();
  foundationBooleanLoad();
  foundationUpdate();
}
async function foundationBooleanApply(){
  if(!foundationBooleanCaps)return;
  return foundationCall(async check=>{
    const p=foundationSelectedPart(),cap=foundationBooleanCaps;
    const operation=$("foundationBooleanOp").value;
    if(!p||p.region||!cap.families.includes(p.family)||!cap.operations.includes(operation))
      throw Error("Selecione uma camada fechada sem região conflitante.");
    let operand;
    if($("foundationBooleanSource").value==="saved"){
      if(!p.shape_boolean)throw Error("Não há operando B aplicado.");
      operand=foundationClone(p.shape_boolean.operand);
    }else{
      const family=$("foundationBooleanFamily").value;
      if(!cap.families.includes(family))throw Error("Família de B inválida.");
      const parameters=foundationReadParameters("foundationBooleanParams");
      foundationMessage("Calculando geometria de B...");
      const response=await api("geometry-operation",{schema:foundationCaps.geometry.schema,
        kernel:"foundation",source:{family,parameters}});
      check();
      if(response.schema!==foundationCaps.geometry.schema||response.kernel!=="foundation"||
         response.art_approved!==false||response.training_approved!==false||
         response.result?.family!==family||response.result.program?.schema!==foundationCaps.geometry.foundation.program)
        throw Error("Resposta geométrica incompatível.");
      operand={family,program:response.result.program};
    }
    const spec={operation,operand};
    foundationMessage("Validando os operandos...");
    const response=await api("geometry-operation",{schema:foundationCaps.geometry.schema,
      kernel:"layer_shape_boolean",source:{family:p.family,program:p.program,shape_boolean:spec}});
    check();
    const result=response.result;
    if(response.schema!==foundationCaps.geometry.schema||response.kernel!=="layer_shape_boolean"||
       response.art_approved!==false||response.training_approved!==false||
       !result||JSON.stringify(foundationStable(result.shape_boolean))!==JSON.stringify(foundationStable(spec))||
       result.representation!=="analytic_membership_on_supersampled_grid"||
       !/^[a-f0-9]{64}$/.test(result.program_sha256||"")||!/^[a-f0-9]{64}$/.test(result.operand_sha256||""))
      throw Error("Resposta booleana incompatível.");
    if(p!==foundationSelectedPart())throw Error("Seleção alterada.");
    p.shape_boolean=foundationClone(spec);
    foundationInvalidate("Booleana validada; renderize para avaliar a cobertura.");
    foundationBooleanRefresh(p);
  });
}
$("foundationBooleanFamily").addEventListener("change",()=>
  foundationBuildParameters($("foundationBooleanFamily").value,"foundationBooleanParams"));
$("foundationBooleanSource").addEventListener("change",foundationBooleanUpdate);
$("foundationBooleanOp").addEventListener("change",foundationBooleanUpdate);
$("foundationBooleanApply").addEventListener("click",foundationBooleanApply);
$("foundationBooleanReset").addEventListener("click",()=>{
  const p=foundationSelectedPart();
  if(foundationBusy||!foundationBooleanCaps||!p?.shape_boolean||p.region)return;
  delete p.shape_boolean;
  foundationInvalidate("Booleana removida; programa original preservado.");
  foundationBooleanRefresh(p);
});


// Native volume preview is independent of the 2D composition result.
const foundationExtrusionOrder=["south","east","north","west"];
const foundationExtrusionControlIds=["foundationExtrusionDepth","foundationExtrusionBevel","foundationExtrusionBevelSegments","foundationExtrusionSmoothNormals","foundationExtrusionSegments","foundationExtrusionColor",
  "foundationExtrusionElevation","foundationExtrusionSpan","foundationExtrusionTX","foundationExtrusionTY",
  "foundationExtrusionTZ","foundationExtrusionSize","foundationExtrusionSS","foundationExtrusionMeshResolution"];
let foundationExtrusionCaps=null,foundationExtrusionData=null;
function foundationExtrusionClear(){
  foundationExtrusionData=null;
  $("foundationExtrusionResult").hidden=true;
  $("foundationExtrusionImage").removeAttribute("src");
  $("foundationExtrusionSummary").textContent="";
  for(const id of ["foundationExtrusionPNG","foundationExtrusionJSON","foundationExtrusionReplay"])$(id).disabled=true;
}
function foundationExtrusionConfigure(preview){
  const geo=foundationCaps?.geometry?.foundation_extrusion;
  foundationExtrusionCaps=null;
  if(geo?.contract==="A7_FOUNDATION_EXTRUSION_V1"&&geo.recipeContract==="A7_VOLUMETRIC_V1"&&
     geo.supportsBooleanRegions===false&&Array.isArray(geo.families)&&
     preview?.contract==="A7_FOUNDATION_EXTRUSION_PREVIEW_V1"&&preview.sourceContract===geo.contract&&
     preview.recipeContract===geo.recipeContract&&preview.atlasColumns===2&&preview.atlasRows===2&&
     JSON.stringify(preview.directions)===JSON.stringify(foundationExtrusionOrder)&&
     Array.isArray(preview.sizeRange)&&Array.isArray(preview.supersamples)&&
     Number.isSafeInteger(preview.maxRasterEdge)){
    foundationExtrusionCaps={geo,preview};
    const size=$("foundationExtrusionSize"),ss=$("foundationExtrusionSS"),previous=ss.value;
    [size.min,size.max]=preview.sizeRange.map(String);
    options(ss,preview.supersamples.map(String));
    for(const o of ss.options)o.textContent=o.value+"x";
    ss.value=preview.supersamples.map(String).includes(previous)?previous:String(preview.supersamples[0]);
  }
  const mesh=$("foundationExtrusionMeshResolution"),previous=mesh.value;
  const resolutions=foundationExtrusionMeshResolutions(foundationExtrusionCaps);
  options(mesh,resolutions.map(String));
  for(const o of mesh.options)o.textContent=o.value+" × "+o.value;
  if(resolutions.length)mesh.value=resolutions.map(String).includes(previous)?previous:
    String(resolutions.includes(32)?32:resolutions[0]);
  foundationExtrusionLoad();
}
function foundationExtrusionLoad(){
  foundationExtrusionClear();
  const p=foundationSelectedPart(),rgba=p?.style?.fill;
  if(rgba)$("foundationExtrusionColor").value="#"+rgba.slice(0,3).map(v=>v.toString(16).padStart(2,"0")).join("");
  foundationExtrusionUpdate();
}
function foundationExtrusionSupportsRegion(cap){
  return cap?.geo?.supportsExactRectangularRegions===true&&
    Array.isArray(cap.geo.optionalSourceFields)&&cap.geo.optionalSourceFields.includes("region");
}
function foundationExtrusionMeshResolutions(cap){
  const geo=cap?.geo;
  if(geo?.supportsSampledShapeBooleans!==true||
     !Array.isArray(geo.optionalSourceFields)||
     !["shape_boolean","mesh_resolution"].every(k=>geo.optionalSourceFields.includes(k))||
     !Array.isArray(geo.booleanMeshResolutions))return [];
  return [...new Set(geo.booleanMeshResolutions.filter(n=>[16,32,64,128].includes(n)))].sort((a,b)=>a-b);
}
function foundationExtrusionEligible(p,cap){
  if(!cap||!p||!cap.geo.families.includes(p.family)||p.region&&p.shape_boolean)return false;
  if(p.shape_boolean)return foundationExtrusionMeshResolutions(cap).length>0&&
    cap.geo.families.includes(p.shape_boolean.operand?.family)&&
    Object.hasOwn(foundationRegionLabels,p.shape_boolean.operation);
  return !p.region||(p.family==="rectangle"&&foundationExtrusionSupportsRegion(cap));
}
function foundationBevelSupported(cap){
  const geo=cap?.geo,b=geo?.bevel;
  return geo?.optionalSourceFields?.includes("bevel")===true&&
    b?.mode==="convex_equal_width_chamfer"&&b.widthUnits==="world"&&b.positive===true&&
    b.lessThanHalfThickness===true&&b.supportsRegions===false&&b.maxTriangles===1020;
}
function foundationRoundedBevelSupported(cap){
  const b=cap?.geo?.roundedBevel;
  return foundationBevelSupported(cap)&&cap.geo.optionalSourceFields.includes("bevel_segments")&&
    b?.mode==="convex_circular_profile"&&Array.isArray(b.segmentsRange)&&
    b.segmentsRange.length===2&&b.segmentsRange[0]===2&&b.segmentsRange[1]===8&&
    b.maxTriangles===4604&&b.requiresBevel===true;
}
function foundationBevelEligible(source,cap){
  return !!source&&!source.region&&!source.shape_boolean&&foundationBevelSupported(cap);
}
function foundationBevelRead(raw,thickness){
  if(raw==="")return undefined;
  const width=Number(raw);
  if(!raw.trim()||!Number.isFinite(width)||width<=0||width>=thickness/2)
    throw Error("Chanfro deve ser positivo e menor que metade da espessura.");
  return width;
}
function foundationBevelSet(source,width){
  if(width===undefined){delete source.bevel;delete source.bevel_segments;delete source.smooth_normals;}
  else source.bevel=width;
  return source;
}
function foundationBevelProfileSet(source,width,raw,roundedSupported){
  if(width===undefined)return foundationBevelSet(source,undefined);
  if(!roundedSupported&&Object.hasOwn(source,"bevel_segments"))
    throw Error("Servidor sem suporte ao arredondamento da peça; configuração preservada.");
  if(roundedSupported){
    if(!/^[1-8]$/.test(raw))throw Error("Escolha de segmentos inválida.");
    if(raw==="1"){delete source.bevel_segments;delete source.smooth_normals;}
    else source.bevel_segments=Number(raw);
  }
  return foundationBevelSet(source,width);
}
function foundationBevelTriangleBound(source){
  return Object.hasOwn(source,"bevel")?512*((source.bevel_segments??1)+1)-4:508;
}
function foundationBevelProfileUpdate(prefix,eligible,active,roundedSupported,storedRounded=false){
  const width=$(prefix+"Bevel"),segments=$(prefix+"BevelSegments");
  const visible=(eligible&&roundedSupported)||storedRounded;
  $(prefix+"BevelSegmentsField").hidden=!visible;
  segments.disabled=!active||!eligible||!roundedSupported||width.value==="";
  if(eligible&&roundedSupported&&width.value==="")segments.value="1";
  const hint=$(prefix+"BevelProfileHint");
  hint.textContent="";
  if(!visible)return;
  if(!roundedSupported){
    hint.textContent="Servidor sem suporte ao arredondamento; valor preservado.";
    return;
  }
  if(width.value===""){
    hint.textContent="Informe a largura para escolher o perfil da borda.";
    return;
  }
  if(!/^[1-8]$/.test(segments.value))return;
  const s=Number(segments.value);
  hint.textContent=(s===1?"Chanfro reto de 45°":s+" segmentos por borda, perfil circular aproximado")+
    " · limite conservador de "+(512*(s+1)-4)+" triângulos por peça. "+
    "Cantos do contorno continuam mitrados; suavização de normais é opcional.";
}
function foundationSmoothNormalsSupported(cap){
  const b=cap?.geo?.smoothNormals;
  return foundationRoundedBevelSupported(cap)&&cap.geo.optionalSourceFields.includes("smooth_normals")&&
    b?.mode==="rounded_edge_analytic"&&b.requiresRoundedBevel===true&&b.optInTrue===true&&
    b.preservesGeometry===true&&b.hardContourCorners===true;
}
function foundationSmoothNormalsSet(source,enabled,supported){
  if(!Object.hasOwn(source,"bevel_segments")){delete source.smooth_normals;return source;}
  if(!supported){
    if(Object.hasOwn(source,"smooth_normals"))throw Error("Servidor sem suporte às normais suavizadas; configuração preservada.");
    return source;
  }
  if(enabled)source.smooth_normals=true;
  else delete source.smooth_normals;
  return source;
}
function foundationSmoothNormalsUpdate(prefix,eligible,active,supported,stored=false){
  const field=$(prefix+"SmoothNormals");
  $(prefix+"SmoothNormalsField").hidden=!(eligible&&supported)&&!stored;
  const rounded=eligible&&$(prefix+"Bevel").value!==""&&/^[2-8]$/.test($(prefix+"BevelSegments").value);
  field.disabled=!active||!supported||!rounded;
  if(supported&&!rounded)field.checked=false;
}
function foundationBevelReceipt(part,metrics,source){
  if(part.smoothNormals!==source.smooth_normals||metrics?.smooth_normals!==source.smooth_normals||
     (Object.hasOwn(source,"smooth_normals")&&(source.smooth_normals!==true||
      !Object.hasOwn(source,"bevel_segments")||metrics?.normal_mode!=="rounded_edge_analytic")))return false;
  if(part.bevel!==source.bevel||metrics?.bevel!==source.bevel||
     part.bevelSegments!==source.bevel_segments||metrics?.bevel_segments!==source.bevel_segments)return false;
  if(!Object.hasOwn(source,"bevel"))return !Object.hasOwn(source,"bevel_segments");
  const n=metrics.boundary_vertices,segments=source.bevel_segments??1,rings=2*(segments+1);
  const rounded=Object.hasOwn(source,"bevel_segments");
  return part.kind==="polygonSolid"&&metrics.bevel_mode===(rounded?"convex_circular_profile":"convex_equal_width_chamfer")&&
    (!rounded||(Number.isInteger(segments)&&segments>=2&&segments<=8&&metrics.bevel_profile_approximation===true))&&
    Number.isSafeInteger(n)&&n>=3&&n<=128&&metrics.vertices===rings*n&&
    metrics.triangles===2*rings*n-4&&metrics.vertices-metrics.edges+metrics.triangles===2&&
    Number.isFinite(metrics.section_area)&&metrics.section_area>0&&
    Number.isFinite(metrics.volume)&&metrics.volume>0&&metrics.volume<metrics.section_area*source.thickness;
}
function foundationExtrusionUpdate(){
  const p=foundationSelectedPart(),cap=foundationExtrusionCaps;
  const active=foundationExtrusionEligible(p,cap)&&!foundationBusy;
  $("foundationExtrusionFields").disabled=!active;
  $("foundationExtrusionRender").disabled=!active;
  $("foundationExtrusionSegments").disabled=!active||!!p?.shape_boolean||!["circle","ellipse"].includes(p?.family);
  $("foundationExtrusionMeshResolution").disabled=!active||!p?.shape_boolean;
  $("foundationExtrusionMeshField").hidden=!p?.shape_boolean;
  const bevelEligible=foundationBevelEligible(p,cap),bevel=$("foundationExtrusionBevel");
  $("foundationExtrusionBevelField").hidden=!bevelEligible;
  bevel.disabled=!active||!bevelEligible;
  if(!bevelEligible){bevel.value="";$("foundationExtrusionBevelSegments").value="1";}
  foundationBevelProfileUpdate("foundationExtrusion",bevelEligible,active,foundationRoundedBevelSupported(cap));
  if(!bevelEligible)$("foundationExtrusionSmoothNormals").checked=false;
  foundationSmoothNormalsUpdate("foundationExtrusion",bevelEligible,active,foundationSmoothNormalsSupported(cap));
  $("foundationExtrusionBevelHelp").textContent=bevelEligible?
    "Chanfro opcional: contorno convexo, largura menor que metade da profundidade. O servidor verifica o inset.":"";
  $("foundationExtrusionHelp").textContent=!cap?"Servidor sem prévia volumétrica compatível.":
    p?.shape_boolean&&!foundationExtrusionEligible(p,cap)?"Servidor sem suporte à extrusão desta booleana.":
    p?.region&&!foundationExtrusionEligible(p,cap)?"Servidor sem suporte à extrusão desta região.":
    !foundationExtrusionEligible(p,cap)?"Selecione uma forma fechada.":
    "Forma selecionada: "+p.id+" · "+foundationNames[p.family]+
    (p.region?" · região exata "+foundationRegionLabels[p.region.operation]+
      ". O vazio atravessa toda a profundidade; regiões vazias e contatos por vértice são rejeitados.":
      p.shape_boolean?" · booleana amostrada "+foundationRegionLabels[p.shape_boolean.operation]+
      ". A malha aproxima a seção; detalhes subcélula podem desaparecer.":".");
  $("foundationExtrusionRegion").textContent=p?.region?
    "B na grade: ["+p.region.b_rect_grid.join(", ")+"] · utilize os controles de região acima para editar.":
    p?.shape_boolean?"B: "+(foundationNames[p.shape_boolean.operand.family]||p.shape_boolean.operand.family)+
      " · use os controles booleanos acima para editar.":"";
}
function foundationExtrusionSource(p){
  if(!foundationExtrusionEligible(p,foundationExtrusionCaps))throw Error("Forma incompatível com a extrusão.");
  const read=id=>foundationNumber($(id));
  const thickness=read("foundationExtrusionDepth");
  if(thickness<=0||thickness>10)throw Error("Profundidade fora do domínio.");
  const color=$("foundationExtrusionColor").value;
  const source={family:p.family,program:foundationClone(p.program),transform:foundationClone(p.transform??foundationIdentity),
    offset:foundationClone(p.offset),thickness,curve_segments:!p.shape_boolean&&["circle","ellipse"].includes(p.family)?
      read("foundationExtrusionSegments"):null,
    color:[1,3,5].map(i=>parseInt(color.slice(i,i+2),16))};
  if(p.region)source.region=foundationClone(p.region);
  if(p.shape_boolean){
    const resolution=Number($("foundationExtrusionMeshResolution").value);
    if(!foundationExtrusionMeshResolutions(foundationExtrusionCaps).includes(resolution))
      throw Error("Resolução de malha não suportada.");
    source.shape_boolean=foundationClone(p.shape_boolean);
    source.mesh_resolution=resolution;
  }
  if(foundationBevelEligible(p,foundationExtrusionCaps)){
    const field=$("foundationExtrusionBevel");
    if(!field.checkValidity())throw Error("Largura do chanfro inválida.");
    foundationBevelProfileSet(source,foundationBevelRead(field.value,thickness),
      $("foundationExtrusionBevelSegments").value,foundationRoundedBevelSupported(foundationExtrusionCaps));
    foundationSmoothNormalsSet(source,$("foundationExtrusionSmoothNormals").checked,foundationSmoothNormalsSupported(foundationExtrusionCaps));
  }
  return source;
}
function foundationExtrusionRequest(p){
  const read=id=>foundationNumber($(id)),source=foundationExtrusionSource(p);
  const elevation=read("foundationExtrusionElevation"),span=read("foundationExtrusionSpan"),
    size=read("foundationExtrusionSize"),ss=Number($("foundationExtrusionSS").value);
  if(elevation<=0||elevation>=90||span<=0)throw Error("Campo e elevação fora do domínio.");
  if(!Number.isInteger(size)||!foundationExtrusionCaps.preview.supersamples.includes(ss)||
     size*ss>foundationExtrusionCaps.preview.maxRasterEdge)throw Error("Resolução excede o domínio do motor volumétrico.");
  source.camera={elevation,span,target:["foundationExtrusionTX","foundationExtrusionTY","foundationExtrusionTZ"].map(read)};
  return {source,size,supersample:ss};
}
async function foundationExtrusionRender(){
  if(!foundationExtrusionCaps)return;
  return foundationCall(async check=>{
    const p=foundationSelectedPart(),cap=foundationExtrusionCaps;
    if(!foundationExtrusionEligible(p,cap))throw Error("Forma incompatível.");
    const request=foundationExtrusionRequest(p);
    foundationExtrusionClear();foundationMessage("Renderizando quatro direções por CPU...");
    const result=await api("foundation-extrusion-preview",request);
    check();
    const a=result.atlas,e=result.extrusion;
    if(p!==foundationSelectedPart()||result.contract!==cap.preview.contract||
       JSON.stringify(foundationStable(result.request))!==JSON.stringify(foundationStable(request))||
       result.status!=="review_required"||result.art_approved!==false||result.training_approved!==false||
       result.runtime_promotion!==false||e?.contract!==cap.geo.contract||e.recipe?.contract!==cap.geo.recipeContract||
       !/^[a-f0-9]{64}$/.test(e.recipe_sha256||"")||e.metrics?.closed_edge_incidence!==true||
       !Array.isArray(e.recipe.parts)||e.recipe.parts.length!==1||
       e.recipe.parts[0].kind!==(request.source.shape_boolean?"booleanPrism":request.source.region?"regionPrism":"polygonSolid")||
       !foundationBevelReceipt(e.recipe.parts[0],e.metrics,request.source)||
       (request.source.shape_boolean&&(e.metrics.section_approximation!==true||
         e.metrics.mesh_resolution!==request.source.mesh_resolution||
         e.recipe.parts[0].meshResolution!==request.source.mesh_resolution||
         e.recipe.parts[0].family!==request.source.family||
         JSON.stringify(foundationStable(e.recipe.parts[0].program))!==JSON.stringify(foundationStable(request.source.program))||
         JSON.stringify(foundationStable(e.recipe.parts[0].shapeBoolean))!==JSON.stringify(foundationStable(request.source.shape_boolean))))||
       !Number.isSafeInteger(e.metrics.vertices)||e.metrics.vertices<=0||
       !Number.isSafeInteger(e.metrics.triangles)||e.metrics.triangles<=0||
       !Number.isFinite(e.metrics.section_area)||e.metrics.section_area<=0||
       !Number.isFinite(e.metrics.volume)||e.metrics.volume<=0||
       !Array.isArray(result.views)||result.views.length!==4||
       result.views.some((v,i)=>v.direction!==foundationExtrusionOrder[i]||
         JSON.stringify(v.rect)!==JSON.stringify([(i%2)*request.size,Math.floor(i/2)*request.size,request.size,request.size]))||
       a?.media_type!=="image/png"||a.width!==2*request.size||a.height!==2*request.size||
       !Number.isSafeInteger(a.bytes)||a.bytes<=0||typeof a.base64!=="string"||
       a.base64.length!==4*Math.ceil(a.bytes/3)||!/^[a-f0-9]{64}$/.test(a.sha256||""))
      throw Error("Recibo de extrusão incompatível.");
    foundationExtrusionData=result;
    $("foundationExtrusionImage").src="data:image/png;base64,"+a.base64;
    const warnings=result.views.filter(v=>!v.alpha_bbox||v.touches_frame).map(v=>v.direction);
    $("foundationExtrusionSummary").textContent=(request.source.shape_boolean?
      "Seção aproximada · grade "+request.source.mesh_resolution+" × "+request.source.mesh_resolution+" · ":
      request.source.region?"Região exata · ":request.source.bevel!==undefined?
        (request.source.bevel_segments?"Borda arredondada · "+request.source.bevel_segments+" segmentos":"Forma chanfrada")+
        " · largura "+request.source.bevel+" · ":"Forma simples · ")+
      e.metrics.vertices+" vértices · "+e.metrics.triangles+
      " triângulos · área "+e.metrics.section_area.toPrecision(5)+" · volume "+e.metrics.volume.toPrecision(5)+
      (warnings.length?" · revise enquadramento: "+warnings.join(", "):" · revisão visual necessária");
    $("foundationExtrusionResult").hidden=false;
    for(const id of ["foundationExtrusionPNG","foundationExtrusionJSON","foundationExtrusionReplay"])$(id).disabled=false;
    foundationMessage("Prévia volumétrica gerada; composição 2D intacta.");
  });
}
for(const id of foundationExtrusionControlIds)$(id).addEventListener("input",foundationExtrusionClear);
for(const id of ["foundationExtrusionBevel","foundationExtrusionBevelSegments"])
  $(id).addEventListener("input",foundationExtrusionUpdate);
$("foundationExtrusionRender").addEventListener("click",foundationExtrusionRender);
$("foundationExtrusionPNG").addEventListener("click",()=>{
  try{const r=foundationExtrusionData;if(r)downloadBlob(volumeArtifactBlob(r.atlas),"extrusion-"+r.atlas.sha256.slice(0,12)+".png");}
  catch(e){foundationMessage(e.message);}
});
$("foundationExtrusionJSON").addEventListener("click",()=>{
  const r=foundationExtrusionData;if(r)downloadBlob(jsonBlob(r.extrusion.recipe),"volume-"+r.extrusion.recipe_sha256.slice(0,12)+".json");
});
$("foundationExtrusionReplay").addEventListener("click",()=>{
  const r=foundationExtrusionData;if(r)downloadBlob(jsonBlob(r.request),"extrusion-request-"+r.extrusion.source_sha256.slice(0,12)+".json");
});


// Independent snapshots of applied 2D geometry, with per-part volumetric settings.
let foundationAssemblyCaps=null,foundationAssemblyParts=[],foundationAssemblySelected=null,
  foundationAssemblyNextId=1,foundationAssemblyResult=null;
const assemblySelected=()=>foundationAssemblyParts.find(p=>p.id===foundationAssemblySelected);
const assemblySame=(a,b)=>JSON.stringify(foundationStable(a))===JSON.stringify(foundationStable(b));
const assemblyDownloads=["foundationAssemblyPNG","foundationAssemblyJSON","foundationAssemblyReplay"];
const assemblyCameraIds=["foundationAssemblyElevation","foundationAssemblySpan","foundationAssemblyTX",
  "foundationAssemblyTY","foundationAssemblyTZ","foundationAssemblySize","foundationAssemblySS"];
function foundationAssemblyClear(){
  foundationAppearanceCompareClear();
  foundationAssemblyResult=null;
  $("foundationAssemblyResult").hidden=true;
  $("foundationAssemblyImage").removeAttribute("src");
  $("foundationAssemblySummary").textContent="";
  for(const id of assemblyDownloads)$(id).disabled=true;
}
function foundationAssemblyConfigure(cap){
  foundationAssemblyClear();foundationAssemblyCaps=null;
  if(foundationExtrusionCaps&&cap?.contract==="A7_FOUNDATION_ASSEMBLY_V1"&&
     cap.previewContract==="A7_FOUNDATION_ASSEMBLY_PREVIEW_V1"&&cap.recipeContract==="A7_VOLUMETRIC_V1"&&
     cap.endpoint==="foundation-assembly-preview"&&cap.volumeUnion===false&&cap.collisionValidation===false&&
     cap.persistent===false&&cap.atlasColumns===2&&cap.atlasRows===2&&
     assemblySame(cap.directions,foundationExtrusionOrder)&&
     assemblySame(cap.partFields,["id","depth_center","source"])&&
     assemblySame(cap.sourceFields,foundationExtrusionCaps.geo.sourceFields?.filter(k=>k!=="camera"))&&
     Array.isArray(cap.sourceFields)&&Array.isArray(cap.optionalSourceFields)&&
     assemblySame(cap.partCountRange,[1,256])&&cap.depthExtentLimit===20&&
     Number.isSafeInteger(cap.triangleUpperBoundBudget)&&cap.triangleUpperBoundBudget>0&&
     assemblySame(cap.sizeRange,foundationExtrusionCaps.preview.sizeRange)&&
     assemblySame(cap.supersamples,foundationExtrusionCaps.preview.supersamples)&&
     cap.maxRasterEdge===foundationExtrusionCaps.preview.maxRasterEdge){
    foundationAssemblyCaps=cap;
    const size=$("foundationAssemblySize"),ss=$("foundationAssemblySS"),previous=ss.value;
    [size.min,size.max]=cap.sizeRange.map(String);
    options(ss,cap.supersamples.map(String));
    for(const o of ss.options)o.textContent=o.value+"x";
    ss.value=cap.supersamples.map(String).includes(previous)?previous:String(cap.supersamples[0]);
  }
  assemblyAppearanceLoadLighting();
  assemblyPresetConfigure();
  assemblyLibraryRefresh();
  foundationAssemblyList();
}
function foundationAssemblySupports(source,cap=foundationAssemblyCaps){
  return !!cap&&foundationExtrusionEligible(source,foundationExtrusionCaps)&&
    cap.sourceFields.every(k=>Object.hasOwn(source,k))&&
    Object.keys(source).every(k=>cap.sourceFields.includes(k)||cap.optionalSourceFields.includes(k))&&
    (!source.shape_boolean||foundationExtrusionMeshResolutions(foundationExtrusionCaps).includes(source.mesh_resolution))&&
    (!Object.hasOwn(source,"bevel")||(foundationBevelEligible(source,foundationExtrusionCaps)&&
      Number.isFinite(source.bevel)&&source.bevel>0&&source.bevel<source.thickness/2))&&
    (!Object.hasOwn(source,"bevel_segments")||(Object.hasOwn(source,"bevel")&&foundationRoundedBevelSupported(foundationExtrusionCaps)&&
      Number.isInteger(source.bevel_segments)&&source.bevel_segments>=2&&source.bevel_segments<=8))&&
    (!Object.hasOwn(source,"smooth_normals")||(source.smooth_normals===true&&Object.hasOwn(source,"bevel_segments")&&
      foundationSmoothNormalsSupported(foundationExtrusionCaps)));
}
function foundationAssemblyBudget(parts){
  return parts.reduce((sum,p)=>sum+(p.source.shape_boolean?12*p.source.mesh_resolution**2:p.source.region?108:foundationBevelTriangleBound(p.source)),0);
}
function foundationAssemblyUpdate(){
  const cap=foundationAssemblyCaps,p=assemblySelected(),layer=foundationSelectedPart();
  const active=!!cap&&!!foundationCaps&&!foundationBusy;
  $("foundationAssemblyFields").disabled=!active;
  const capture=active&&foundationExtrusionEligible(layer,foundationExtrusionCaps);
  $("foundationAssemblyAdd").disabled=!capture||foundationAssemblyParts.length>=(cap?.partCountRange[1]??0);
  $("foundationAssemblyReplace").disabled=!capture||!p;
  $("foundationAssemblyPartFields").disabled=!active||!p;
  const bevelEligible=!!p&&foundationBevelEligible(p.source,foundationExtrusionCaps)&&cap?.optionalSourceFields?.includes("bevel");
  $("foundationAssemblyBevelField").hidden=!bevelEligible&&!Object.hasOwn(p?.source??{},"bevel");
  $("foundationAssemblyBevel").disabled=!active||!bevelEligible;
  foundationBevelProfileUpdate("foundationAssembly",bevelEligible,active,
    foundationRoundedBevelSupported(foundationExtrusionCaps)&&cap?.optionalSourceFields?.includes("bevel_segments"),
    Object.hasOwn(p?.source??{},"bevel_segments"));
  foundationSmoothNormalsUpdate("foundationAssembly",bevelEligible,active,
    foundationSmoothNormalsSupported(foundationExtrusionCaps)&&cap?.optionalSourceFields?.includes("smooth_normals"),
    Object.hasOwn(p?.source??{},"smooth_normals"));
  $("foundationAssemblyBevelHelp").textContent=bevelEligible?
    "Vazio remove o chanfro; aplique as propriedades para confirmar.":
    p?.source?.bevel!==undefined?"Servidor sem suporte a este chanfro; configuração preservada.":"";
  $("foundationAssemblyRemove").disabled=!active||!p;
  $("foundationAssemblyClear").disabled=!active||!foundationAssemblyParts.length;
  const appearanceCompatible=assemblyAppearanceCompatible(cap,foundationAssemblyParts,assemblyLighting);
  $("foundationAssemblySaveLocal").disabled=!active||!foundationAssemblyParts.length||!appearanceCompatible;
  $("foundationAssemblySaveFile").disabled=!active||!foundationAssemblyParts.length||!appearanceCompatible;
  $("foundationAssemblyLightFields").disabled=!active||!assemblyAppearanceSupported(cap);
  $("foundationAssemblyMaterialFields").disabled=!active||!p||!assemblyAppearanceSupported(cap)||
    (assemblyHasRelief(p?.material_profile)&&!assemblyReliefSupported(cap));
  $("foundationAssemblyRestore").disabled=!active;
  $("foundationAssemblyImport").disabled=!active;
  const count=foundationAssemblyParts.length,bound=foundationAssemblyBudget(foundationAssemblyParts);
  $("foundationAssemblyRender").disabled=!active||!appearanceCompatible||!count||count>cap.partCountRange[1]||
    bound>cap.triangleUpperBoundBudget||!foundationAssemblyParts.every(p=>foundationAssemblySupports(p.source,cap));
  $("foundationAppearanceCompare").disabled=$("foundationAssemblyRender").disabled||!foundationAppearanceCompareSupported(cap);
  assemblyLibraryUpdate();
  $("foundationAssemblyHelp").textContent=!cap?"Servidor sem montagem compatível.":
    count+" peças · orçamento conservador "+bound+" / "+cap.triangleUpperBoundBudget+
    " triângulos. "+(layer?"Camada 2D selecionada: "+layer.id+".":"Nenhuma camada 2D selecionada.");
}
function foundationAssemblyList(){
  const list=$("foundationAssemblyParts");
  options(list,foundationAssemblyParts.map(p=>p.id));
  for(const o of list.options){
    const p=foundationAssemblyParts.find(x=>x.id===o.value);
    o.textContent=p.id+" · "+foundationNames[p.source.family]+(p.source.shape_boolean?" · booleana":p.source.region?" · região":"");
  }
  if(!assemblySelected())foundationAssemblySelected=foundationAssemblyParts.at(-1)?.id??null;
  list.value=foundationAssemblySelected??"";
  const p=assemblySelected();
  $("foundationAssemblyId").value=p?.id??"";
  $("foundationAssemblyDepthCenter").value=String(p?.depth_center??0);
  $("foundationAssemblyThickness").value=String(p?.source.thickness??.2);
  $("foundationAssemblyBevel").value=p?.source.bevel===undefined?"":String(p.source.bevel);
  $("foundationAssemblyBevelSegments").value=String(p?.source.bevel_segments??1);
  $("foundationAssemblySmoothNormals").checked=p?.source.smooth_normals===true;
  $("foundationAssemblyColor").value="#"+(p?.source.color??[65,140,210]).map(v=>v.toString(16).padStart(2,"0")).join("");
  $("foundationAssemblyPartInfo").textContent=p?
    "Cópia: "+foundationNames[p.source.family]+(p.source.shape_boolean?" · grade "+p.source.mesh_resolution:
      p.source.curve_segments?" · "+p.source.curve_segments+" segmentos":"")+
    (Object.hasOwn(p.source,"bevel")?" · chanfro "+p.source.bevel:"")+
    (Object.hasOwn(p.source,"bevel_segments")?" · arredondamento "+p.source.bevel_segments+" segmentos":"")+
    (p.source.smooth_normals===true?" · normais suavizadas":""):"";
  assemblyAppearanceLoadProfile(p?.material_profile);
  foundationAssemblyUpdate();
}
function foundationAssemblyCapture(replace=false){
  if(foundationBusy||!foundationAssemblyCaps)return;
  const current=assemblySelected();
  if(replace&&!current)throw Error("Selecione uma peça.");
  if(!replace&&foundationAssemblyParts.length>=foundationAssemblyCaps.partCountRange[1])throw Error("Limite de peças.");
  const source=foundationExtrusionSource(foundationSelectedPart());
  if(!foundationAssemblySupports(source))throw Error("Geometria incompatível.");
  let id=current?.id;
  if(!replace){do{id="piece_"+foundationAssemblyNextId++;}while(foundationAssemblyParts.some(p=>p.id===id));}
  const entry={id,depth_center:replace?current.depth_center:0,source};
  if(replace&&Object.hasOwn(current,"material_profile"))entry.material_profile=foundationClone(current.material_profile);
  if(Math.abs(entry.depth_center)+source.thickness/2>20)throw Error("Extensão de profundidade excedida.");
  if(replace)foundationAssemblyParts[foundationAssemblyParts.indexOf(current)]=entry;
  else foundationAssemblyParts.push(entry);
  foundationAssemblySelected=id;foundationAssemblyClear();foundationAssemblyList();
  foundationMessage("Cópia aplicada; renderize para validar.");
}
function foundationAssemblyApply(){
  if(foundationBusy||!foundationAssemblyCaps)return;
  const p=assemblySelected();if(!p)return;
  const id=$("foundationAssemblyId").value,depth=foundationNumber($("foundationAssemblyDepthCenter")),
    thickness=foundationNumber($("foundationAssemblyThickness"));
  if(!/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(id)||foundationAssemblyParts.some(x=>x!==p&&x.id===id))
    throw Error("ID inválido ou repetido.");
  if(thickness<=0||thickness>10||Math.abs(depth)+thickness/2>20)throw Error("Extensão de profundidade inválida.");
  const hex=$("foundationAssemblyColor").value;
  const source={...foundationClone(p.source),thickness,color:[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16))};
  if(foundationBevelEligible(source,foundationExtrusionCaps)&&foundationAssemblyCaps.optionalSourceFields.includes("bevel")){
    const field=$("foundationAssemblyBevel");
    if(!field.checkValidity())throw Error("Largura do chanfro inválida.");
    const roundedSupported=foundationRoundedBevelSupported(foundationExtrusionCaps)&&
      foundationAssemblyCaps.optionalSourceFields.includes("bevel_segments");
    if(!roundedSupported&&Object.hasOwn(source,"bevel_segments"))
      throw Error("Servidor sem suporte ao arredondamento da peça; configuração preservada.");
    const smoothSupported=foundationSmoothNormalsSupported(foundationExtrusionCaps)&&
      foundationAssemblyCaps.optionalSourceFields.includes("smooth_normals");
    if(!smoothSupported&&Object.hasOwn(source,"smooth_normals"))
      throw Error("Servidor sem suporte às normais suavizadas; configuração preservada.");
    foundationBevelProfileSet(source,foundationBevelRead(field.value,thickness),
      $("foundationAssemblyBevelSegments").value,roundedSupported);
    foundationSmoothNormalsSet(source,$("foundationAssemblySmoothNormals").checked,smoothSupported);
  }else if(Object.hasOwn(source,"bevel")){
    throw Error("Servidor incompatível com o chanfro da peça; configuração preservada.");
  }
  if(!foundationAssemblySupports(source))throw Error("Propriedades incompatíveis com a montagem.");
  foundationAssemblyParts[foundationAssemblyParts.indexOf(p)]={...p,id,depth_center:depth,source};
  foundationAssemblySelected=id;foundationAssemblyClear();foundationAssemblyList();
  foundationMessage("Propriedades da peça aplicadas.");
}
function foundationAssemblyRequest(){
  const cap=foundationAssemblyCaps,read=id=>foundationNumber($(id));
  if(!cap||!foundationAssemblyParts.length||foundationAssemblyParts.length>cap.partCountRange[1]||
     !foundationAssemblyParts.every(p=>foundationAssemblySupports(p.source,cap)))throw Error("Montagem vazia ou incompatível.");
  if(!assemblyAppearanceCompatible(cap,foundationAssemblyParts,assemblyLighting))
    throw Error("Servidor incompatível com a aparência aplicada; nenhuma configuração foi descartada.");
  if(foundationAssemblyBudget(foundationAssemblyParts)>cap.triangleUpperBoundBudget)throw Error("Orçamento de triângulos excedido.");
  const elevation=read("foundationAssemblyElevation"),span=read("foundationAssemblySpan"),
    size=read("foundationAssemblySize"),ss=Number($("foundationAssemblySS").value);
  if(elevation<=0||elevation>=90||span<=0||span>40||!Number.isInteger(size)||
     size<cap.sizeRange[0]||size>cap.sizeRange[1]||!cap.supersamples.includes(ss)||size*ss>cap.maxRasterEdge)
    throw Error("Câmera ou resolução inválida.");
  const request={source:{contract:cap.contract,camera:{elevation,span,
    target:["foundationAssemblyTX","foundationAssemblyTY","foundationAssemblyTZ"].map(read)},
    parts:foundationClone(foundationAssemblyParts)},size,supersample:ss};
  if(assemblyLighting!==undefined)request.source.lighting=foundationClone(assemblyLighting);
  if(new TextEncoder().encode(JSON.stringify(request)).length>1024*1024)throw Error("Pedido excede 1 MiB.");
  return request;
}
function foundationAssemblyValidate(result,request,cap){
  const a=result.atlas,e=result.assembly,m=e?.metrics,parts=request.source.parts;
  if(result.contract!==cap.previewContract||!assemblySame(result.request,request)||
     result.status!=="review_required"||result.art_approved!==false||result.training_approved!==false||
     result.runtime_promotion!==false||e?.contract!==cap.contract||e.runtime_promotion!==false||
     e.recipe?.contract!==cap.recipeContract||!assemblySame(e.recipe.camera,request.source.camera)||
     !/^[a-f0-9]{64}$/.test(e.recipe_sha256||"")||!/^[a-f0-9]{64}$/.test(e.source_sha256||"")||
     m?.part_count!==parts.length||m.volume_union!==false||m.collision_validation!==false||
     !Number.isSafeInteger(m.triangles)||m.triangles<=0||
     m.triangle_upper_bound!==foundationAssemblyBudget(parts)||m.triangles>m.triangle_upper_bound||
     !Number.isFinite(m.sum_part_volumes)||m.sum_part_volumes<=0||
     !Array.isArray(e.parts)||e.parts.length!==parts.length||
     !Array.isArray(e.recipe.parts)||e.recipe.parts.length!==parts.length||
     !Array.isArray(result.views)||result.views.length!==4||
     result.views.some((v,i)=>v.direction!==foundationExtrusionOrder[i]||
       !assemblySame(v.rect,[(i%2)*request.size,Math.floor(i/2)*request.size,request.size,request.size]))||
     a?.media_type!=="image/png"||a.width!==2*request.size||a.height!==2*request.size||
     !Number.isSafeInteger(a.bytes)||a.bytes<=0||typeof a.base64!=="string"||
     a.base64.length!==4*Math.ceil(a.bytes/3)||!/^[a-f0-9]{64}$/.test(a.sha256||""))
    throw Error("Recibo de montagem incompatível.");
  if(!assemblySame(e.recipe.lighting,request.source.lighting))
    throw Error("Iluminação do recibo incompatível.");
  const expectedProfiles=Object.fromEntries(parts.flatMap((p,i)=>Object.hasOwn(p,"material_profile")?
    [["surface_"+i,p.material_profile]]:[]));
  if(!assemblySame(e.recipe.materialProfiles??{},expectedProfiles))
    throw Error("Perfis de material do recibo incompatíveis.");
  for(let i=0;i<parts.length;i++){
    const p=parts[i],r=e.parts[i],n=e.recipe.parts[i],s=p.source;
    const kind=s.shape_boolean?"booleanPrism":s.region?"regionPrism":"polygonSolid";
    const depth=kind==="polygonSolid"?(n.center?.[1]??0):(n.depthCenter??0);
    if(r.id!==p.id||n.id!==p.id||r.kind!==kind||n.kind!==kind||n.material!=="surface_"+i||
       r.depth_center!==p.depth_center||depth!==p.depth_center||n.thickness!==s.thickness||
       !foundationBevelReceipt(n,r.metrics,s)||
       r.metrics?.closed_edge_incidence!==true||!Number.isSafeInteger(r.metrics.triangles)||r.metrics.triangles<=0||
       !assemblySame(e.recipe.materials?.[n.material],s.color))
      throw Error("Recibo incompatível para peça "+p.id+".");
  }
  if(e.parts.reduce((sum,p)=>sum+p.metrics.triangles,0)!==m.triangles)throw Error("Contagem de triângulos incompatível.");
}
async function foundationAssemblyRender(){
  if(!foundationAssemblyCaps)return;
  return foundationCall(async check=>{
    const cap=foundationAssemblyCaps,request=foundationAssemblyRequest();
    foundationAssemblyClear();foundationMessage("Renderizando montagem por CPU...");
    const result=await api("foundation-assembly-preview",request);
    check();foundationAssemblyValidate(result,request,cap);
    foundationAssemblyShow(result);
    foundationMessage("Montagem renderizada; sem validação de colisões.");
  });
}
function foundationAssemblyShow(result){
  foundationAppearanceCompareClear();
  foundationAssemblyResult=result;
  $("foundationAssemblyImage").src="data:image/png;base64,"+result.atlas.base64;
  const m=result.assembly.metrics,warnings=result.views.filter(v=>!v.alpha_bbox||v.touches_frame).map(v=>v.direction);
  $("foundationAssemblySummary").textContent=m.part_count+" peças · "+m.triangles+" triângulos · soma dos volumes "+
    m.sum_part_volumes.toPrecision(5)+(warnings.length?" · revise enquadramento: "+warnings.join(", "):" · revisão visual necessária");
  $("foundationAssemblyResult").hidden=false;
  for(const id of assemblyDownloads)$(id).disabled=false;
}
function assemblyAction(fn){try{fn();}catch(e){foundationMessage(e.message);}}
$("foundationAssemblyAdd").addEventListener("click",()=>assemblyAction(()=>foundationAssemblyCapture(false)));
$("foundationAssemblyReplace").addEventListener("click",()=>assemblyAction(()=>foundationAssemblyCapture(true)));
$("foundationAssemblyApply").addEventListener("click",()=>assemblyAction(foundationAssemblyApply));
for(const id of ["foundationAssemblyBevel","foundationAssemblyBevelSegments"])
  $(id).addEventListener("input",foundationAssemblyUpdate);
$("foundationAssemblyParts").addEventListener("change",()=>{foundationAssemblySelected=$("foundationAssemblyParts").value;foundationAssemblyList();});
$("foundationAssemblyRemove").addEventListener("click",()=>{
  if(foundationBusy||!foundationAssemblyCaps)return;
  foundationAssemblyParts=foundationAssemblyParts.filter(p=>p.id!==foundationAssemblySelected);
  foundationAssemblyClear();foundationAssemblyList();
});
$("foundationAssemblyClear").addEventListener("click",()=>{
  if(foundationBusy||!foundationAssemblyCaps)return;
  foundationAssemblyParts=[];foundationAssemblySelected=null;assemblyLighting=undefined;
  assemblyAppearanceLoadLighting();foundationAssemblyClear();foundationAssemblyList();
});
for(const id of assemblyCameraIds)$(id).addEventListener("input",foundationAssemblyClear);
$("foundationAssemblyRender").addEventListener("click",foundationAssemblyRender);
$("foundationAssemblyPNG").addEventListener("click",()=>assemblyAction(()=>{
  const r=foundationAssemblyResult;if(r)downloadBlob(volumeArtifactBlob(r.atlas),"assembly-"+r.atlas.sha256.slice(0,12)+".png");
}));
$("foundationAssemblyJSON").addEventListener("click",()=>{
  const r=foundationAssemblyResult;if(r)downloadBlob(jsonBlob(r.assembly.recipe),"assembly-"+r.assembly.recipe_sha256.slice(0,12)+".json");
});
$("foundationAssemblyReplay").addEventListener("click",()=>{
  const r=foundationAssemblyResult;if(r)downloadBlob(jsonBlob(r.request),"assembly-request-"+r.assembly.source_sha256.slice(0,12)+".json");
});


// Explicit local backup and portable request import; never persist credentials or PNGs.
function foundationAssemblyStorageKey(){
  return "a7:foundation-assembly:v1:"+document.querySelector('meta[name="a7-api-base"]').content;
}
function foundationAssemblyParse(raw){
  if(typeof raw!=="string"||!raw.trim())throw Error("Informe um pedido JSON de montagem.");
  if(new TextEncoder().encode(raw).length>1024*1024)throw Error("Arquivo excede 1 MiB.");
  const request=JSON.parse(raw),cap=foundationAssemblyCaps;
  if(!cap||request?.source?.contract!==cap.contract||
     !Array.isArray(request.source.parts)||!request.source.parts.length||
     request.source.parts.length>cap.partCountRange[1]||
     !Number.isInteger(request.size)||request.size<cap.sizeRange[0]||request.size>cap.sizeRange[1]||
     !cap.supersamples.includes(request.supersample)||request.size*request.supersample>cap.maxRasterEdge)
    throw Error("Pedido incompatível com a montagem neste servidor.");
  return request;
}
function foundationAssemblySaveLocal(){
  if(foundationBusy||!foundationAssemblyCaps)return;
  const request=foundationAssemblyRequest(),key=foundationAssemblyStorageKey(),raw=JSON.stringify(request);
  if(localStorage.getItem(key)!==null&&!window.confirm("Substituir a cópia local da montagem?"))return;
  localStorage.setItem(key,raw);
  if(localStorage.getItem(key)!==raw)throw Error("Não foi possível confirmar o salvamento local.");
  foundationMessage("Rascunho salvo neste navegador. Validação necessária ao recuperar.");
}
function foundationAssemblySaveFile(){
  if(foundationBusy||!foundationAssemblyCaps)return;
  const request=foundationAssemblyRequest();
  downloadBlob(new Blob([JSON.stringify(request)],{type:"application/json"}),"assembly-draft.json");
  foundationMessage("Rascunho JSON exportado; valide ao importar.");
}
function foundationAssemblyCommitImport(request,result){
  const camera=request.source.camera;
  foundationAssemblyParts=foundationClone(request.source.parts);
  foundationAssemblySelected=foundationAssemblyParts.at(-1)?.id??null;
  foundationAssemblyNextId=1;
  assemblyLighting=request.source.lighting===undefined?undefined:foundationClone(request.source.lighting);
  assemblyAppearanceLoadLighting();
  $("foundationAssemblyElevation").value=String(camera.elevation);
  $("foundationAssemblySpan").value=String(camera.span);
  for(const [i,id] of ["foundationAssemblyTX","foundationAssemblyTY","foundationAssemblyTZ"].entries())
    $(id).value=String(camera.target[i]);
  $("foundationAssemblySize").value=String(request.size);
  $("foundationAssemblySS").value=String(request.supersample);
  foundationAssemblyList();
  foundationAssemblyShow(result);
}
async function foundationAssemblyImport(restore=false){
  if(!foundationAssemblyCaps)return;
  return foundationCall(async check=>{
    const cap=foundationAssemblyCaps;
    const raw=restore?localStorage.getItem(foundationAssemblyStorageKey()):$("foundationAssemblyImportText").value;
    if(restore&&raw===null)throw Error("Nenhuma cópia local salva.");
    const request=foundationAssemblyParse(raw);
    if(!assemblyAppearanceCompatible(cap,request.source.parts,request.source.lighting))
      throw Error("Servidor sem suporte à aparência desta montagem.");
    foundationMessage("Validando montagem e gerando prévia antes de substituir...");
    const result=await api("foundation-assembly-preview",request);
    check();
    foundationAssemblyValidate(result,request,cap);
    if(!request.source.parts.every(p=>foundationAssemblySupports(p.source,cap)))
      throw Error("Montagem validada, mas incompatível com os controles deste editor.");
    foundationAssemblyCommitImport(request,result);
    foundationMessage(restore?"Montagem local recuperada e renderizada.":"Montagem importada e renderizada.");
  });
}
$("foundationAssemblySaveLocal").addEventListener("click",()=>assemblyAction(foundationAssemblySaveLocal));
$("foundationAssemblySaveFile").addEventListener("click",()=>assemblyAction(foundationAssemblySaveFile));
$("foundationAssemblyRestore").addEventListener("click",()=>foundationAssemblyImport(true));
$("foundationAssemblyImport").addEventListener("click",()=>foundationAssemblyImport(false));
$("foundationAssemblyImportFile").addEventListener("change",()=>foundationCall(async check=>{
  const field=$("foundationAssemblyImportFile"),file=field.files[0];
  try{
    if(!file)return;
    if(file.size>1024*1024)throw Error("Arquivo excede 1 MiB.");
    const raw=await file.text();check();foundationAssemblyParse(raw);
    $("foundationAssemblyImportText").value=raw;
    foundationMessage("Arquivo carregado; valide para substituir a montagem.");
  }finally{field.value="";}
}));


// Native appearance controls: blank means inherit the renderer default, never coerce absent fields.
let assemblyLighting;
const assemblyLightSpec={direction:{components:3,range:[-1,1],nonzero:true},ambient:[0,1],
  diffuse:[0,1],specular:[0,1],shadows:"boolean"};
const assemblyProfileSpec={roughness:[0,1],metallic:[0,1],emission:[0,1],
  texture:["plain","grain","weave","marble","stone"],frequency:[.1,100],contrast:[0,.5],
  saturation:[0,2],rimStrength:[0,1],rimPower:[1,8],shadowAmbient:[0,1],
  toneSteps:[2,16],mossCoverage:[0,1],mossColor:"RGB8"};
const assemblyReliefSpec={reliefPattern:["grooves","hammered"],reliefStrength:[0,.5],reliefFrequency:[.1,100]};
const assemblyExtendedProfileSpec={...assemblyProfileSpec,...assemblyReliefSpec};
function assemblyReliefSupported(cap){
  return assemblySame(cap?.appearance?.materialProfile,assemblyExtendedProfileSpec);
}
function assemblyProfileSpecFor(cap){
  return assemblyReliefSupported(cap)?assemblyExtendedProfileSpec:assemblyProfileSpec;
}
function assemblyHasRelief(profile){
  return !!profile&&Object.keys(assemblyReliefSpec).some(k=>Object.hasOwn(profile,k));
}
function assemblyAppearanceCompatible(cap,parts,lighting){
  return (!assemblyHasAppearance(parts,lighting)||assemblyAppearanceSupported(cap))&&
    (!parts.some(p=>assemblyHasRelief(p.material_profile))||assemblyReliefSupported(cap));
}
const assemblyAppearanceLabels={direction:"Direção X, Y, Z",ambient:"Luz ambiente",diffuse:"Luz difusa",
  specular:"Brilho especular",shadows:"Sombras projetadas",roughness:"Rugosidade",metallic:"Metalicidade",
  emission:"Emissão",texture:"Textura",frequency:"Frequência",contrast:"Contraste",saturation:"Saturação",
  rimStrength:"Luz de contorno",rimPower:"Potência do contorno",shadowAmbient:"Escurecimento em sombra",
  toneSteps:"Níveis tonais",mossCoverage:"Cobertura de musgo",mossColor:"Cor do musgo (#RRGGBB)",
  reliefPattern:"Padrão de microrrelevo",reliefStrength:"Intensidade do relevo (visual)",reliefFrequency:"Frequência do relevo"};
function assemblyAppearanceSupported(cap){
  return !!cap&&cap.optionalAssemblyFields?.includes("lighting")&&cap.optionalPartFields?.includes("material_profile")&&
    assemblySame(cap.appearance?.lighting,assemblyLightSpec)&&(assemblySame(cap.appearance?.materialProfile,assemblyProfileSpec)||assemblyReliefSupported(cap))&&
    cap.appearance?.opaqueSurfaces===true;
}
function assemblyHasAppearance(parts,lighting){
  return lighting!==undefined||parts.some(p=>p&&Object.hasOwn(p,"material_profile"));
}
function assemblyAppearanceRead(raw,spec){
  const out={};
  for(const [key,domain] of Object.entries(spec)){
    const value=raw[key];
    if(value===undefined||value==="")continue;
    if(key==="direction"){
      const xyz=value.split(",").map(s=>s.trim());
      if(xyz.length!==3||xyz.some(s=>!s||!Number.isFinite(Number(s))||Math.abs(Number(s))>1))
        throw Error("Direção: informe três componentes entre -1 e 1.");
      out[key]=xyz.map(Number);
      if(Math.hypot(...out[key])<1e-10)throw Error("Direção da luz não pode ser nula.");
    }else if(domain==="boolean"){
      if(!["true","false"].includes(value))throw Error("Sombras inválidas.");
      out[key]=value==="true";
    }else if(domain==="RGB8"){
      if(!/^#[0-9a-fA-F]{6}$/.test(value))throw Error("Cor de musgo inválida.");
      out[key]=[1,3,5].map(i=>parseInt(value.slice(i,i+2),16));
    }else if(key==="texture"||key==="reliefPattern"){
      if(!domain.includes(value))throw Error("Padrão de superfície inválido.");
      out[key]=value;
    }else{
      const n=Number(value);
      if(!value.trim()||!Number.isFinite(n)||n<domain[0]||n>domain[1]||(key==="toneSteps"&&!Number.isInteger(n)))
        throw Error("Valor inválido: "+assemblyAppearanceLabels[key]);
      out[key]=n;
    }
  }
  if((Object.hasOwn(out,"mossCoverage")||Object.hasOwn(out,"mossColor"))&&
     (out.texture!=="stone"||!Object.hasOwn(out,"mossCoverage")||!Object.hasOwn(out,"mossColor")))
    throw Error("Musgo exige textura pedra, cobertura e cor.");
  if(assemblyHasRelief(out)&&!Object.keys(assemblyReliefSpec).every(k=>Object.hasOwn(out,k)))
    throw Error("Microrrelevo exige padrão, intensidade e frequência.");
  return out;
}
function assemblyAppearanceBuild(id,spec,value){
  const root=$(id);root.replaceChildren();
  for(const [key,domain] of Object.entries(spec)){
    const label=document.createElement("label");
    label.textContent=assemblyAppearanceLabels[key];
    let field;
    if(key==="texture"||key==="reliefPattern"||domain==="boolean"){
      field=document.createElement("select");
      options(field,["",...(domain==="boolean"?["true","false"]:domain)]);
      field.options[0].textContent="Padrão do motor";
      if(domain==="boolean"){field.options[1].textContent="Ativar";field.options[2].textContent="Desativar";}
      if(key==="reliefPattern"){field.options[1].textContent="Sulcos";field.options[2].textContent="Martelado";}
    }else{
      field=document.createElement("input");
      if(key==="direction"||domain==="RGB8"){field.type="text";field.placeholder=key==="direction"?"-.45, -.55, .70":"#287023";}
      else{field.type="number";field.min=String(domain[0]);field.max=String(domain[1]);field.step=key==="toneSteps"?"1":"any";field.placeholder="Padrão";}
    }
    field.dataset.appearanceKey=key;
    const v=value?.[key];
    field.value=v===undefined?"":domain==="RGB8"?"#"+v.map(x=>x.toString(16).padStart(2,"0")).join(""):
      key==="direction"?v.join(", "):String(v);
    label.append(field);root.append(label);
  }
}
function assemblyAppearanceLoadLighting(){
  $("foundationAssemblyLightEnabled").checked=assemblyLighting!==undefined;
  assemblyAppearanceBuild("foundationAssemblyLightControls",assemblyLightSpec,assemblyLighting);
}
function assemblyAppearanceLoadProfile(profile){
  $("foundationAssemblyMaterialEnabled").checked=profile!==undefined;
  assemblyAppearanceBuild("foundationAssemblyMaterialControls",
    assemblyHasRelief(profile)?assemblyExtendedProfileSpec:assemblyProfileSpecFor(foundationAssemblyCaps),profile);
}
function assemblyAppearanceReadForm(id,spec){
  const fields=Array.from($(id).querySelectorAll("[data-appearance-key]"));
  if(fields.some(el=>el.validity?.badInput))throw Error("Parâmetro de aparência inválido.");
  return assemblyAppearanceRead(Object.fromEntries(fields.map(el=>[el.dataset.appearanceKey,el.value])),spec);
}
function assemblyAppearanceApply(lighting){
  if(foundationBusy||!assemblyAppearanceSupported(foundationAssemblyCaps))return;
  if(lighting){
    assemblyLighting=$("foundationAssemblyLightEnabled").checked?
      assemblyAppearanceReadForm("foundationAssemblyLightControls",assemblyLightSpec):undefined;
    assemblyAppearanceLoadLighting();
  }else{
    const p=assemblySelected();if(!p)return;
    if(assemblyHasRelief(p.material_profile)&&!assemblyReliefSupported(foundationAssemblyCaps))
      throw Error("Servidor sem microrrelevo; perfil preservado.");
    const value=$("foundationAssemblyMaterialEnabled").checked?
      assemblyAppearanceReadForm("foundationAssemblyMaterialControls",assemblyProfileSpecFor(foundationAssemblyCaps)):undefined;
    if(value===undefined)delete p.material_profile;
    else p.material_profile=value;
    assemblyAppearanceLoadProfile(p.material_profile);
  }
  foundationAssemblyClear();foundationAssemblyUpdate();
  foundationMessage("Aparência aplicada; renderize novamente.");
}
$("foundationAssemblyLightApply").addEventListener("click",()=>assemblyAction(()=>assemblyAppearanceApply(true)));
$("foundationAssemblyMaterialApply").addEventListener("click",()=>assemblyAction(()=>assemblyAppearanceApply(false)));


// Same-geometry default-vs-applied comparison, never an artistic approval.
let foundationAppearanceComparison=null;
function foundationAppearanceCompareSupported(cap){
  const c=cap?.comparison;
  return c?.contract==="A7_FOUNDATION_APPEARANCE_COMPARISON_V1"&&
    c.endpoint==="foundation-appearance-comparison"&&c.baseline==="native_defaults_same_rgb_geometry_camera"&&
    c.metricsDomain==="fully_opaque_pixels"&&c.alphaInvariant===true&&c.persistent===false;
}
function foundationAppearanceCompareClear(){
  foundationAppearanceComparison=null;
  $("foundationAppearanceComparison").hidden=true;
  $("foundationAppearanceBefore").removeAttribute("src");
  $("foundationAppearanceAfter").removeAttribute("src");
  $("foundationAppearanceMetrics").textContent="";
  $("foundationAppearanceReport").disabled=true;
}
function foundationAppearanceMetricsValid(m,max){
  if(!m||!Number.isSafeInteger(m.opaque_pixels)||m.opaque_pixels<0||m.opaque_pixels>max||
    !Number.isSafeInteger(m.changed_pixels)||m.changed_pixels<0||m.changed_pixels>m.opaque_pixels)return false;
  const values=[m.changed_fraction,m.mean_absolute_rgb_delta,m.baseline_mean_luma,m.applied_mean_luma];
  if(!m.opaque_pixels)return values.every(x=>x===null);
  return values.every(Number.isFinite)&&m.changed_fraction===m.changed_pixels/m.opaque_pixels&&
    m.changed_fraction>=0&&m.changed_fraction<=1&&values.slice(1).every(x=>x>=0&&x<=255);
}
function foundationAppearanceCompareValidate(result,request,cap){
  foundationAssemblyValidate(result.applied,request,cap);
  const b=result.baseline,a=b?.atlas,m=result.metrics;
  if(result.contract!==cap.comparison.contract||result.status!=="review_required"||
     result.art_approved!==false||result.training_approved!==false||result.runtime_promotion!==false||
     !/^[a-f0-9]{64}$/.test(b?.recipe_sha256||"")||!assemblySame(b.views,result.applied.views)||
     a?.media_type!=="image/png"||a.width!==2*request.size||a.height!==2*request.size||
     !Number.isSafeInteger(a.bytes)||a.bytes<=0||typeof a.base64!=="string"||
     a.base64.length!==4*Math.ceil(a.bytes/3)||!/^[a-f0-9]{64}$/.test(a.sha256||"")||
     m?.alpha_equal!==true||m.domain!=="fully_opaque_pixels"||
     !foundationAppearanceMetricsValid(m.overall,4*request.size**2)||
     !Array.isArray(m.views)||m.views.length!==4||
     m.views.some((v,i)=>v.direction!==foundationExtrusionOrder[i]||!foundationAppearanceMetricsValid(v,request.size**2))||
     m.views.reduce((sum,v)=>sum+v.opaque_pixels,0)!==m.overall.opaque_pixels||
     m.views.reduce((sum,v)=>sum+v.changed_pixels,0)!==m.overall.changed_pixels)
    throw Error("Recibo de comparação incompatível.");
}
async function foundationAppearanceCompare(){
  if(!foundationAppearanceCompareSupported(foundationAssemblyCaps))return;
  return foundationCall(async check=>{
    const cap=foundationAssemblyCaps,request=foundationAssemblyRequest();
    foundationAppearanceCompareClear();
    foundationMessage("Comparando iluminação e materiais na mesma malha...");
    const result=await api("foundation-appearance-comparison",request);
    check();foundationAppearanceCompareValidate(result,request,cap);
    foundationAssemblyShow(result.applied);
    foundationAppearanceComparison=result;
    $("foundationAppearanceBefore").src="data:image/png;base64,"+result.baseline.atlas.base64;
    $("foundationAppearanceAfter").src="data:image/png;base64,"+result.applied.atlas.base64;
    const summary=v=>v.opaque_pixels?
      (100*v.changed_fraction).toFixed(1)+"% de pixels alterados · ΔRGB médio "+v.mean_absolute_rgb_delta.toFixed(2)+
      " · luminância "+v.baseline_mean_luma.toFixed(1)+" → "+v.applied_mean_luma.toFixed(1):
      "sem pixels totalmente opacos; métricas indisponíveis";
    $("foundationAppearanceMetrics").textContent="Alpha idêntico. "+summary(result.metrics.overall)+"\n"+
      result.metrics.views.map(v=>v.direction+": "+summary(v)).join("\n");
    $("foundationAppearanceComparison").hidden=false;
    $("foundationAppearanceReport").disabled=false;
    foundationMessage("Comparação concluída; revisão artística necessária.");
  });
}
$("foundationAppearanceCompare").addEventListener("click",foundationAppearanceCompare);
$("foundationAppearanceReport").addEventListener("click",()=>{
  const r=foundationAppearanceComparison;if(!r)return;
  const report={contract:r.contract,request:r.applied.request,metrics:r.metrics,
    baseline_recipe_sha256:r.baseline.recipe_sha256,baseline_atlas_sha256:r.baseline.atlas.sha256,
    applied_recipe_sha256:r.applied.assembly.recipe_sha256,applied_atlas_sha256:r.applied.atlas.sha256,
    status:r.status,art_approved:false,training_approved:false,runtime_promotion:false};
  downloadBlob(jsonBlob(report),"appearance-comparison-"+r.applied.assembly.recipe_sha256.slice(0,12)+".json");
});


// Catalog presets are expanded into the existing editable appearance fields.
function assemblyPresetOptions(cap,kind){
  if(!assemblyAppearanceSupported(cap)||cap.presets?.contract!=="A7_FOUNDATION_APPEARANCE_PRESETS_V1"||
     !["lighting","material"].includes(kind))return [];
  const entries=cap.presets[kind],spec=kind==="lighting"?assemblyLightSpec:assemblyProfileSpecFor(cap);
  if(!Array.isArray(entries)||!entries.length||entries.length>64)return [];
  const ids=new Set();
  try{
    for(const e of entries){
      if(!e||typeof e.id!=="string"||!/^[a-z][a-z0-9_]{0,63}$/.test(e.id)||ids.has(e.id)||
         typeof e.label!=="string"||!e.label.trim()||e.label.length>100||
         !e.values||typeof e.values!=="object"||Array.isArray(e.values)||
         Object.keys(e.values).some(k=>!Object.hasOwn(spec,k)))return [];
      ids.add(e.id);
      const raw=Object.fromEntries(Object.entries(e.values).map(([k,v])=>{
        if(k==="mossColor"){
          if(!Array.isArray(v)||v.length!==3||v.some(n=>!Number.isInteger(n)||n<0||n>255))throw Error("RGB");
          return [k,"#"+v.map(n=>n.toString(16).padStart(2,"0")).join("")];
        }
        return [k,Array.isArray(v)?v.join(","):String(v)];
      }));
      if(!assemblySame(assemblyAppearanceRead(raw,spec),e.values))return [];
    }
  }catch{return [];}
  return entries;
}
function assemblyPresetControls(kind){
  const prefix=kind==="lighting"?"foundationAssemblyLightPreset":"foundationAssemblyMaterialPreset";
  return [$(prefix),$(prefix+"Apply")];
}
function assemblyPresetUpdate(kind){
  const [select,button]=assemblyPresetControls(kind);
  const entries=assemblyPresetOptions(foundationAssemblyCaps,kind);
  select.disabled=!entries.length;
  button.disabled=!entries.some(p=>p.id===select.value);
}
function assemblyPresetConfigure(){
  for(const kind of ["lighting","material"]){
    const [select]=assemblyPresetControls(kind),entries=assemblyPresetOptions(foundationAssemblyCaps,kind);
    options(select,["",...entries.map(p=>p.id)]);
    select.options[0].textContent=entries.length?"Escolher preset":"Presets indisponíveis";
    for(let i=0;i<entries.length;i++)select.options[i+1].textContent=entries[i].label;
    assemblyPresetUpdate(kind);
  }
}
function assemblyPresetApply(kind){
  if(foundationBusy)return;
  const [select]=assemblyPresetControls(kind);
  const preset=assemblyPresetOptions(foundationAssemblyCaps,kind).find(p=>p.id===select.value);
  if(!preset||(kind==="material"&&!assemblySelected()))return;
  assemblyPresetApplyValues(kind,foundationClone(preset.values));
  select.value="";assemblyPresetUpdate(kind);
  foundationMessage("Preset aplicado: "+preset.label+". Ajuste os campos e renderize quando quiser.");
}
function assemblyPresetApplyValues(kind,values){
  const lighting=kind==="lighting";
  // Reuse the regular application path; the recipe never stores a preset identifier.
  if(lighting){
    $("foundationAssemblyLightEnabled").checked=true;
    assemblyAppearanceBuild("foundationAssemblyLightControls",assemblyLightSpec,values);
  }else{
    $("foundationAssemblyMaterialEnabled").checked=true;
    if(assemblyHasRelief(assemblySelected()?.material_profile)&&!assemblyReliefSupported(foundationAssemblyCaps))
      throw Error("Servidor sem microrrelevo; perfil preservado.");
    if(assemblyHasRelief(values)&&!assemblyReliefSupported(foundationAssemblyCaps))
      throw Error("Microrrelevo indisponível neste servidor.");
    assemblyAppearanceBuild("foundationAssemblyMaterialControls",assemblyProfileSpecFor(foundationAssemblyCaps),values);
  }
  assemblyAppearanceApply(lighting);
}
for(const kind of ["lighting","material"]){
  const [select,button]=assemblyPresetControls(kind);
  select.addEventListener("change",()=>assemblyPresetUpdate(kind));
  button.addEventListener("click",()=>assemblyAction(()=>assemblyPresetApply(kind)));
}


// Portable personal appearance library, independent of scene drafts and credentials.
const ASSEMBLY_LIBRARY_CONTRACT="A7_FOUNDATION_APPEARANCE_LIBRARY_V1";
const ASSEMBLY_LIBRARY_LIMIT=64,ASSEMBLY_LIBRARY_BYTES=256*1024;
let assemblyLibraryData=null,assemblyLibraryError="";
function assemblyLibraryEmpty(){
  return {contract:ASSEMBLY_LIBRARY_CONTRACT,lighting:[],material:[]};
}
function assemblyLibraryValidate(data,cap){
  if(!assemblyAppearanceSupported(cap)||!data||typeof data!=="object"||Array.isArray(data)||
     Object.keys(data).sort().join(",")!=="contract,lighting,material"||
     data.contract!==ASSEMBLY_LIBRARY_CONTRACT)throw Error("Contrato de biblioteca incompatível.");
  for(const kind of ["lighting","material"]){
    const entries=data[kind];
    if(!Array.isArray(entries)||entries.length>ASSEMBLY_LIBRARY_LIMIT)throw Error("Limite de 64 acabamentos por tipo.");
    const names=new Set();
    for(const e of entries){
      if(!e||typeof e!=="object"||Array.isArray(e)||Object.keys(e).sort().join(",")!=="id,label,values"||
         typeof e.id!=="string"||!/^custom_[1-9][0-9]{0,8}$/.test(e.id)||
         typeof e.label!=="string"||e.label!==e.label.trim()||!e.label||e.label.length>100||
         /[\u0000-\u001f\u007f]/.test(e.label))throw Error("Entrada de biblioteca inválida.");
      const name=e.label.normalize("NFC").toLowerCase();
      if(names.has(name))throw Error("Nome de acabamento duplicado.");
      names.add(name);
    }
    // Reuse the full native-domain preset validator, without mixing catalogs.
    const probe={...cap,presets:{contract:"A7_FOUNDATION_APPEARANCE_PRESETS_V1",[kind]:entries}};
    if(entries.length&&assemblyPresetOptions(probe,kind).length!==entries.length)
      throw Error("Parâmetros de aparência inválidos.");
  }
  return foundationClone(data);
}
function assemblyLibraryParse(raw,cap){
  if(typeof raw!=="string"||new TextEncoder().encode(raw).length>ASSEMBLY_LIBRARY_BYTES)
    throw Error("Biblioteca excede 256 KiB ou não é texto.");
  return assemblyLibraryValidate(JSON.parse(raw),cap);
}
function assemblyLibraryUpsert(data,kind,label,values,replace=false){
  if(!["lighting","material"].includes(kind))throw Error("Tipo inválido.");
  label=label.trim().normalize("NFC");
  if(!label||label.length>100||/[\u0000-\u001f\u007f]/.test(label))throw Error("Informe um nome válido de até 100 caracteres.");
  const next=foundationClone(data),entries=next[kind];
  const existing=entries.find(e=>e.label.normalize("NFC").toLowerCase()===label.toLowerCase());
  if(existing){
    if(!replace)throw Error("Já existe acabamento com esse nome.");
    existing.label=label;existing.values=foundationClone(values);
  }else{
    if(entries.length>=ASSEMBLY_LIBRARY_LIMIT)throw Error("Limite de acabamentos atingido.");
    let n=1;while(entries.some(e=>e.id==="custom_"+n))n++;
    entries.push({id:"custom_"+n,label,values:foundationClone(values)});
  }
  return next;
}
function assemblyLibraryStorageKey(){
  return "a7:foundation-appearance-library:v1:"+document.querySelector('meta[name="a7-api-base"]').content;
}
function assemblyLibraryRead(){
  const raw=localStorage.getItem(assemblyLibraryStorageKey());
  return raw===null?assemblyLibraryEmpty():assemblyLibraryParse(raw,foundationAssemblyCaps);
}
function assemblyLibraryWrite(data){
  const checked=assemblyLibraryValidate(data,foundationAssemblyCaps),raw=JSON.stringify(checked);
  if(new TextEncoder().encode(raw).length>ASSEMBLY_LIBRARY_BYTES)throw Error("Biblioteca excede 256 KiB.");
  const key=assemblyLibraryStorageKey();
  localStorage.setItem(key,raw);
  if(localStorage.getItem(key)!==raw)throw Error("Não foi possível confirmar a gravação.");
  return checked;
}
function assemblyLibraryKind(){return $("foundationAssemblyLibraryKind").value;}
function assemblyLibraryCurrent(){
  return assemblyLibraryKind()==="lighting"?assemblyLighting:assemblySelected()?.material_profile;
}
function assemblyLibraryUpdate(){
  const active=!!foundationCaps&&!foundationBusy&&assemblyAppearanceSupported(foundationAssemblyCaps);
  const kind=assemblyLibraryKind(),select=$("foundationAssemblyLibraryEntries");
  const selected=assemblyLibraryData?.[kind]?.some(e=>e.id===select.value);
  $("foundationAssemblyLibraryFields").disabled=!active;
  $("foundationAssemblyLibrarySave").disabled=!active||!assemblyLibraryData||assemblyLibraryCurrent()===undefined;
  $("foundationAssemblyLibraryApply").disabled=!active||!selected||(kind==="material"&&!assemblySelected());
  $("foundationAssemblyLibraryDelete").disabled=!active||!selected;
  $("foundationAssemblyLibraryExport").disabled=!active||!assemblyLibraryData;
  $("foundationAssemblyLibraryStatus").textContent=assemblyLibraryError||
    (assemblyLibraryData?assemblyLibraryData.lighting.length+" iluminações · "+assemblyLibraryData.material.length+" materiais locais":
      "Conecte-se a um servidor compatível.");
}
function assemblyLibraryRefresh(){
  const select=$("foundationAssemblyLibraryEntries"),previous=select.value;
  assemblyLibraryData=null;assemblyLibraryError="";
  if(assemblyAppearanceSupported(foundationAssemblyCaps)){
    try{assemblyLibraryData=assemblyLibraryRead();}
    catch(e){assemblyLibraryError="Biblioteca não carregada: "+e.message+". Importe uma cópia válida para recuperar.";}
  }
  const entries=assemblyLibraryData?.[assemblyLibraryKind()]??[];
  options(select,["",...entries.map(e=>e.id)]);
  select.options[0].textContent="Escolher acabamento";
  for(let i=0;i<entries.length;i++)select.options[i+1].textContent=entries[i].label;
  select.value=entries.some(e=>e.id===previous)?previous:"";
  assemblyLibraryUpdate();
}
function assemblyLibraryReady(){
  return !foundationBusy&&assemblyAppearanceSupported(foundationAssemblyCaps);
}
function assemblyLibrarySave(){
  if(!assemblyLibraryReady())return;
  const kind=assemblyLibraryKind(),values=assemblyLibraryCurrent();
  if(values===undefined)throw Error("Aplique uma aparência explícita antes de salvar.");
  const label=$("foundationAssemblyLibraryName").value.trim().normalize("NFC"),data=assemblyLibraryRead();
  const exists=data[kind].some(e=>e.label.normalize("NFC").toLowerCase()===label.toLowerCase());
  if(exists&&!window.confirm("Substituir acabamento personalizado com esse nome?"))return;
  assemblyLibraryWrite(assemblyLibraryUpsert(data,kind,label,values,exists));
  assemblyLibraryRefresh();foundationMessage("Acabamento personalizado salvo neste navegador.");
}
function assemblyLibraryApply(){
  if(!assemblyLibraryReady())return;
  const kind=assemblyLibraryKind(),id=$("foundationAssemblyLibraryEntries").value;
  const entry=assemblyLibraryRead()[kind].find(e=>e.id===id);
  if(!entry)throw Error("Acabamento não encontrado; atualize a biblioteca.");
  if(kind==="material"&&!assemblySelected())throw Error("Selecione uma peça.");
  assemblyPresetApplyValues(kind,foundationClone(entry.values));
  foundationMessage("Acabamento aplicado: "+entry.label+". Renderize para revisar.");
}
function assemblyLibraryDelete(){
  if(!assemblyLibraryReady())return;
  const kind=assemblyLibraryKind(),id=$("foundationAssemblyLibraryEntries").value,data=assemblyLibraryRead();
  if(!data[kind].some(e=>e.id===id))throw Error("Acabamento não encontrado.");
  if(!window.confirm("Excluir somente este acabamento da biblioteca local?"))return;
  data[kind]=data[kind].filter(e=>e.id!==id);
  assemblyLibraryWrite(data);assemblyLibraryRefresh();
  foundationMessage("Acabamento removido; montagens já aplicadas permanecem intactas.");
}
function assemblyLibraryExport(){
  if(!assemblyLibraryReady())return;
  downloadBlob(jsonBlob(assemblyLibraryRead()),"a7-appearance-library.json");
}
$("foundationAssemblyLibraryKind").addEventListener("change",()=>{
  $("foundationAssemblyLibraryEntries").value="";assemblyLibraryRefresh();
});
$("foundationAssemblyLibraryEntries").addEventListener("change",assemblyLibraryUpdate);
$("foundationAssemblyLibrarySave").addEventListener("click",()=>assemblyAction(assemblyLibrarySave));
$("foundationAssemblyLibraryApply").addEventListener("click",()=>assemblyAction(assemblyLibraryApply));
$("foundationAssemblyLibraryDelete").addEventListener("click",()=>assemblyAction(assemblyLibraryDelete));
$("foundationAssemblyLibraryExport").addEventListener("click",()=>assemblyAction(assemblyLibraryExport));
$("foundationAssemblyLibraryImport").addEventListener("change",()=>foundationCall(async check=>{
  const field=$("foundationAssemblyLibraryImport"),file=field.files[0];
  try{
    if(!file)return;
    if(file.size>ASSEMBLY_LIBRARY_BYTES)throw Error("Biblioteca excede 256 KiB.");
    const raw=await file.text();check();
    const data=assemblyLibraryParse(raw,foundationAssemblyCaps);
    if(!window.confirm("Substituir toda a biblioteca local por "+data.lighting.length+" iluminações e "+data.material.length+" materiais?"))return;
    assemblyLibraryWrite(data);assemblyLibraryRefresh();
    foundationMessage("Biblioteca importada. A montagem aberta não foi alterada.");
  }finally{field.value="";}
}));
window.addEventListener("storage",event=>{
  if(event.key===assemblyLibraryStorageKey()&&!foundationBusy)assemblyLibraryRefresh();
});

/* Graphics Core: UI only; rendering and validation are server-side. */
let graphicsResult=null, graphicsBusy=false, graphicsEnabled=false, graphicsRevision=0;
let graphicsMountEnabled=false, graphicsSerial=0;
const graphicsHistory=[];
function graphicsControls(){
  $("graphicsMount").disabled=graphicsBusy||!graphicsMountEnabled;
  $("graphicsSource").disabled=graphicsBusy||!graphicsResult;
  $("graphicsHistory").disabled=graphicsBusy||!graphicsHistory.length;
  $("graphicsRestore").disabled=$("graphicsHistory").disabled;
  $("graphicsExample").disabled=graphicsBusy||!graphicsEnabled;
  $("graphicsRender").disabled=graphicsBusy||!graphicsEnabled;
  $("graphicsDownload").disabled=graphicsBusy||!graphicsResult;
}
function graphicsInvalidate(){
  graphicsRevision++;
  graphicsResult=null;
  $("graphicsImage").hidden=true;
  $("graphicsImage").removeAttribute("src");
  graphicsControls();
}
function graphicsConfigure(value){
  graphicsHistory.length=0;
  $("graphicsHistory").replaceChildren();
  $("graphicsBefore").removeAttribute("src");
  $("graphicsBefore").hidden=true;
  graphicsMountEnabled=value?.editableAttachment===true && value.pathBackendAvailable===true;
  graphicsInvalidate();
  graphicsEnabled=Boolean(value?.pathBackendAvailable);
  $("graphicsStatus").textContent=graphicsEnabled?"Skia CPU disponível · "+value.skiaVersion:
    "Backend opcional indisponível. Consulte docs/GRAPHICS_CORE.md.";
  graphicsControls();
}
function graphicsEdit(){
  graphicsInvalidate();
  let angle;
  try{
    const request=JSON.parse($("graphicsRecipe").value);
    if(request?.schema==="A7_GRAPHICS_ATTACHMENT_V1")angle=request.pose?.rotation_deg;
  }catch{/* Allow incomplete edits until validation. */}
  $("graphicsPose").hidden=!Number.isFinite(angle);
  $("graphicsAngle").value=Number.isFinite(angle)?angle:"";
  $("graphicsStatus").textContent="Alterações pendentes de validação.";
}
function graphicsLoad(source){
  $("graphicsRecipe").value=source;
  graphicsEdit();
}
$("graphicsRecipe").addEventListener("input",graphicsEdit);
$("graphicsAngle").addEventListener("input",()=>{
  graphicsInvalidate();
  const angle=$("graphicsAngle").valueAsNumber;
  if(!Number.isFinite(angle))return;
  const request=JSON.parse($("graphicsRecipe").value);
  request.pose.rotation_deg=angle;
  $("graphicsRecipe").value=JSON.stringify(request,null,2);
  $("graphicsStatus").textContent="Pose alterada. Renderize para revisar.";
});
$("graphicsFile").addEventListener("change",async()=>{
  const file=$("graphicsFile").files[0], revision=graphicsRevision;
  $("graphicsFile").value="";
  if(!file)return;
  try{
    if(file.size>1048576)throw Error("O arquivo excede 1 MiB.");
    const source=await file.text();
    JSON.parse(source);
    if(revision===graphicsRevision)graphicsLoad(source);
  }catch(e){$("graphicsStatus").textContent=e.message;}
});
function graphicsCompare(){
  const previous=graphicsHistory.find(item=>item.id===$("graphicsHistory").value);
  $("graphicsBefore").hidden=!previous;
  if(previous)$("graphicsBefore").src=previous.url;
  for(const id of ["graphicsBefore","graphicsImage"]){
    const scale=$("graphicsScale").value;
    if(scale==="0")$(id).removeAttribute("width");
    else $(id).width=Number(scale);
  }
}
$("graphicsHistory").addEventListener("change",graphicsCompare);
$("graphicsScale").addEventListener("change",graphicsCompare);
bind("graphicsRestore",()=>{
  const previous=graphicsHistory.find(item=>item.id===$("graphicsHistory").value);
  if(previous)graphicsLoad(previous.source);
});
$("token").addEventListener("input",()=>graphicsConfigure(null));
async function graphicsAction(fn){
  if(graphicsBusy||!graphicsEnabled)return;
  graphicsBusy=true;
  const revision=graphicsRevision, token=$("token").value;
  graphicsControls();
  try{
    await fn(()=>{if(revision!==graphicsRevision||token!==$("token").value)
      throw Error("Receita ou conexão alterada durante a operação.");});
  }catch(e){$("graphicsStatus").textContent=e.message;}
  finally{graphicsBusy=false;graphicsControls();}
}
function graphicsExample(mount){
  return graphicsAction(async check=>{
    const scene=await api("graphics-example");check();
    const request=mount?{schema:"A7_GRAPHICS_ATTACHMENT_V1",scene,
      parent_layers:["steel","inlay","curl_left","curl_right"],
      child_layers:["crystal","facet_a","facet_b","facet_c"],
      socket:[0.5,0.49],plug:[0.5,0.5],pose:{rotation_deg:12,translation:[0,0]}}:scene;
    graphicsLoad(JSON.stringify(request,null,2));
  });
}
bind("graphicsExample",()=>graphicsExample(false));
bind("graphicsMount",()=>graphicsExample(true));
bind("graphicsRender",()=>graphicsAction(async check=>{
  graphicsResult=null;$("graphicsImage").hidden=true;graphicsControls();
  const source=$("graphicsRecipe").value, request=JSON.parse(source);
  const mount=request?.schema==="A7_GRAPHICS_ATTACHMENT_V1";
  if(mount&&!graphicsMountEnabled)throw Error("Servidor sem suporte a encaixes editáveis.");
  if(mount&&!Number.isFinite($("graphicsAngle").valueAsNumber))throw Error("Informe a rotação.");
  const value=await api(mount?"graphics-attachment-preview":"graphics-preview",request);check();
  if(value.status!=="review_required"||value.art_approved!==false||
     value.training_approved!==false||value.runtime_promotion!==false||
     !value.alpha_bbox||!value.image?.png_base64|| (mount&&!value.attachment?.request))
    throw Error("Prévia vazia ou resposta incompatível.");
  const url="data:image/png;base64,"+value.image.png_base64;
  const item={id:String(++graphicsSerial),source,url,hash:value.recipe_sha256};
  graphicsHistory.unshift(item);
  if(graphicsHistory.length>12)graphicsHistory.pop();
  $("graphicsHistory").replaceChildren(...graphicsHistory.map(row=>
    new Option("Revisão "+row.id+" · "+row.hash.slice(0,10),row.id)));
  $("graphicsHistory").selectedIndex=graphicsHistory.length>1?1:0;
  graphicsResult=value;
  $("graphicsImage").src=url;
  $("graphicsImage").hidden=false;
  graphicsCompare();
  $("graphicsStatus").textContent="Prévia "+item.id+" · revisão artística necessária · "+value.image.sha256;
}));
bind("graphicsSource",()=>{
  if(graphicsResult)downloadBlob(new Blob([graphicsHistory[0].source],{type:"application/json"}),
    "a7-graphics-"+(graphicsResult.attachment?.request_sha256||graphicsResult.recipe_sha256).slice(0,12)+".json");
});
bind("graphicsDownload",()=>{
  if(graphicsResult)downloadBlob(volumeArtifactBlob({...graphicsResult.image,base64:graphicsResult.image.png_base64}),"a7-graphics-preview.png");
});


// Independent surface/light inspector. All previews are server-rendered.
const GM_SURFACES=["A7_GRAPHICS_SURFACES_V1","A7_GRAPHICS_SURFACES_V2","A7_GRAPHICS_SURFACES_V3"];
const GM_LIGHT="A7_GRAPHICS_LIGHTING_V1";
const GM_LABELS={beauty:"Beauty original",lit:"Iluminação de diagnóstico",albedo:"Albedo",
  normal:"Normais",height:"Altura (16 bits)",emissive:"Emissão",coverage:"Cobertura",
  part_ids:"IDs de partes",material_ids:"IDs de materiais",camera_depth:"Profundidade de câmera"};
let gmEnabled=false,gmBusy=false,gmRevision=0,gmResult=null,gmSchemas=[],gmBundleEnabled=false;
const gmMessage=s=>{$("gmStatus").textContent=s;};
function gmInvalidate(){
  gmRevision++;gmResult=null;$("gmResult").hidden=true;
  for(const id of ["gmLeftImage","gmRightImage"])$(id).removeAttribute("src");
  $("gmManifest").textContent="";
  $("gmDownloadBundle").disabled=true;
}
function gmButtons(){
  $("gmInputs").disabled=!gmEnabled||gmBusy;
  $("gmRender").disabled=!gmEnabled||gmBusy||!$("gmRecipe").value.trim();
  $("gmDownloadBundle").disabled=!gmEnabled||gmBusy||!gmBundleEnabled||!gmResult;
}
function gmConfigure(surface,lighting,bundle){
  gmBundleEnabled=bundle?.available===true&&bundle.schema==="A7_GRAPHICS_REVIEW_BUNDLE_V1"&&bundle.requiresPreviewHashes===true;
  gmInvalidate();
  gmEnabled=surface?.available===true&&lighting?.available===true&&
    lighting.inspectionSchema==="A7_GRAPHICS_LIGHTING_INSPECTION_V1";
  gmSchemas=surface?.supportedSchemas||[];
  $("gmControls").replaceChildren();
  gmMessage(gmEnabled?"Skia CPU conectado. Carregue um estudo ou abra uma receita.":
    "Inspetor indisponível neste servidor. É necessário Skia e a API de inspeção.");
  gmButtons();
  if(gmEnabled&&$("gmRecipe").value.trim())gmRebuild();
}
function gmParse(){
  const value=JSON.parse($("gmRecipe").value);
  const surface=value?.schema===GM_LIGHT?value.surface:value;
  if(!GM_SURFACES.includes(surface?.schema)||!gmSchemas.includes(surface.schema)||
     !surface.scene||!surface.surfaces||typeof surface.surfaces!=="object"||
     Array.isArray(surface.surfaces))throw Error("Receita de superfícies incompatível.");
  return value;
}
function gmSurface(r){return r.schema===GM_LIGHT?r.surface:r;}
function gmDefaultLight(){
  return {ambient:{rgb:[255,255,255],intensity:.25},
    lights:[{kind:"directional",direction:[-.5,-.5,1],rgb:[255,245,230],intensity:.8}],
    default_material:{roughness:.6,metallic:0,specular:.5},materials:{},exposure:0};
}
function gmSet(r){
  $("gmRecipe").value=JSON.stringify(r,null,2);
  gmInvalidate();gmMessage("Alterações pendentes. Renderize para revisar.");gmButtons();gmRebuild();
}
function gmEdit(fn){
  try{const r=gmParse();fn(r);gmSet(r);}
  catch(e){gmMessage(e.message);gmRebuild(false);}
}
function gmField(parent,label,value,min,max,step,change){
  const l=document.createElement("label"),i=document.createElement("input");
  l.textContent=label;i.type="number";i.min=min;i.max=max;i.step=step;i.value=value;
  i.addEventListener("change",()=>{
    const v=i.valueAsNumber;
    if(!Number.isFinite(v)||v<min||v>max||(step===1&&!Number.isInteger(v))){
      i.value=value;gmMessage("Valor inválido: "+label);return;
    }
    gmEdit(r=>change(r,v));
  });
  l.append(i);parent.append(l);
}
function gmColor(parent,label,value,change){
  const l=document.createElement("label"),i=document.createElement("input");
  l.textContent=label;i.type="color";
  if(!Array.isArray(value)||value.length!==3||value.some(v=>!Number.isInteger(v)||v<0||v>255))
    throw Error("RGB inválido no JSON.");
  i.value="#"+value.map(v=>v.toString(16).padStart(2,"0")).join("");
  i.addEventListener("change",()=>gmEdit(r=>change(r,[1,3,5].map(n=>parseInt(i.value.slice(n,n+2),16)))));
  l.append(i);parent.append(l);
}
function gmGroup(parent,label){
  const f=document.createElement("fieldset"),title=document.createElement("legend"),grid=document.createElement("div");
  title.textContent=label;grid.className="fields";f.append(title,grid);parent.append(f);return grid;
}
function gmAddButton(parent,label,fn,disabled=false){
  const b=document.createElement("button");b.type="button";b.textContent=label;b.disabled=disabled;
  b.addEventListener("click",()=>gmEdit(fn));parent.append(b);
}
function gmRebuild(showError=true){
  const node=$("gmControls");node.replaceChildren();
  if(!gmEnabled||!$("gmRecipe").value.trim())return;
  try{
    const r=gmParse(),surface=gmSurface(r);
    const grid=gmGroup(node,"Superfícies");
    gmField(grid,"Resolução (px)",surface.scene.size,32,1024,1,(a,v)=>gmSurface(a).scene.size=v);
    for(const [id,spec] of Object.entries(surface.surfaces)){
      if(spec.texture){
        const g=gmGroup(node,id+" · "+spec.material+" · pigmento");
        gmField(g,"Intensidade",spec.texture.strength,0,1,.01,(a,v)=>gmSurface(a).surfaces[id].texture.strength=v);
        gmColor(g,"Pigmento A",spec.texture.low_rgb,(a,v)=>gmSurface(a).surfaces[id].texture.low_rgb=v);
        gmColor(g,"Pigmento B",spec.texture.high_rgb,(a,v)=>gmSurface(a).surfaces[id].texture.high_rgb=v);
      }
    }
    if(r.schema!==GM_LIGHT){
      const b=document.createElement("button");b.type="button";b.textContent="Adicionar iluminação de diagnóstico";
      b.addEventListener("click",()=>{
        try{gmSet({schema:GM_LIGHT,surface:gmParse(),lighting:gmDefaultLight()});}
        catch(e){gmMessage(e.message);}
      });node.append(b);
      return;
    }
    const l=r.lighting;
    if(!l||!Array.isArray(l.lights)||!l.ambient||!l.default_material||!l.materials)
      throw Error("Configuração de iluminação incompleta.");
    const ambient=gmGroup(node,"Ambiente e exposição");
    gmColor(ambient,"Cor ambiente",l.ambient.rgb,(a,v)=>a.lighting.ambient.rgb=v);
    gmField(ambient,"Intensidade ambiente",l.ambient.intensity,0,2,.01,(a,v)=>a.lighting.ambient.intensity=v);
    gmField(ambient,"Exposição (EV)",l.exposure,-4,4,.1,(a,v)=>a.lighting.exposure=v);
    l.lights.forEach((source,index)=>{
      const g=gmGroup(node,"Luz "+(index+1)+" · "+source.kind);
      gmColor(g,"Cor",source.rgb,(a,v)=>a.lighting.lights[index].rgb=v);
      gmField(g,"Intensidade",source.intensity,0,8,.01,(a,v)=>a.lighting.lights[index].intensity=v);
      const point=source.kind==="point",key=point?"position":"direction",limit=point?20:1;
      if(!Array.isArray(source[key])||source[key].length!==3)throw Error("Vetor de luz inválido.");
      for(let k=0;k<3;k++)gmField(g,["X","Y","Z"][k],source[key][k],-limit,limit,.01,
        (a,v)=>a.lighting.lights[index][key][k]=v);
      if(point)gmField(g,"Alcance",source.range,.01,40,.01,(a,v)=>a.lighting.lights[index].range=v);
      gmAddButton(g,"Remover luz",a=>a.lighting.lights.splice(index,1));
    });
    gmAddButton(node,"Adicionar luz direcional",a=>a.lighting.lights.push(
      {kind:"directional",rgb:[255,255,255],intensity:1,direction:[-.5,-.5,1]}),l.lights.length>=8);
    gmAddButton(node,"Adicionar luz pontual",a=>a.lighting.lights.push(
      {kind:"point",rgb:[255,255,255],intensity:1,position:[.5,.5,1.5],range:1.5}),l.lights.length>=8);
    for(const name of [null,...new Set(Object.values(surface.surfaces).map(s=>s.material))]){
      const override=name!==null&&Object.hasOwn(l.materials,name);
      const spec=override?l.materials[name]:l.default_material;
      const g=gmGroup(node,name===null?"Material padrão":name+(override?" · personalizado":" · padrão"));
      for(const [key,label,min] of [["roughness","Rugosidade",.04],["metallic","Metalicidade",0],["specular","Especular",0]]){
        gmField(g,label,spec[key],min,1,.01,(a,v)=>{
          const settings=a.lighting;
          if(name===null)settings.default_material[key]=v;
          else {
            const next={...(Object.hasOwn(settings.materials,name)?settings.materials[name]:settings.default_material),[key]:v};
            Object.defineProperty(settings.materials,name,{value:next,enumerable:true,writable:true,configurable:true});
          }
        });
      }
      if(override)gmAddButton(g,"Restaurar material padrão",a=>delete a.lighting.materials[name]);
    }
  }catch(e){node.replaceChildren();if(showError)gmMessage(e.message);}
}
async function gmAction(fn){
  if(!gmEnabled||gmBusy)return;
  gmBusy=true;const revision=gmRevision,token=$("token").value;gmButtons();
  try{await fn(()=>{if(revision!==gmRevision||token!==$("token").value)
    throw Error("Receita ou conexão alterada; resultado descartado.");});}
  catch(e){if(revision===gmRevision)gmMessage(e.message);}
  finally{gmBusy=false;gmButtons();}
}
function gmShow(){
  if(!gmResult)return;
  for(const side of ["Left","Right"]){
    const key=$("gm"+side).value,p=gmResult.images[key];
    $("gm"+side+"Image").src="data:image/png;base64,"+p.png_base64;
    $("gm"+side+"Info").textContent=(GM_LABELS[key]||key)+" · "+p.format+" · "+p.bytes+" bytes · "+p.sha256.slice(0,12);
  }
}
function gmAccept(v,lit){
  const manifest=lit?v.manifest.surface_manifest:v.manifest;
  const report=v.manifest;
  if(lit&&v.schema!=="A7_GRAPHICS_LIGHTING_INSPECTION_V1")throw Error("Contrato de inspeção incompatível.");
  for(const m of [report,manifest])if(m.status!=="review_required"||m.art_approved!==false||
      m.training_approved!==false||m.runtime_promotion!==false)throw Error("Recibo incompatível.");
  const images={};
  for(const [key,meta] of Object.entries(manifest.channels)){
    if(meta.available){
      const png=v.images[key]?.png_base64;
      if(typeof png!=="string"||!png||!Number.isInteger(meta.bytes)||!meta.sha256)
        throw Error("Canal incompleto: "+key);
      images[key]={...meta,png_base64:png};
    }
  }
  if(lit){
    const p=v.images.lit;
    if(!p?.png_base64||p.sha256!==report.image.sha256||p.bytes!==report.image.bytes)
      throw Error("Prévia iluminada incompleta.");
    images.lit={...p};
  }
  if(!images.beauty||!images.albedo)throw Error("Mapas essenciais ausentes.");
  gmResult={images,manifest:report,recipe:v.recipe};
  for(const side of ["Left","Right"]){
    const select=$("gm"+side);
    select.replaceChildren(...Object.keys(images).map(k=>new Option(GM_LABELS[k]||k,k)));
    select.value=side==="Left"?"beauty":lit?"lit":"albedo";
  }
  $("gmUnavailable").textContent=Object.entries(manifest.channels).filter(([,m])=>!m.available)
    .map(([k,m])=>(GM_LABELS[k]||k)+": indisponível ("+m.reason+")").join(" · ");
  $("gmManifest").textContent=JSON.stringify(report,null,2);
  $("gmResult").hidden=false;gmShow();gmButtons();
  gmMessage("Prévia gerada pelo servidor · "+manifest.size.join(" × ")+" px · revisão necessária.");
}
$("gmRecipe").addEventListener("input",()=>{
  gmInvalidate();$("gmControls").replaceChildren();gmMessage("JSON alterado; atualize os controles ou renderize.");gmButtons();
});
$("gmSync").addEventListener("click",()=>gmRebuild());
$("token").addEventListener("input",()=>gmConfigure(null,null));
bind("gmLoad",()=>gmAction(async check=>{
  const endpoints={lighting:"graphics-lighting-example",surface:"graphics-surface-example",
    relief:"graphics-relief-example",texture:"graphics-texture-example"};
  const r=await api(endpoints[$("gmPreset").value]);check();gmSet(r);
}));
$("gmFile").addEventListener("change",()=>gmAction(async check=>{
  const input=$("gmFile"),file=input.files[0];input.value="";
  if(!file)return;if(file.size>1024*1024)throw Error("Arquivo excede 1 MiB.");
  const r=JSON.parse(await file.text());check();gmSet(r);
}));
bind("gmRender",()=>{
  gmInvalidate();
  return gmAction(async check=>{
    const r=gmParse(),lit=r.schema===GM_LIGHT;
    gmMessage("Renderizando no servidor...");
    const v=await api(lit?"graphics-lighting-inspect":"graphics-surface-passes-preview",r);
    check();gmAccept(v,lit);
  });
});
for(const side of ["Left","Right"]){
  $("gm"+side).addEventListener("change",gmShow);
  bind("gmDownload"+side,()=>{
    if(!gmResult)return;
    const key=$("gm"+side).value,p=gmResult.images[key];
    downloadBlob(volumeArtifactBlob({...p,base64:p.png_base64,media_type:"image/png"}),"a7-"+key+".png");
  });
}
bind("gmDownloadRecipe",()=>{if(gmResult)downloadBlob(jsonBlob(gmResult.recipe),"a7-surface-recipe.json");});
bind("gmDownloadManifest",()=>{if(gmResult)downloadBlob(jsonBlob(gmResult.manifest),"a7-surface-manifest.json");});


bind("gmDownloadBundle",()=>gmAction(async check=>{
  if(!gmBundleEnabled||!gmResult)return;
  const snapshot=gmResult;
  const expected={recipe_sha256:snapshot.manifest.recipe_sha256,
    channels:Object.fromEntries(Object.entries(snapshot.images).map(([key,p])=>[key,p.sha256]))};
  gmMessage("Preparando ZIP e conferindo os hashes da prévia...");
  const v=await api("graphics-bundle",{recipe:snapshot.recipe,expected});check();
  const m=v.manifest,p=v.archive;
  if(m?.schema!=="A7_GRAPHICS_REVIEW_BUNDLE_V1"||m.recipe_sha256!==expected.recipe_sha256||
     m.status!=="review_required"||m.art_approved!==false||m.training_approved!==false||
     m.runtime_promotion!==false||p?.media_type!=="application/zip"||
     !Number.isInteger(p.bytes)||p.bytes<=0||p.bytes>32*1024*1024||
     !/^[0-9a-f]{64}$/.test(p.sha256)||p.name!=="a7-review-"+expected.recipe_sha256.slice(0,12)+".zip")
    throw Error("Recibo ZIP incompatível.");
  for(const [key,sha] of Object.entries(expected.channels))
    if(m.files?.[key+".png"]?.sha256!==sha)throw Error("Canal diverge da prévia: "+key);
  const blob=volumeArtifactBlob(p);
  // Web Crypto is optional in a local non-secure browser context. The server
  // always verifies channel hashes and the decoder always checks byte count.
  if(globalThis.crypto?.subtle){
    const bytes=new Uint8Array(await crypto.subtle.digest("SHA-256",await blob.arrayBuffer()));
    const sha=Array.from(bytes,n=>n.toString(16).padStart(2,"0")).join("");
    check();if(sha!==p.sha256)throw Error("Hash do ZIP não corresponde ao recibo.");
  }
  check();downloadBlob(blob,p.name);
  gmMessage("ZIP preparado · "+p.bytes+" bytes · revisão necessária · "+p.sha256.slice(0,12));
}));


// Graphics effects: bounded server batches, local synchronized playback.
const GEA_CHANNELS=["base","base_relit","effects","effect_emissive","composite","effect_coverage",
  "composite_coverage","occluder_coverage","visible_effect_coverage","visible_effect_emissive"];
const GEA_LABELS={base:"Base original",base_relit:"Base iluminada",effects:"Efeitos",effect_emissive:"Emissão",
  composite:"Composição",effect_coverage:"Cobertura do efeito",composite_coverage:"Cobertura final",
  occluder_coverage:"Máscara de oclusão",visible_effect_coverage:"Cobertura visível",visible_effect_emissive:"Emissão visível"};
const GEA_MAX_BYTES=64*1024*1024;
let geaCaps=null,geaRevision=0,geaBusy=false,geaResult=null,geaTimer=null,geaFrame=0;
const geaMessage=value=>{$("geaStatus").textContent=value;};
function geaPause(){if(geaTimer!==null)clearTimeout(geaTimer);geaTimer=null;}
function geaDispose(result){
  if(result)for(const entry of result.blobs.values())URL.revokeObjectURL(entry.url);
}
function geaClear(){
  geaPause();geaRevision++;
  for(const side of ["Left","Right"])$("gea"+side+"Image").removeAttribute("src");
  geaDispose(geaResult);geaResult=null;$("geaResult").hidden=true;
  $("geaManifest").textContent="";$("geaProgress").value=0;
}
function geaButtons(){
  $("geaInputs").disabled=!geaCaps;
  for(const id of ["geaPreset","geaFile","geaFamily","geaRender"])$(id).disabled=!geaCaps||geaBusy;
  $("geaCancel").disabled=!geaCaps||!geaBusy;
}
function geaConfigure(cap){
  geaClear();
  geaCaps=cap?.available===true&&cap.schema==="A7_GRAPHICS_EFFECT_ANIMATION_V1"&&
    cap.batchSchema==="A7_GRAPHICS_EFFECT_ANIMATION_BATCH_V1"&&
    Array.isArray(cap.families)&&GEA_CHANNELS.every(k=>cap.channels?.includes(k))&&
    Number.isInteger(cap.maxBatchFrames)&&cap.maxBatchFrames>=1&&cap.maxBatchFrames<=4?cap:null;
  options($("geaFamily"),geaCaps?geaCaps.families:[]);
  geaMessage(geaCaps?"Conectado. Carregue um estudo ou clip JSON.":"Prévia animada indisponível neste servidor (requer Skia e API de lote).");
  geaButtons();
}
function geaSet(clip){
  geaClear();$("geaClip").value=JSON.stringify(clip,null,2);geaMessage("Clip carregado. Prepare a animação para revisão.");
}
function geaParse(){
  const clip=JSON.parse($("geaClip").value),e=clip?.effect;
  if(clip?.schema!=="A7_GRAPHICS_EFFECT_ANIMATION_V1"||
    !Number.isInteger(e?.frame_count)||e.frame_count<4||e.frame_count>32||
    !Number.isInteger(e.frame_duration_ms)||e.frame_duration_ms<20||e.frame_duration_ms>1000||
    !Number.isInteger(e.width)||e.width<32||e.width>512||e.width!==e.height||typeof e.loop!=="boolean")
    throw Error("Clip ou dimensões incompatíveis.");
  return clip;
}
async function geaAction(fn){
  if(!geaCaps||geaBusy)return;
  geaBusy=true;const revision=geaRevision,token=$("token").value;
  const check=()=>{if(revision!==geaRevision||token!==$("token").value)throw Error("Resultado obsoleto.");};
  geaButtons();
  try{await fn(check);}
  catch(e){if(revision===geaRevision)geaMessage(e.message);}
  finally{geaBusy=false;geaButtons();}
}
function geaReview(m){
  if(m?.status!=="review_required"||m.art_approved!==false||m.training_approved!==false||m.runtime_promotion!==false)
    throw Error("Recibo de revisão incompatível.");
}
async function geaAccept(entry,index,state,check){
  const m=entry.manifest,c=m?.composition,e=state.clip.effect;
  geaReview(m);geaReview(c);
  if(m.schema!=="A7_GRAPHICS_EFFECT_ANIMATION_FRAME_V1"||c.schema!=="A7_GRAPHICS_EFFECT_COMPOSITION_PREVIEW_V3"||
    m.clip_sha256!==state.hash||m.frame!==index||m.time_ms!==index*e.frame_duration_ms||
    Math.abs(m.time-index/(e.loop?e.frame_count:e.frame_count-1))>1e-12||
    m.size?.[0]!==e.width||m.size?.[1]!==e.height||
    entry.recipe?.schema!=="A7_GRAPHICS_EFFECT_COMPOSITION_V3"||
    Object.keys(entry.images||{}).length!==GEA_CHANNELS.length)
    throw Error("Quadro não corresponde ao clip.");
  const images={};
  for(const key of GEA_CHANNELS){
    const p=entry.images[key],meta=c.channels?.[key],fmt=key.endsWith("_coverage")?"L8":"RGBA8";
    if(!p||!meta||p.path!==key+".png"||p.format!==fmt||meta.format!==fmt||
      p.sha256!==meta.sha256||p.bytes!==meta.bytes||!Number.isInteger(p.bytes)||p.bytes<=0||
      p.bytes>8*1024*1024||!/^[0-9a-f]{64}$/.test(p.sha256)||
      typeof p.png_base64!=="string"||p.png_base64.length!==4*Math.ceil(p.bytes/3))
      throw Error("Canal inválido: "+key);
    const blob=volumeArtifactBlob({...p,base64:p.png_base64,media_type:"image/png"});
    const header=new Uint8Array(await blob.slice(0,33).arrayBuffer());check();
    const view=new DataView(header.buffer);
    if(header.length!==33||view.getUint32(0)!==0x89504e47||view.getUint32(4)!==0x0d0a1a0a||
      view.getUint32(8)!==13||view.getUint32(12)!==0x49484452||
      view.getUint32(16)!==e.width||view.getUint32(20)!==e.height||header[24]!==8||
      header[25]!==(fmt==="L8"?0:6))throw Error("PNG incompatível: "+key);
    if(globalThis.crypto?.subtle){
      const bytes=new Uint8Array(await crypto.subtle.digest("SHA-256",await blob.arrayBuffer()));
      check();
      if(Array.from(bytes,n=>n.toString(16).padStart(2,"0")).join("")!==p.sha256)throw Error("Hash divergente: "+key);
    }
    if(key==="base"||key==="occluder_coverage"){
      if(state.shared[key]&&state.shared[key]!==p.sha256)throw Error("Canal estático mudou durante a sequência.");
      state.shared[key]=p.sha256;
    }
    let saved=state.blobs.get(p.sha256);
    if(!saved){
      if(state.bytes+p.bytes>GEA_MAX_BYTES)throw Error("Cache de prévia excedeu 64 MiB; use resolução menor ou CLI.");
      state.bytes+=p.bytes;saved={blob,url:URL.createObjectURL(blob)};state.blobs.set(p.sha256,saved);
    }else if(saved.blob.size!==p.bytes)throw Error("Recibo duplicado incompatível.");
    images[key]={sha256:p.sha256,bytes:p.bytes,format:fmt,...saved};
  }
  state.frames.push({manifest:m,recipe:entry.recipe,images});
}
function geaShow(){
  if(!geaResult)return;
  const f=geaResult.frames[geaFrame],e=geaResult.clip.effect;
  $("geaSeek").value=geaFrame;
  $("geaTime").textContent=(geaFrame+1)+" / "+e.frame_count+" · "+f.manifest.time_ms+" ms · "+e.width+" × "+e.height+" px";
  for(const side of ["Left","Right"]){
    const key=$("gea"+side).value,p=f.images[key];
    $("gea"+side+"Image").src=p.url;
    $("gea"+side+"Info").textContent=p.format+" · "+p.bytes+" bytes · "+p.sha256.slice(0,12);
  }
  if($("geaManifest").parentElement.open)$("geaManifest").textContent=JSON.stringify(f.manifest,null,2);
}
function geaSchedule(){
  if(!geaResult)return;
  const e=geaResult.clip.effect;
  geaTimer=setTimeout(()=>{
    geaTimer=null;if(!geaResult)return;
    if(geaFrame+1===e.frame_count&&!e.loop)return;
    geaFrame=(geaFrame+1)%e.frame_count;geaShow();geaSchedule();
  },e.frame_duration_ms/Number($("geaSpeed").value));
}
$("token").addEventListener("input",()=>geaConfigure(null));
$("geaClip").addEventListener("input",()=>{geaClear();geaMessage("Clip alterado; prepare novamente.");});
$("geaCancel").addEventListener("click",()=>{geaClear();geaMessage("Carregamento cancelado; o pedido em curso será descartado.");});
bind("geaPreset",()=>geaAction(async check=>{
  const clip=await api("graphics-effect-animation-preset",{family:$("geaFamily").value});check();geaSet(clip);
}));
$("geaFile").addEventListener("change",()=>geaAction(async check=>{
  const input=$("geaFile"),file=input.files[0];input.value="";
  if(!file)return;if(file.size>1024*1024)throw Error("Clip excede 1 MiB.");
  const clip=JSON.parse(await file.text());check();geaSet(clip);
}));
bind("geaRender",()=>{
  if(geaBusy)return;
  geaClear();
  return geaAction(async check=>{
    const clip=geaParse(),e=clip.effect;
    const state={clip,hash:null,frames:[],blobs:new Map(),shared:{},bytes:0};
    $("geaProgress").max=e.frame_count;$("geaProgress").value=0;
    try{
      for(let start=0;start<e.frame_count;){
        // Keep larger canvases within a conservative raw-pixel estimate.
        // Actual response size is still checked by the server.
        const byPixels=Math.max(1,Math.floor(16*1024*1024/(e.width*e.height*28*4/3)));
        const count=Math.min(geaCaps.maxBatchFrames,byPixels,e.frame_count-start);
        geaMessage("Preparando quadros "+(start+1)+"–"+(start+count)+" de "+e.frame_count+"...");
        const batch=await api("graphics-effect-animation-batch",{clip,start,count});check();geaReview(batch);
        if(batch.schema!=="A7_GRAPHICS_EFFECT_ANIMATION_BATCH_V1"||batch.start!==start||batch.count!==count||
          batch.frame_count!==e.frame_count||batch.frame_duration_ms!==e.frame_duration_ms||batch.loop!==e.loop||
          !/^[0-9a-f]{64}$/.test(batch.clip_sha256)||batch.frames?.length!==count||
          (state.hash!==null&&state.hash!==batch.clip_sha256))throw Error("Lote incompatível.");
        state.hash=batch.clip_sha256;
        for(let j=0;j<count;j++){await geaAccept(batch.frames[j],start+j,state,check);check();}
        start+=count;$("geaProgress").value=start;
      }
      check();geaResult=state;geaFrame=0;
      for(const side of ["Left","Right"]){
        $("gea"+side).replaceChildren(...GEA_CHANNELS.map(k=>new Option(GEA_LABELS[k],k)));
        $("gea"+side).value=side==="Left"?"composite":"base_relit";
      }
      $("geaSeek").max=e.frame_count-1;$("geaResult").hidden=false;geaShow();
      geaMessage(e.frame_count+" quadros preparados · "+(state.bytes/1048576).toFixed(2)+" MiB em PNGs únicos · revisão necessária.");
    }catch(err){if(geaResult===state)geaClear();else geaDispose(state);throw err;}
  });
});
bind("geaPlay",()=>{if(!geaResult)return;geaPause();if(geaFrame===geaResult.frames.length-1&&!geaResult.clip.effect.loop){geaFrame=0;geaShow();}geaSchedule();});
bind("geaPause",geaPause);
for(const [id,delta] of [["geaPrev",-1],["geaNext",1]])bind(id,()=>{
  if(!geaResult)return;geaPause();geaFrame=Math.max(0,Math.min(geaResult.frames.length-1,geaFrame+delta));geaShow();
});
$("geaSeek").addEventListener("input",()=>{if(!geaResult)return;geaPause();geaFrame=Number($("geaSeek").value);geaShow();});
$("geaSpeed").addEventListener("change",()=>{if(geaTimer!==null){geaPause();geaSchedule();}});
$("geaManifest").parentElement.addEventListener("toggle",geaShow);
for(const side of ["Left","Right"]){
  $("gea"+side).addEventListener("change",geaShow);
  bind("geaDownload"+side,()=>{if(geaResult){const key=$("gea"+side).value;
    downloadBlob(geaResult.frames[geaFrame].images[key].blob,"a7-frame-"+geaFrame+"-"+key+".png");}});
}
bind("geaDownloadClip",()=>{if(geaResult)downloadBlob(jsonBlob(geaResult.clip),"a7-effect-clip.json");});
bind("geaDownloadFrame",()=>{if(geaResult)downloadBlob(jsonBlob(geaResult.frames[geaFrame].recipe),"a7-effect-frame-"+geaFrame+".json");});
bind("geaDownloadManifest",()=>{if(geaResult)downloadBlob(jsonBlob(geaResult.frames[geaFrame].manifest),"a7-effect-frame-"+geaFrame+"-manifest.json");});
document.addEventListener("visibilitychange",()=>{if(document.hidden)geaPause();});
