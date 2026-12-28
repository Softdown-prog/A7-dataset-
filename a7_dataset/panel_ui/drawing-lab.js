"use strict";
(() => {
  const el=id=>document.getElementById(id);
  const sceneField=el("dlScene"), canvas=el("dlCanvas"), ctx=canvas.getContext("2d");
  const schema="A7_DRAWING_LAB_SCENE_V1";
  const maxLayers=Number(el("drawingLab").dataset.maxLayers);
  const historyBudget=16*1024*1024; // serialized UTF-16 code units, not unbounded scene copies
  function remember(stack,value){
    stack.push(JSON.stringify(value));
    let total=stack.reduce((n,s)=>n+s.length,0);
    while(stack.length>1&&(stack.length>64||total>historyBudget))total-=stack.shift().length;
  }
  let scene={schema,width:96,height:96,layers:[]}, history=[], future=[], result=null, revision=0;
  let shared=null, remoteRevision=0, syncedScene=null, syncBusy=false, syncEpoch=0;
  const clone=v=>JSON.parse(JSON.stringify(v));
  const status=t=>{el("dlStatus").textContent=t;};
  function valid(s){
    const n=v=>typeof v==="number"&&Number.isFinite(v)&&Math.abs(v)<=1024;
    const pair=p=>Array.isArray(p)&&p.length===2&&p.every(n);
    if(!s||s.schema!==schema||![s.width,s.height].every(v=>Number.isInteger(v)&&v>=16&&v<=512)||!Array.isArray(s.layers)||!Number.isSafeInteger(maxLayers)||maxLayers<1)throw Error("Cena inválida.");
    if(s.layers.length>maxLayers)throw Error("Limite de "+maxLayers+" camadas por cena.");
    const ids=new Set();
    for(const l of s.layers){
      if(!l||typeof l.id!=="string"||!/^[a-zA-Z0-9_-]{1,48}$/.test(l.id)||ids.has(l.id)||typeof l.fill!=="string"||!/^#[0-9a-fA-F]{6}$/.test(l.fill)||!n(l.opacity)||l.opacity<0||l.opacity>1||typeof l.visible!=="boolean")throw Error("Camada inválida.");
      ids.add(l.id);
      if(l.group!=null&&(typeof l.group!=="string"||!/^[a-zA-Z0-9_-]{1,48}$/.test(l.group)))throw Error("Grupo inválido.");
      const color=v=>typeof v==="string"&&/^#[0-9a-fA-F]{6}$/.test(v);
      const exact=(v,keys)=>v&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
      const g=l.gradient, st=l.stroke;
      if(l.clips!=null&&(!Array.isArray(l.clips)||l.clips.length>4||!l.clips.every(c=>exact(c,["id","mode"])&&typeof c.id==="string"&&/^[a-zA-Z0-9_-]{1,48}$/.test(c.id)&&c.id!==l.id&&["intersect","subtract"].includes(c.mode))))throw Error("Recorte inválido.");
      if(g!=null){
        const linear=exact(g,["start","end","stops"])&&pair(g.start)&&pair(g.end)&&Math.hypot(g.end[0]-g.start[0],g.end[1]-g.start[1])>=0.001;
        const radial=exact(g,["center","radius","stops"])&&pair(g.center)&&n(g.radius)&&g.radius>=0.001&&g.radius<=1024;
        const stopOK=(s,i)=>(exact(s,["offset","color"])||exact(s,["offset","color","alpha"]))&&n(s.offset)&&color(s.color)&&(!Object.hasOwn(s,"alpha")||(n(s.alpha)&&s.alpha>=0&&s.alpha<=1))&&(!i||s.offset>g.stops[i-1].offset);
        if(!(linear||radial)||!Array.isArray(g.stops)||g.stops.length<2||g.stops.length>16||!g.stops.every(stopOK)||g.stops[0].offset!==0||g.stops.at(-1).offset!==1)throw Error("Gradiente inválido.");
      }
      if(st!=null&&(!exact(st,["color","width"])||!color(st.color)||!n(st.width)||st.width<1/3||st.width>64))throw Error("Contorno inválido.");
      if(l.kind==="rect"||l.kind==="ellipse"){
        if(!Array.isArray(l.box)||l.box.length!==4||!l.box.every(n)||l.box[2]<=0||l.box[3]<=0)throw Error("Dimensões inválidas.");
      }else if(l.kind==="polygon"){
        if(!Array.isArray(l.points)||l.points.length<3||l.points.length>64||!l.points.every(pair))throw Error("Polígono inválido.");
      }else if(l.kind==="bezier"){
        if(!pair(l.start)||!Array.isArray(l.segments)||!l.segments.length||l.segments.length>16||!l.segments.every(p=>Array.isArray(p)&&p.length===6&&p.every(n)))throw Error("Curva inválida.");
      }else throw Error("Forma desconhecida.");
    }
    for(const l of s.layers)for(const c of l.clips||[])if(!ids.has(c.id))throw Error("Camada de máscara inexistente.");
  }
  function invalidate(){
    revision++;result=null;el("dlCode").value="";el("dlServerImage").hidden=true;el("dlServerImage").removeAttribute("src");el("dlTs").disabled=true;el("dlPng").disabled=true;
  }
  function appendShape(l){
    if(l.kind==="rect")ctx.rect(...l.box);
    else if(l.kind==="ellipse"){const [x,y,w,h]=l.box;ctx.moveTo(x+w,y+h/2);ctx.ellipse(x+w/2,y+h/2,w/2,h/2,0,0,Math.PI*2);}
    else if(l.kind==="polygon"){ctx.moveTo(...l.points[0]);for(const p of l.points.slice(1))ctx.lineTo(...p);}
    else{ctx.moveTo(...l.start);for(const s of l.segments)ctx.bezierCurveTo(...s);}
    ctx.closePath();
  }
  function render(){
    canvas.width=scene.width;canvas.height=scene.height;
    const byId=new Map(scene.layers.map(l=>[l.id,l]));
    for(const l of scene.layers){
      if(!l.visible||!l.opacity)continue;
      ctx.save();ctx.globalAlpha=l.opacity;ctx.fillStyle=l.fill;
      for(const clip of l.clips||[]){
        ctx.beginPath();
        if(clip.mode==="subtract")ctx.rect(-4096,-4096,8192,8192);
        appendShape(byId.get(clip.id));ctx.clip("evenodd");
      }
      ctx.beginPath();appendShape(l);
      if(l.gradient!=null){
        const spec=l.gradient;
        const g=spec.center?ctx.createRadialGradient(...spec.center,0,...spec.center,spec.radius):ctx.createLinearGradient(...spec.start,...spec.end);
        for(const s of spec.stops){
          const rgb=[1,3,5].map(i=>parseInt(s.color.slice(i,i+2),16));
          g.addColorStop(s.offset,Object.hasOwn(s,"alpha")?"rgba("+rgb.join(",") + ","+s.alpha+")":s.color);
        }
        ctx.fillStyle=g;
      }
      ctx.fill();
      if(l.stroke!=null){ctx.setLineDash([]);ctx.lineJoin="round";ctx.lineWidth=l.stroke.width;ctx.strokeStyle=l.stroke.color;ctx.stroke();}
      ctx.restore();
    }
    sceneField.value=JSON.stringify(scene,null,2);
    const select=el("dlLayer"),old=select.value;
    const options=document.createDocumentFragment();
    for(const l of scene.layers)options.appendChild(new Option(l.id+(l.visible?"":" (oculta)"),l.id));
    select.replaceChildren(options);
    el("dlLayerCount").textContent=scene.layers.length+" / "+maxLayers+" camadas";
    el("dlAdd").disabled=scene.layers.length>=maxLayers;
    if(scene.layers.some(l=>l.id===old))select.value=old;
    el("dlUndo").disabled=!history.length;el("dlRedo").disabled=!future.length;
    invalidate();
  }
  function change(s){valid(s);remember(history,scene);future=[];scene=clone(s);render();status("Prévia local atualizada.");}
  function apply(){const s=JSON.parse(sceneField.value);valid(s);if(JSON.stringify(s)!==JSON.stringify(scene))change(s);}
  function edit(fn){apply();const next=clone(scene),i=next.layers.findIndex(l=>l.id===el("dlLayer").value);fn(next,i);change(next);}
  function bind(id,fn){el(id).addEventListener("click",async()=>{try{await fn();}catch(e){status(e.message);}});}
  const layer=(id,kind,fill,geometry)=>({id,kind,fill,opacity:1,visible:true,...geometry});
  bind("dlSample",()=>change({schema,width:96,height:96,layers:[
    layer("shadow","ellipse","#294b49",{box:[15,73,66,12]}),
    layer("body","bezier","#438e54",{start:[12,72],segments:[[5,49,29,13,48,13],[69,13,94,49,84,72],[78,87,19,87,12,72]]}),
    layer("light","ellipse","#92dc74",{box:[25,25,32,20]}),
    layer("eye_left","ellipse","#152e2a",{box:[31,49,6,9]}),
    layer("eye_right","ellipse","#152e2a",{box:[59,49,6,9]})]}));
  bind("dlApply",apply);
  bind("dlUndo",()=>{if(history.length){remember(future,scene);scene=JSON.parse(history.pop());render();status("Edição desfeita.");}});
  bind("dlRedo",()=>{if(future.length){remember(history,scene);scene=JSON.parse(future.pop());render();status("Edição refeita.");}});
  bind("dlAdd",()=>edit(s=>{if(s.layers.length>=maxLayers)throw Error("Limite de "+maxLayers+" camadas por cena.");const ids=new Set(s.layers.map(l=>l.id));let i=1;while(ids.has("layer_"+i))i++;s.layers.push(layer("layer_"+i,"ellipse","#7298d9",{box:[s.width/4,s.height/4,s.width/2,s.height/2]}));}));
  bind("dlHide",()=>edit((s,i)=>{if(i<0)throw Error("Selecione uma camada.");s.layers[i].visible=!s.layers[i].visible;}));
  bind("dlDelete",()=>edit((s,i)=>{if(i<0)throw Error("Selecione uma camada.");s.layers.splice(i,1);}));
  bind("dlUp",()=>edit((s,i)=>{if(i<0||i===s.layers.length-1)throw Error("Camada já no topo ou inexistente.");[s.layers[i],s.layers[i+1]]=[s.layers[i+1],s.layers[i]];}));
  sceneField.addEventListener("input",()=>{invalidate();status("Edição pendente. Use Aplicar edição.");});
  bind("dlReview",async()=>{
    apply();const current=revision,button=el("dlReview");button.disabled=true;
    try{
      const r=await fetch(document.querySelector('meta[name="a7-api-base"]').content+"drawing-lab/preview",{method:"POST",headers:{"Authorization":"Bearer "+el("dlToken").value,"Content-Type":"application/json"},body:JSON.stringify({scene})});
      const data=await r.json();if(!r.ok)throw Error(data.error||"Falha na API");
      if(current!==revision){status("Cena alterada durante a revisão; revise novamente.");return;}
      result=data;el("dlServerImage").src="data:image/png;base64,"+data.image.png_base64;el("dlServerImage").hidden=false;
      el("dlCode").value=data.typescript;el("dlTs").disabled=false;el("dlPng").disabled=false;status("Prévia CPU gerada. Revisão artística necessária.");
    }finally{button.disabled=false;}
  });
  const syncStatus=t=>{el("dlSyncStatus").textContent=t;};
  const dirty=()=>sceneField.value!==JSON.stringify(scene,null,2)||JSON.stringify(scene)!==syncedScene;
  const apiBase=()=>document.querySelector('meta[name="a7-api-base"]').content;
  async function sessionRequest(path,body){
    const headers={"Authorization":"Bearer "+el("dlToken").value};
    const opts={headers,cache:"no-store"};
    if(body){opts.method="POST";headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
    const r=await fetch(apiBase()+path,opts);
    const data=await r.json();
    if(!r.ok){const e=Error(data.error||"Falha na sessão");e.status=r.status;throw e;}
    return data;
  }
  function acceptRemote(data){
    valid(data.scene);
    if(data.id!==shared||!Number.isSafeInteger(data.revision)||data.revision<1)throw Error("Resposta de sessão inválida.");
    scene=clone(data.scene);history=[];future=[];render();
    remoteRevision=data.revision;syncedScene=JSON.stringify(scene);
    syncStatus("Sessão "+shared+" · revisão "+remoteRevision);
  }
  async function poll(force=false){
    if(!shared||syncBusy)return;
    const epoch=syncEpoch,id=shared;
    syncBusy=true;
    try{
      const data=await sessionRequest("drawing-lab/sessions/"+encodeURIComponent(id));
      if(epoch!==syncEpoch)return;
      if(force||data.revision!==remoteRevision){
        if(force||!dirty())acceptRemote(data);
        else syncStatus("Revisão remota "+data.revision+" disponível. Edição local preservada; exporte ou carregue a versão remota.");
      }else syncStatus("Sessão "+id+" · revisão "+remoteRevision+(dirty()?" · edição local":""));
    }catch(e){
      if(epoch!==syncEpoch)return;
      syncStatus(e.status===404&&remoteRevision===0?"Sessão nova: publique explicitamente para criar.":e.message);
    }finally{syncBusy=false;}
  }
  bind("dlConnect",async()=>{
    if(shared){shared=null;syncEpoch++;el("dlSession").disabled=false;el("dlPublish").disabled=true;el("dlPull").disabled=true;syncStatus("Modo local.");return;}
    const id=el("dlSession").value.trim();
    if(!/^[a-zA-Z0-9_-]{1,48}$/.test(id)||!el("dlToken").value)throw Error("Informe identificador e token.");
    shared=id;syncEpoch++;remoteRevision=0;syncedScene=null;
    el("dlSession").disabled=true;el("dlPublish").disabled=false;el("dlPull").disabled=false;
    await poll();
  });
  bind("dlPull",async()=>{if(dirty()&&!window.confirm("Substituir a edição local pela versão remota?"))return;await poll(true);});
  bind("dlPublish",async()=>{
    if(!shared||syncBusy)return;
    apply();
    const epoch=syncEpoch,id=shared,sent=clone(scene);
    syncBusy=true;
    try{
      const data=await sessionRequest("drawing-lab/sessions",{id,expected_revision:remoteRevision,scene:sent});
      if(epoch!==syncEpoch)return;
      remoteRevision=data.revision;syncedScene=JSON.stringify(sent);
      syncStatus("Publicada revisão "+remoteRevision+(dirty()?" · novas edições locais preservadas":""));
    }catch(e){if(epoch===syncEpoch)syncStatus(e.status===409?"Conflito de revisão: exporte sua edição ou carregue a versão remota antes de publicar.":e.message);}
    finally{syncBusy=false;}
  });
  setInterval(()=>{if(shared&&!document.hidden)void poll();},1500);
  function download(data,name,type){const url=URL.createObjectURL(new Blob([data],{type}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  bind("dlJson",()=>{apply();download(JSON.stringify(scene,null,2),"asset.json","application/json");});
  bind("dlTs",()=>{if(result)download(result.typescript,"asset.ts","text/plain");});
  bind("dlPng",()=>{if(result)download(Uint8Array.from(atob(result.image.png_base64),c=>c.charCodeAt(0)),"asset.png","image/png");});
  render();
})();
