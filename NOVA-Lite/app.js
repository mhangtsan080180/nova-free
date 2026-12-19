'use strict';
const session=location.hash.slice(1);
document.getElementById('collectVideo').onclick=async function(event){
  const auto=event===true;
  const field=byId('resultLink'),info=byId('deliveryInfo');
  const link=field.value.trim();
  if(this.disabled)return;
  const origin=chatGeneration;
  let polling=true, timer;
  async function pollDelivery(){
    try{
      const response=await fetch('/config',{method:'POST',
        headers:{'Content-Type':'application/json','X-Nova-Client':session},
        body:JSON.stringify({action:'deliveryStatus'})});
      if(response.ok){
        const state=await response.json();
        if(polling&&state.active&&state.text&&info.textContent!==state.text)info.textContent=state.text;
      }
    }catch{}
    finally{if(polling)timer=window.setTimeout(pollDelivery,1000);}
  }
  timer=window.setTimeout(pollDelivery,450);
  field.value='';this.disabled=true;
  byId('sourceVideo').disabled=field.disabled=true;
  byId('stopVideo').disabled=!!link;
  info.textContent=link?'Réception du MP4…':'Suivi du rendu dans Chrome · reprise automatique pendant 5 min…';
  try{
    const r=await fetch('/delivery',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({provider:byId('sourceVideo').value,link,auto})});
    const data=await r.json();
    polling=false;window.clearTimeout(timer);
    if(data.choice){
      const {provider,choices,ticket}=data.choice;
      const dialog=byId('sessionChoice'), menu=byId('nextSession');
      byId('quotaTitle').textContent=data.text;
      menu.replaceChildren(...choices.map(name=>new Option(name,name)));
      dialog.returnValue='cancel';
      await new Promise(resolve=>{dialog.onclose=resolve; dialog.showModal();});
      const alias=dialog.returnValue==='activate'?menu.value:'';
      const response=await fetch('/delivery',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
        body:JSON.stringify({provider,accountAction:'confirm',ticket,alias})});
      const result=await response.json();
      info.textContent=result.text||result.error||'Changement impossible.';
      if(byId('videoAccounts').open) await byId('videoAccounts').ontoggle();
    }else info.textContent=data.text||data.error||'Réception impossible.';
  }catch{info.textContent='Serveur local inaccessible. Vérifie le dossier de sortie.';}
  finally{
    polling=false;window.clearTimeout(timer);
    this.disabled=byId('sourceVideo').disabled=field.disabled=false;
    byId('stopVideo').disabled=true;
    if(origin!==chatGeneration){
      info.textContent='Suivi terminé dans une autre discussion. Vérifie Films/NOVA-Lite.';
    }else{
      const notice=document.createElement('p');
      notice.setAttribute('role','status');
      notice.textContent=info.textContent;
      chat.append(notice);
      notice.scrollIntoView({block:'nearest'});
    }
  }
};
const byId=id=>document.getElementById(id);
function toggleOptions(show){
  byId('sidebar').hidden=!show;
  byId('expand').hidden=show;
}
function openPanel(id){
  toggleOptions(true);
  const panel=byId(id);
  panel.open=true;
  panel.querySelector('summary').focus();
  panel.scrollIntoView({block:'start'});
}
window.addEventListener('DOMContentLoaded',()=>{
  toggleOptions(!window.matchMedia('(max-width:740px)').matches);
  byId('expand').onclick=()=>{toggleOptions(true);byId('fold').focus();};
  byId('fold').onclick=()=>{toggleOptions(false);byId('expand').focus();};
  byId('engine').onclick=()=>openPanel('connection');
  for(const shortcut of document.querySelectorAll('[data-panel]')){
    shortcut.onclick=()=>openPanel(shortcut.dataset.panel);
  }
  byId('sidebar').addEventListener('keydown',e=>{
    if(e.key==='Escape')byId('fold').click();
  });
});
{
  const source=byId('accountSource'), alias=byId('accountAlias'), info=byId('accountInfo');
  const current=byId('accountCurrent'), backup=byId('accountBackup');
  const bind=byId('accountBind'), forget=byId('accountForget');
  function populate(menu, label, names, selected){
    menu.replaceChildren(new Option(label,''), ...names.map(name=>new Option(name,name)));
    menu.value=selected;
  }
  async function update(action='list', value=''){
    source.disabled=bind.disabled=forget.disabled=current.disabled=backup.disabled=true;
    info.textContent='Vérification…';
    try {
      const r=await fetch('/delivery',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
        body:JSON.stringify({accountAction:action,provider:source.value,alias:value})});
      const data=await r.json();
      if(!r.ok){info.textContent=data.error||'Association impossible.';return;}
      if(action==='bind') alias.value='';
      populate(current,'Fenêtre au premier plan',data.names,data.selected);
      populate(backup,'Désactivé',data.choices,data.backup);
      byId('backupTitle').textContent='Secours · '+(data.other||'aucun équivalent');
      info.textContent=data.selected?'Onglet associé · identité non vérifiée':'Aucun compte sélectionné';
    }catch{info.textContent='Serveur local inaccessible.';}
    finally{
      source.disabled=bind.disabled=current.disabled=false;
      forget.disabled=!current.value;
      backup.disabled=backup.options.length<2;
    }
  }
  source.onchange=()=>{alias.value='';return update();};
  bind.onclick=()=>update('bind',alias.value);
  forget.onclick=()=>update('forget',current.value);
  current.onchange=()=>update('select',current.value);
  backup.onchange=()=>update('backup',backup.value);
  byId('videoAccounts').ontoggle=()=>{if(byId('videoAccounts').open) return update();};
}
const provider=byId('provider'),url=byId('url'),model=byId('model'),key=byId('key');
const msg=byId('message'),chat=byId('chat'),status=byId('status'),send=byId('send');
const cfg={Ollama:{url:'http://127.0.0.1:11434',model:'',key:''},OpenAI:{url:'https://api.openai.com/v1',model:'gpt-5.4-mini',key:''},FreeLLMAPI:{url:'http://127.0.0.1:31415/v1',model:'auto',key:''},OmniRoute:{url:'http://127.0.0.1:20128/v1',model:'',key:''}};
const brief=byId('brief'),resume=byId('resume');
let current=provider.value,history=[],partial=false,lastProvider='';
let chatGeneration=0;
let activeThread=null, olderCursor=null, threadCursor=null, archiveView=false, changingThread=false;
let pastedText=null, threadEpoch=0;
const draftCache=new Map();
let projects=[], projectFilter='all';
const toProject=value=>value==='none'?null:Number(value);
function fillOptions(){
  const filter=byId('projectFilter'), move=byId('projectMove');
  filter.replaceChildren(new Option('Tous les projets','all'),new Option('Sans projet','none'),
    ...projects.map(p=>new Option(p.title,String(p.id))));
  move.replaceChildren(new Option('Sans projet','none'),...projects.map(p=>new Option(p.title,String(p.id))));
  filter.value=projectFilter;
  if(!filter.value)filter.value=projectFilter='all';
  move.value=activeRow?.project_id==null?'none':String(activeRow.project_id);
  byId('projectRemove').hidden=['all','none'].includes(projectFilter);
}
async function refreshProjects(){
  if(!session)return;
  projects=(await historyActions({action:'projectList'})).projects;
  fillOptions();
}
byId('projectFilter').onchange=()=>{
  projectFilter=byId('projectFilter').value;fillOptions();refreshThreads();
};
byId('projectForm').onsubmit=async e=>{
  e.preventDefault();
  if(!session||changingThread||send.disabled)return;
  changingThread=true;
  const field=byId('projectTitle'), info=byId('projectInfo');
  try{
    const result=await historyActions({action:'projectCreate',title:field.value});
    field.value='';projectFilter=String(result.project.id);
    await refreshProjects();await refreshThreads();
    info.textContent='Projet créé. Les nouveaux chats commencent dans ce projet.';
  }catch{info.textContent='Projet non créé. Vérifie le nom, les doublons et la limite de 100 projets.';}
  finally{changingThread=false;}
};
byId('projectMove').onchange=async()=>{
  if(activeThread===null||changingThread||send.disabled){fillOptions();return;}
  changingThread=true;
  try{
    const result=await historyActions({action:'projectMove',chat:activeThread,project:toProject(byId('projectMove').value)});
    activeRow.project_id=result.project;byId('projectInfo').textContent='Discussion classée.';
    await refreshThreads();
  }catch{emitHistoryError();}
  finally{changingThread=false;fillOptions();}
};
byId('projectRemove').onclick=async()=>{
  if(['all','none'].includes(projectFilter)||changingThread||send.disabled)return;
  if(!confirm('Supprimer définitivement ce projet et toutes ses discussions, même archivées ? Les autres projets et discussions ne seront pas touchés.'))return;
  changingThread=true;
  const id=toProject(projectFilter);
  try{
    const result=await historyActions({action:'projectDelete',project:id,confirmed:true});
    for(const thread of result.deleted)draftCache.delete(thread);
    if(result.deleted.includes(activeThread))clearChat();
    projectFilter='all';await refreshProjects();await refreshThreads();
    byId('projectInfo').textContent='Projet supprimé avec ses discussions : '+result.deleted.length+'.';
  }catch{emitHistoryError();}
  finally{changingThread=false;}
};
const historyActions=async body=>{
  const r=await fetch('/history',{method:'POST',
    headers:{'Content-Type':'application/json','X-Nova-Client':session},body:JSON.stringify(body)});
  if(!r.ok)throw Error('Historique indisponible');
  return r.json();
};
const emitHistoryError=()=>{byId('historyInfo').textContent='Historique local inaccessible.';};
function rememberDraft(){
  if(activeThread===null)return;
  draftCache.set(activeThread,{prompt:msg.value,note:brief.value,pasted:pastedText,
    history,partial,lastProvider,provider:current});
}
function restoreDraft(id){
  const record=draftCache.get(id);
  if(!record)return;
  msg.value=record.prompt;brief.value=record.note;pastedText=record.pasted;
  if(record.provider===current){({history,partial,lastProvider}=record);resume.hidden=!history.length;}
  syncComposer();
}
function syncComposer(){
  msg.rows=Math.min(6,Math.max(1,msg.value.split('\n').length));
  byId('pasteDraft').hidden=pastedText===null;
  byId('pasteSize').textContent=pastedText===null?'':'Texte collé.txt · '+
    (new TextEncoder().encode(pastedText).length/1000).toFixed(1)+' ko';
}
function threadRow(row){
  const item=document.createElement('li');
  const button=document.createElement('button');
  button.type='button';button.className='threadButton';
  button.textContent=(row.pinned?'★  ':'')+row.title;
  if(row.id===activeThread)button.setAttribute('aria-current','page');
  button.onclick=()=>openThread(row);
  item.append(button);
  return item;
}
async function refreshThreads(more=false){
  if(!session)return;
  const epoch=++threadEpoch;
  try{
    const result=await historyActions({action:'list',archived:archiveView,project:projectFilter==='all'?'all':toProject(projectFilter),before:more?threadCursor:null});
    if(epoch!==threadEpoch)return;
    const dest=byId('threads');
    if(!more)dest.replaceChildren();
    const rows=[...result.chats].sort((a,b)=>b.pinned-a.pinned || b.id-a.id);
    for(const row of rows)dest.append(threadRow(row));
    threadCursor=result.before;
    byId('moreThreads').hidden=threadCursor===null;
    byId('historyInfo').textContent=dest.childElementCount?'':archiveView?'Aucun fil archivé.':'Aucun fil enregistré.';
  }catch{if(epoch===threadEpoch)emitHistoryError();}
}
function threadControls(){
  const show=activeThread!==null;
  for(const id of ['pinThread','archiveThread','deleteThread'])byId(id).hidden=!show;
  if(show){
    byId('pinThread').textContent=activeRow?.pinned?'Désépingler':'Épingler';
    byId('archiveThread').textContent=activeRow?.archived?'Restaurer':'Archiver';
  }
  byId('olderMessages').hidden=olderCursor===null;
  byId('projectMoveRow').hidden=!show;
  fillOptions();
}
let activeRow=null;
function resetNavigation(){
  activeThread=null;activeRow=null;olderCursor=null;pastedText=null;
  threadControls();syncComposer();
}
async function openThread(row){
  if(send.disabled||changingThread)return;
  if(row.id===activeThread){msg.focus();return;}
  changingThread=true;
  try{
    const page=await historyActions({action:'page',chat:row.id,before:null});
    rememberDraft();
    stash();
    current=provider.value=row.provider;
    
    controls();
    clearChat();
    activeThread=row.id;activeRow=row;olderCursor=page.before;
    for(const m of page.messages)chat.append(buildBubble(m.role,m.body,
        {upstream:m.origin,servedModel:m.model},{id:m.id,thread:row.id,emoji:m.reaction}));
    restoreDraft(row.id);
    threadControls();
    chat.scrollTop=chat.scrollHeight;
    if(window.matchMedia('(max-width:740px)').matches)toggleOptions(false);
    refreshThreads();configure('status');msg.focus();
  }catch{emitHistoryError();}
  finally{changingThread=false;}
}
byId('olderMessages').onclick=async()=>{
  if(olderCursor===null||activeThread===null||changingThread)return;
  const id=activeThread,before=olderCursor;
  byId('olderMessages').disabled=true;
  try{
    const page=await historyActions({action:'page',chat:id,before});
    if(activeThread!==id||olderCursor!==before)return;
    const y=chat.scrollTop,h=chat.scrollHeight;
    chat.prepend(...page.messages.map(m=>buildBubble(m.role,m.body,
      {upstream:m.origin,servedModel:m.model},{id:m.id,thread:id,emoji:m.reaction})));
    chat.scrollTop=y+(chat.scrollHeight-h);
    olderCursor=page.before;threadControls();
  }catch{emitHistoryError();}
  finally{byId('olderMessages').disabled=false;}
};
byId('newThread').onclick=()=>{
  if(send.disabled||changingThread)return;
  rememberDraft();clearChat();refreshThreads();
  if(window.matchMedia('(max-width:740px)').matches)toggleOptions(false);
  msg.focus();
};
byId('archives').onclick=()=>{
  archiveView=!archiveView;
  byId('archives').textContent=archiveView?'Discussions':'Archives';
  refreshThreads();
};
byId('moreThreads').onclick=()=>refreshThreads(true);
async function mutateThread(action){
  if(activeThread===null||send.disabled||changingThread)return;
  const id=activeThread,row=activeRow;
  const enabled=action==='pin'?!row?.pinned:!row?.archived;
  if(action==='delete'&&!confirm('Supprimer définitivement ce fil de l’historique local ?'))return;
  changingThread=true;
  try{
    await historyActions({action,chat:id,enabled});
    if(action==='delete'){draftCache.delete(id);clearChat();}
    else if(action==='archive'){rememberDraft();clearChat();}
    else {activeRow={...row,pinned:enabled};threadControls();}
    refreshThreads();
  }catch{emitHistoryError();}
  finally{changingThread=false;}
}
byId('pinThread').onclick=()=>mutateThread('pin');
byId('archiveThread').onclick=()=>mutateThread('archive');
byId('deleteThread').onclick=()=>mutateThread('delete');
msg.addEventListener('input',syncComposer);
msg.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){
    e.preventDefault();
    if(!send.disabled&&!changingThread)byId('sendform').requestSubmit();
  }
});
msg.addEventListener('paste',e=>{
  const value=e.clipboardData?.getData('text/plain')||'';
  if(value.length<=5000)return;
  e.preventDefault();
  if(pastedText!==null||new TextEncoder().encode(value).length>110000){
    status.textContent='Colle un seul texte long à la fois (110 ko maximum).';return;
  }
  pastedText=value;syncComposer();
});
byId('dropPaste').onclick=()=>{pastedText=null;syncComposer();msg.focus();};

function confirmClear(reason){
  if(!chat.childElementCount&&!history.length&&!msg.value&&!brief.value)return true;
  return confirm(reason+' Le fil enregistré reste consultable. Continuer ?');
}
function controls(){
  const relay=byId('localRelay');
  relay.disabled=!(['FreeLLMAPI','OmniRoute'].includes(current));
  if(relay.disabled)relay.checked=false;
  byId('engine').textContent=current;

  const local=current==='Ollama';
  byId('offline').hidden=!local;
  for(const id of ['keyRow','modelRow','save','erase','folder','keyHint'])byId(id).hidden=local;
  model.readOnly=current==='OpenAI';byId('keyLabel').textContent=current==='OpenAI'?'Clé API OpenAI':'Clé du routeur';({url:url.value,model:model.value,key:key.value}=cfg[current]);model.placeholder=current==='OmniRoute'?'Identifiant du modèle ou du combo':'auto';}
function stash(){cfg[current]={...cfg[current],url:url.value.trim(),model:model.value.trim(),key:key.value.trim()};}
function clearChat(){
  chatGeneration++;
  if(!byId('collectVideo').disabled)byId('deliveryInfo').textContent='';
  chat.replaceChildren();history=[];partial=false;lastProvider='';
  msg.value=brief.value='';resume.hidden=true;status.textContent='Prêt.';resetNavigation();
}
function context(entry){
  const note=brief.value.trim();
  const original=history[0]?.content;
  // Keep complete pairs and reserve space for the request envelope.
  const pairs=history.slice(-20);
  while(true){
    const prefix=[];
    if(original && pairs[0]!==history[0])prefix.push('Consigne initiale :\n'+original);
    if(note)prefix.push('Note de reprise de l’utilisateur :\n'+note);
    if(partial)prefix.push('La dernière réponse est incomplète.');
    const content=prefix.length?[...prefix,'Demande actuelle :\n'+entry.content].join('\n\n'):entry.content;
    const messages=[...pairs,{role:'user',content}];
    if(new TextEncoder().encode(JSON.stringify(messages)).length<=124000)return messages;
    if(!pairs.length)throw Error('Contexte trop long');
    pairs.splice(0,2);
  }
}
provider.addEventListener('change',()=>{
  if(provider.value===current)return;
  if(!confirmClear('Changer de fournisseur ?')){
    provider.value=current;
    return;
  }
  rememberDraft();stash();current=provider.value;

  controls();clearChat();refreshThreads();configure('status');
});
const actions=['save','erase','folder','check','pull','installed','localRelay'].map(byId);
const editFields=['assemble','clipA','clipB'].map(byId);
for(const id of ['clipA','clipB']){
  const input=byId(id),zone=input.closest('label');
  const clip=f=>f&&/\.(mov|mp4|m4v)$/i.test(f.name);
  zone.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('drop');});
  zone.addEventListener('dragleave',()=>zone.classList.remove('drop'));
  zone.addEventListener('drop',e=>{
    e.preventDefault();zone.classList.remove('drop');
    if(input.disabled)return;
    const files=e.dataTransfer&&e.dataTransfer.files;
    if(!files||files.length!==1||!clip(files[0])){status.textContent='Dépose un seul clip MP4, MOV ou M4V par plan.';return;}
    input.files=files;
    status.textContent='Plan '+id.slice(-1)+' prêt : '+files[0].name;
  });
}
actions.push(...editFields);
byId('assemble').onclick=async()=>{
  if(send.disabled)return;
  const files=editFields.slice(1).map(el=>el.files[0]);
  if(files.some(f=>!f||!f.size||f.size>16*1024*1024)){status.textContent='Choisis deux clips de 16 Mio maximum chacun.';return;}
  const fields=[...actions,provider,url,model,key,send,byId('reset')];
  const saved=fields.map(f=>f.disabled);
  fields.forEach(f=>f.disabled=true);
  status.textContent='Montage local · préparation du plan A…';
  try{
    const clips=await Promise.all(files.map(f=>new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result.split(',')[1]);
      reader.onerror=reject;reader.readAsDataURL(f);
    })));
    const response=await fetch('/montage',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({clips})});
    const data=await response.json();
    status.textContent=data.result||data.error;
    if(response.ok){
      const p=document.createElement('p');p.textContent=data.result;chat.append(p);
      byId('edit').open=false;p.scrollIntoView({block:'nearest'});
      editFields.slice(1).forEach(f=>f.value='');
    }
  }catch{status.textContent='Résultat non confirmé. Vérifie Films avant une nouvelle tentative.';}
  finally{fields.forEach((f,i)=>f.disabled=saved[i]);}
};
model.addEventListener('input',()=>{if(history.length)status.textContent='Reprise automatique au prochain envoi sur cette passerelle.';});
resume.onclick=()=>{
  if(!msg.value.trim())msg.value=partial?'Continue exactement au point de coupure, sans répéter la partie déjà écrite.':'Reprends le travail à la dernière étape, sans refaire les étapes terminées. Signale toute information manquante.';
  syncComposer();msg.focus();
};
byId('installed').addEventListener('change',()=>{
  model.value=cfg.Ollama.model=byId('installed').value;
});
byId('pull').onclick=()=>{
  if(current!=='Ollama')return;
  const name=byId('newModel').value.trim();
  if(!/^(?:[a-z0-9][a-z0-9_.-]*\/)?[a-z0-9][a-z0-9_.-]*(?::[a-z0-9_.-]+)?$/i.test(name)
      ||name.length>160||/cloud/i.test(name)){status.textContent='Indique un nom de modèle Ollama local, sans URL.';return;}
  if(confirm('Télécharger '+name+' sur ce Mac ? Internet requis. Vérifie la taille du modèle.'))configure('pull',name);
};
async function configure(action,requested=""){
  if(!session){status.textContent='Relance NOVA Lite depuis son lanceur.';return;}
  stash();
  if(action==='save'&&!cfg[current].key){status.textContent='Champ vide : clé inchangée.';return;}
  if(action==='erase'&&!confirm('Effacer la clé de '+current+' sur ce Mac ?'))return;

  const fields=[...actions,provider,key,send,model];
  fields.forEach(x=>x.disabled=true);
  byId('state').textContent=action==='pull'?'Téléchargement en cours…':'Vérification locale…';
  let timer;
  if(action==='pull')timer=window.setInterval(async()=>{
    try{
      const r=await fetch('/config',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
        body:JSON.stringify({provider:'Ollama',action:'progress'})});
      const v=await r.json();
      if(timer&&r.ok&&v.text)byId('state').textContent=v.text;
    }catch{} // L’état final vient de la requête principale.
  },1200);
  try{
    const data={provider:current,action};
    if(action==='save')data.key=cfg[current].key;
    if(action==='pull')data.model=requested;
    const r=await fetch('/config',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},body:JSON.stringify(data)});
    const v=await r.json();
    if(!r.ok)throw Error();
    if(current==='Ollama'){
      const menu=byId('installed');
      menu.replaceChildren(...v.models.map(name=>new Option(name,name)));
      const match=v.models.find(x=>x===requested||x===requested+':latest');
      if(match&&action==='pull')menu.value=match;
      else if(v.models.includes(model.value))menu.value=model.value;
      model.value=cfg.Ollama.model=menu.value;
      const ready=v.availability==='ready';
      byId('pull').hidden=!ready;
      byId('newModel').disabled=!ready;
      byId('ollamaDownload').hidden=v.availability!=='missing';
      byId('state').textContent='Ollama · '+v.text;
      status.textContent='Chat local · aucun relais Internet.';
      return;
    }
    if(action==='save'||action==='erase'){cfg[current].key=key.value='';rememberDraft();clearChat();refreshThreads();}
    cfg[current].configured=v.configured;
    key.placeholder=v.configured?'Clé enregistrée · vide pour la conserver':current==='OpenAI'?'Colle ta clé API OpenAI':'Colle la clé de ce routeur';
    byId('state').textContent=current+' · Clé locale : '+(v.configured?'Configurée':'Non configurée')+' · '+(current==='OpenAI'?'Chat direct facturable · aucun relais · connexion non testée.':v.listening?'Port ouvert, connexion non validée.':'Passerelle non démarrée ou inaccessible. Démarre-la puis clique sur Revérifier.');
    status.textContent=action==='save'?'Clé enregistrée. Le champ reste vide par sécurité.':action==='erase'?'Clé effacée.':'Prêt.';
  }catch{byId('state').textContent='Configuration refusée. Vérifie la clé, les permissions et le lanceur.';}
  finally{if(timer){window.clearInterval(timer);timer=null;}fields.forEach(x=>x.disabled=false);}
}
actions.slice(0,4).forEach(b=>b.onclick=()=>configure(b.id==='check'?'status':b.id));
byId('reset').addEventListener('click',()=>{
  if(activeThread!==null)return mutateThread('delete');
  if(confirmClear('Effacer le brouillon ?'))clearChat();
});
window.addEventListener('pagehide',()=>{key.value='';Object.values(cfg).forEach(item=>{item.key='';});});
byId('prerequisites').addEventListener('toggle',async()=>{
  if(!session||!byId('prerequisites').open)return;
  const report=byId('depsStatus');
  try{
    const response=await fetch('/config',{method:'POST',
      headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({action:'dependencies'})});
    if(!response.ok)throw Error();
    const d=await response.json();
    if(!['montage','mp4','chrome','ollama'].every(k=>typeof d[k]==='boolean'))throw Error();
    byId('depsFfmpeg').hidden=d.montage && d.mp4;
    byId('depsChrome').hidden=d.chrome;
    byId('depsOllama').hidden=d.ollama;
    const missing=[(!d.montage||!d.mp4)&&'FFmpeg ou ffprobe',!d.chrome&&'Chrome',!d.ollama&&'Ollama'].filter(Boolean);
    report.textContent=missing.length?'Facultatif, non détecté : '+missing.join(', ')+'.':'Les outils facultatifs sont détectés sur ce Mac.';
  }catch{report.textContent='Vérification locale indisponible.';}
});
const EMOJIS=['👍','❤️','😂','🎉','🤔','👎'];
function buildBubble(role,content,route={},record={}){
  const node=document.createElement('article');
  node.className='messageBox '+role;
  const body=document.createElement('div');body.className='bubble';
  const tag=document.createElement('strong');
  if(role==='assistant'){
    const name=route.upstream;
    if(name||route.servedModel)tag.textContent=[name,route.servedModel].filter(Boolean).join(' · ');
  }
  const text=document.createElement('div');text.className='messageText';
  body.append(tag,text);node.append(body);
  const marker='[Texte collé.txt]\n', hasPaste=role==='user'&&content.includes(marker);
  const folded=content.length>420||content.split('\n').length>4||hasPaste;
  let expanded=false;
  const clipped=hasPaste?content.split(marker,1)[0].trim().slice(0,225)+'\nTexte collé.txt':
    content.split('\n').slice(0,3).join('\n').slice(0,225)+'…';
  text.textContent=folded?clipped:content;
  if(folded){
    const show=document.createElement('button');show.type='button';show.className='foldMessage';
    show.textContent='Afficher plus';show.setAttribute('aria-expanded','false');
    show.onclick=()=>{expanded=!expanded;text.textContent=expanded?content:clipped;
      show.textContent=expanded?'Afficher moins':'Afficher plus';show.setAttribute('aria-expanded',String(expanded));};
    body.append(show);
  }
  if(hasPaste){
    const save=document.createElement('button');save.type='button';save.className='foldMessage';
    save.textContent='Télécharger le texte';
    save.onclick=()=>{
      const index=content.indexOf(marker);
      const url=URL.createObjectURL(new Blob([content.slice(index+marker.length)],{type:'text/plain;charset=utf-8'}));
      const link=document.createElement('a');link.href=url;link.download='Texte collé.txt';link.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),1200);
    };
    body.append(save);
  }
  const actions=document.createElement('div');actions.className='messageActions';
  const copy=document.createElement('button');copy.type='button';copy.textContent='⧉';
  copy.title='Copier le message';copy.setAttribute('aria-label','Copier le message');
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(content);copy.textContent='✓';
    window.setTimeout(()=>copy.textContent='⧉',1200);}catch{status.textContent='Copie indisponible : sélectionne le texte pour le copier.';}};
  actions.append(copy);
  if(role==='assistant'&&record.id){
    const menu=document.createElement('details');menu.className='reactionMenu';
    const summary=document.createElement('summary');summary.title='Réagir';
    summary.setAttribute('aria-label','Réagir à cette réponse');
    summary.textContent=record.emoji||'☺︎';menu.append(summary);
    const choices=document.createElement('div');choices.className='reactionChoices';
    for(const emoji of [...EMOJIS,'']){
      const pick=document.createElement('button');pick.type='button';pick.textContent=emoji||'Retirer';
      pick.onclick=async()=>{try{await historyActions({action:'react',chat:record.thread,message:record.id,emoji});
        summary.textContent=emoji||'☺︎';menu.open=false;}catch{emitHistoryError();}};
      choices.append(pick);
    }
    menu.append(choices);actions.append(menu);
  }
  node.append(actions);
  return node;
}
async function bubble(role,content,route={}){
  let record={};
  if(session){
    try{
      const project=projectFilter==='all'?null:toProject(projectFilter);
      const data=await historyActions({action:'append',chat:activeThread,project,provider:current,role,body:content,
        origin:route.upstream||'',model:route.servedModel||''});
      const fresh=activeThread===null;
      activeThread=data.chat;
      if(fresh){
        activeRow={id:data.chat,provider:current,title:content.trim().slice(0,55),archived:0,pinned:0,project_id:project};
        if(!archiveView)refreshThreads();
      }
      record={id:data.id,thread:data.chat};
      threadControls();
    }catch{emitHistoryError();}
  }
  const node=buildBubble(role,content,route,record);
  chat.append(node);node.scrollIntoView({block:'nearest'});
}
byId('sendform').addEventListener('submit',async e=>{
  e.preventDefault(); if(send.disabled||changingThread)return; stash();
  const c=cfg[current], draft=msg.value, pasted=pastedText;
  const prompt=(draft.trim()+(pasted===null?'':(draft.trim()?'\n\n':'')+'[Texte collé.txt]\n'+pasted)).trim();
  const portal=prompt.match(/^\/video\s+(kling|wan|soulx|raccord)$/i);
  if(portal){
    if(byId('collectVideo').disabled){status.textContent='Suivi déjà actif.';return;}
    if(!confirm('Ouvrir '+portal[1]+' dans Chrome et récupérer automatiquement le prochain MP4 pendant 5 min ? Aucune génération.'))return;
    openPanel('delivery');
    byId('sourceVideo').value=portal[1].toLowerCase();
    byId('resultLink').value='';
    msg.value='';syncComposer();
    return byId('collectVideo').onclick(true);
  }
  if(current==='Ollama'&&!c.model){status.textContent='Sélectionne un modèle installé.';return;}
  if(current!=='Ollama'&&((!c.key&&!c.configured)||!c.model||current!=='OpenAI'&&!/^http:\/\/127\.0\.0\.1:\d{1,5}\/v1\/?$/.test(c.url))){status.textContent='Renseigne la clé API et le modèle du fournisseur choisi.';return;}
  if(!prompt)return;
  if(current!=='OpenAI'&&/^(fm_|sk-proj-)/.test(c.key)){status.textContent='Utilise la clé unifiée du routeur, pas une clé FreeModel ou OpenAI.';return;}
  if(/\b(?:sk-|fm_|freellmapi-|hf_|ghp_)[\w.-]{8,}/i.test(prompt+'\n'+brief.value)
      ||Object.values(cfg).some(x=>x.key&&(prompt.includes(x.key)||brief.value.includes(x.key)))){status.textContent='Ne colle pas la clé dans le chat. Utilise le champ Clé API.';return;}
  let entry={role:'user',content:prompt};
  msg.value='';pastedText=null;syncComposer();status.textContent=current+' · en attente…';
  const fields=[...actions,send,provider,url,model,key,brief,resume,msg,byId('reset')];fields.forEach(x=>x.disabled=true);
  await bubble('user',prompt);
  const eligible=current==='FreeLLMAPI' && c.model==='auto';
  let continuing=false;
  try{
    for(;;){
    const messages=context(entry);
    const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},body:JSON.stringify({provider:current,url:c.url,key:c.key,model:c.model,messages,localRelay:['FreeLLMAPI','OmniRoute'].includes(current)&&byId('localRelay').checked,preferred:cfg.Ollama.model})});
    const v=await r.json();
    if(!r.ok){
      status.textContent=(continuing?'Suite interrompue. ':'')+(v.error||'Requête refusée.');
      msg.value=continuing?entry.content:draft;pastedText=continuing?null:pasted;syncComposer();return;
    }
    if(v.offlineRelay){
      v.profile=current+' indisponible → Ollama';
      current=provider.value='Ollama';
      cfg.Ollama.model=v.servedModel;
      

      byId('installed').replaceChildren(new Option(v.servedModel,v.servedModel));
      controls();
    }
    const answer={role:'assistant',content:v.answer.length>6000?'[Début omis] '+v.answer.slice(-5980):v.answer};
    history=[...history,entry,answer];
    if(history.length>22)history.splice(2,2);
    partial=!!v.truncated;resume.hidden=false;await bubble(answer.role,v.answer,v);
    status.textContent=v.offlineRelay?'Chat repris sur ce Mac · '+v.servedModel:'Réponse reçue via '+current+' · demandé : '+c.model+'.';
    byId('state').textContent=current==='Ollama'?'Ollama · réponse locale':current+' · Clé locale : '+(c.configured?'Configurée':'Non configurée')+' · Réponse reçue.';
    if(partial && !continuing && eligible && !v.offlineRelay){
      continuing=true;
      entry={role:'user',content:'Continue exactement au point de coupure, sans répéter la partie déjà écrite. Ne relance aucune action.'};
      status.textContent='Limite atteinte · reprise automatique en cours (1/1)…';
      continue;
    }
    if(continuing)status.textContent+=' Suite automatique reçue.';
    if(partial)status.textContent+=' Réponse incomplète : limite de génération atteinte.';
    break;
    }
  }catch{status.textContent='Connexion interrompue.';msg.value=continuing?entry.content:draft;pastedText=continuing?null:pasted;syncComposer();}
  finally{fields.forEach(x=>x.disabled=false);msg.focus();}
});
controls();
refreshProjects().then(()=>refreshThreads(),emitHistoryError);
configure('status');
async function updates(force=false){
  const btn=byId('refresh'),label=byId('release'),link=byId('download');
  if(btn.disabled||!session)return;
  btn.disabled=true;link.hidden=true;
  label.textContent='Vérification…';
  try{
    const r=await fetch('/config',{method:'POST',headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({action:'updates',force})});
    const v=await r.json();
    if(!r.ok||!v.current)throw Error();
    label.textContent=v.current+' · '+v.text;
    if(v.url){link.href=v.url;link.hidden=false;}
  }catch{label.textContent='Vérification indisponible';}
  finally{btn.disabled=false;}
}
byId('refresh').onclick=()=>updates(true);
updates();
if(window.setInterval)window.setInterval(()=>updates(),86400000);

byId('stopVideo').onclick=async function(){
  this.disabled=true;
  try{
    const r=await fetch('/config',{method:'POST',
      headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({action:'stopVideo'})});
    byId('deliveryInfo').textContent=(await r.json()).text||'Arrêt impossible.';
  }catch{byId('deliveryInfo').textContent='Impossible de joindre NOVA Lite. Le rendu distant n’est pas modifié.';}
};
byId('forgetVideo').onclick=async function(){
  if(!window.confirm('Oublier le suivi en attente ? Le rendu distant et les MP4 restent intacts.'))return;
  this.disabled=true;
  try{
    const r=await fetch('/config',{method:'POST',
      headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({action:'forgetVideo'})});
    byId('deliveryInfo').textContent=(await r.json()).text;
    if(r.ok)videoStatus();
  }catch{byId('deliveryInfo').textContent='Impossible de joindre NOVA Lite.';}
  finally{this.disabled=false;}
};
let videoPoll;
async function videoStatus(){
  window.clearTimeout(videoPoll);
  const box=byId('videoRecovery');
  if(!session||!box)return;
  try{
    const response=await fetch('/config',{method:'POST',
      headers:{'Content-Type':'application/json','X-Nova-Client':session},
      body:JSON.stringify({action:'videoStatus'})});
    if(!response.ok)throw Error();
    const state=await response.json();
    const keys=['edit','watch'].filter(key=>state[key]);
    box.hidden=!keys.length;
    box.textContent=keys.map(key=>(key==='edit'?'Montage':'Rendu')+' · reprise : '+state[key].text).join('\n');
    if(keys.some(key=>state[key].active))videoPoll=window.setTimeout(videoStatus,1500);
  }catch{
    box.hidden=false;
    box.textContent='État de reprise indisponible. Recharge la page pour le consulter.';
  }
}
videoStatus();
