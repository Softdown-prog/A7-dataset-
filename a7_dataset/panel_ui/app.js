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
bind("connect",async()=>{caps=await api("capabilities");volumeConfigure(caps.volume_animation);compareConfigure(caps.volume_comparison);options($("profile"),Object.keys(caps.profiles));options($("generationProfile"),Object.keys(caps.generation_profiles));options($("appearanceStyle"),caps.appearance_styles);options($("directionFamily"),caps.directional_preview_families);familyOptions();await refresh();msg("Conectado · "+caps.version);});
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
