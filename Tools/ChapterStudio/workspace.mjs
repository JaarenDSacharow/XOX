import {library} from './library.mjs';

export function workspace(db,email,denied){
  const api=library(db,email);
  const desk=document.getElementById('desk');
  desk.replaceChildren(document.getElementById('library').content.cloneNode(true));
  const $=id=>desk.querySelector('#'+id);
  const fields=['title','body','note'];
  let id='',parent='',dirty=false,busy=false,pending,stopHistory,latest=[],selection,disposed=false;
  const message=s=>{if(!disposed) $('status').textContent=s;};
  const values=()=>Object.fromEntries(fields.map(k=>[k,$(k).value]));
  const uid=()=>crypto.randomUUID();
  function fail(err){
    if(disposed) return;
    if(err.code==='permission-denied') return denied();
    message('Unsynced · retry or back up');
  }
  function warn(e){if(dirty||busy){e.preventDefault();e.returnValue='';}}
  window.addEventListener('beforeunload',warn);
  function lock(value){
    busy=value;
    if(disposed) return;
    for(const k of [...fields,'save','copy','new','restore','reload']) $(k).disabled=value;
  }
  function row(title,sub,action,current){
    const btn=document.createElement('button'),meta=document.createElement('small');
    btn.textContent=title;
    meta.textContent=sub;
    btn.append(meta);
    btn.onclick=action;
    btn.classList.toggle('current',current);
    return btn;
  }
  function stamp(r){return r.author+' · '+(r.updated?.toDate().toLocaleString()||'Saving');}
  function render(){
    $('records').replaceChildren(...latest.map(r=>row(r.title||'Untitled chapter',stamp(r),
      ()=>open(r.id,r.head),id===r.id)));
    if(!latest.length) $('records').textContent='Save a draft to start your library.';
  }
  function compare(r,conflict=false){
    selection=r;
    $('compareTitle').textContent=conflict?'Conflict · latest shared draft':'Earlier revision';
    $('other').textContent=[r.title,r.body,r.note,stamp(r)].join('\n\n');
    $('restore').hidden=conflict||r.id===parent;
    $('compare').hidden=false;
    $('compare').scrollIntoView({block:'nearest'});
  }
  function history(){
    stopHistory?.();
    $('versions').textContent='No revisions yet.';
    if(!parent) return;
    stopHistory=api.history(id,rows=>{
      if(disposed) return;
      $('versions').replaceChildren(...rows.map(r=>row(r.note||r.title||'Untitled revision',
        stamp(r),()=>compare(r),parent===r.id)));
    },fail);
  }
  function use(key,head,r){
    id=key;parent=head;dirty=false;pending=null;
    $('compare').hidden=true;
    $('title').value=r.title||'';
    $('body').value=r.body||'';
    $('note').value='';
    message(parent?'Saved':'New draft');
    render();history();
  }
  const discard=()=>!dirty||confirm('Discard unsaved changes? Download a backup first if needed.');
  async function open(key,head){
    if(busy||!discard()) return;
    lock(true);
    try{
      const draft=head?await api.read(key,head):{};
      if(!disposed) use(key,head,draft);
    }catch(e){fail(e);}finally{lock(false);}
  }
  async function save(copy=false){
    if(busy) return;
    if(!pending || pending.copy!==copy)
      pending={...values(),id:copy?uid():id,head:uid(),parent:copy?'':parent,copy};
    const request=pending;
    lock(true);message('Saving…');
    try{
      const result=await api.save(request);
      if(disposed) return;
      if(result.conflict){
        const other=await api.read(request.id,result.conflict);
        if(disposed) return;
        dirty=true;message('Conflict · compare or save copy');
        compare({...other,id:result.conflict},true);
      }else {
        use(request.id,request.head,request);
        const current=latest.find(r=>r.id===id);
        if(current && current.head!==parent && current.head!==request.parent)
          message('Saved · newer revision available');
      }
    }catch(e){dirty=true;fail(e);}finally{lock(false);}
  }
  for(const k of fields) $(k).oninput=()=>{pending=null;dirty=true;message('Unsynced');};
  $('new').onclick=()=>open(uid(),'');
  $('save').onclick=()=>save();
  $('copy').onclick=()=>save(true);
  $('backup').onclick=()=>{
    const file=new Blob([JSON.stringify({id,parent,...values()},null,2)],{type:'application/json'});
    const link=document.createElement('a');
    link.download=id+'.draft.json';
    link.href=URL.createObjectURL(file);
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  };
  $('dismiss').onclick=()=>$('compare').hidden=true;
  $('reload').onclick=()=>{const r=latest.find(r=>r.id===id);if(r)open(id,r.head);};
  $('restore').onclick=()=>{
    if(!discard()) return;
    $('title').value=selection.title;$('body').value=selection.body;
    $('note').value='Restored '+selection.id;
    pending=null;dirty=true;save();
  };
  use(uid(),'',{});
  const stop=api.watch(rows=>{if(!disposed){latest=rows;render();}},fail);
  return ()=>{disposed=true;stop();stopHistory?.();window.removeEventListener('beforeunload',warn);};
}
