import {library} from './library.mjs';
import {editor} from './editor.mjs';
import {backupName,decode,encode,project,readProject} from './draft.mjs';

import {workflow} from './workflow.mjs';

export function workspace(db,email,denied,role=()=> 'artist'){
  const api=library(db,email);
  const desk=document.getElementById('desk');
  desk.replaceChildren(document.getElementById('library').content.cloneNode(true));
  const $=id=>desk.querySelector('#'+id);
  const fields=['title','body','note'];
  let id='',parent='',dirty=false,busy=false,pending,stopHistory,latest=[],selection,disposed=false;
  const message=s=>{if(!disposed) $('status').textContent=s;};
  let writer;
  const values=()=>({title:$('title').value,body:writer?encode(writer.data()):$('body').value,note:$('note').value});
  const changed=()=>{pending=null;dirty=true;message('Unsynced');};
  function shelf(show){
    $('shelf').hidden=!show;
    $('libraryToggle').setAttribute('aria-expanded',String(show));
  }
  $('libraryToggle').onclick=()=>shelf($('shelf').hidden);
  $('closeShelf').onclick=()=>shelf(false);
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
    for(const k of [...fields,'save','copy','new','restore','reload','plain','convert','import']) $(k).disabled=value;
    for(const k of ['script','outline','checks']) $(k).inert=value;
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
    const other=decode(r.body);
    const lines=other?.story.chapters.flatMap(c=>[c.title,...c.scenes.flatMap(s=>[
      s.title,...s.beats.map(b=>b.text||'[Placeholder]'),s.exit.type,other.author.notes?.[s.id]||''])]);
    $('other').textContent=[r.title,...(lines||[r.body]),r.note,stamp(r)].join('\n\n');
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
    const data=decode(r.body);
    shelf(false);
    id=key;parent=head;dirty=false;pending=null;
    $('compare').hidden=true;
    $('title').value=r.title||'';
    $('body').value=data?'':r.body||'';
    for(const k of ['script','outline','preview','checks']) $(k).replaceChildren();
    $('legacy').hidden=!!data;
    writer=data?editor($,data,changed,previewResult):null;
    $('play').hidden=!writer;
    if(!data) $('outline').textContent='Text draft · Create a scene-based copy to add choices and fight outcomes.';
    $('note').value='';
    message(parent?'Saved':'New draft');
    render();history();
  }
  const discard=()=>!dirty||confirm('Discard unsaved changes? Download a backup first if needed.');
  async function open(key,head){
    if(busy||!discard()) return;
    lock(true);
    try{
      const draft=head?await api.read(key,head):{title:'New project',body:encode(project())};
      if(!disposed) use(key,head,draft);
    }catch(e){fail(e);}finally{lock(false);}
  }
  async function save(copy=false){
    if(busy) return;
    if(values().body.length>100000){
      message('Too large to sync · download a backup');
      return;
    }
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
        id=request.id;parent=request.head;dirty=false;pending=null;
        $('compare').hidden=true;$('note').value='';
        message('Saved');render();history();
        const current=latest.find(r=>r.id===id);
        if(current && current.head!==parent && current.head!==request.parent)
          message('Saved · newer revision available');
      }
    }catch(e){dirty=true;fail(e);}finally{lock(false);}
  }
  for(const k of fields) $(k).oninput=changed;
  $('new').onclick=()=>open(uid(),'');
  $('plain').onclick=()=>{if(!busy&&discard())use(uid(),'',{});};
  $('convert').onclick=()=>{
    const {title,body,note}=values();
    const data=project(title||'Chapter 1',body);
    use(uid(),'',{title:title+' (copy)',body:encode(data)});
    $('note').value=note;changed();
  };
  $('save').onclick=()=>save();
  $('copy').onclick=()=>save(true);
  $('backup').onclick=()=>{
    const data=writer?structuredClone(writer.data()):{id,parent,...values()};
    if(writer)data.author.library={...data.author.library,title:$('title').value,note:$('note').value,id,parent};
    const file=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
    const link=document.createElement('a');
    link.download=backupName($('title').value);
    link.href=URL.createObjectURL(file);
    link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);
  };
  $('import').onclick=()=>$('file').click();
  $('file').onchange=async()=>{
    const file=$('file').files[0];$('file').value='';
    if(!file||busy)return;
    try {
      if(file.size>2000000)throw Error('Choose a backup smaller than 2 MB.');
      const raw=await file.text(),value=JSON.parse(raw);
      if(disposed||busy)return;
      let draft;
      if(!value?.format && typeof value?.body==='string' && typeof value.title==='string'){
        draft={title:value.title,body:value.body,note:value.note};
      }else{
        const data=readProject(raw);
        draft={title:data.author.library?.title||data.story.chapters[0].title,body:encode(data),
          note:data.author.library?.note};
      }
      if(!discard())return;
      use(uid(),'',{...draft,title:String(draft.title||'Untitled').slice(0,111)+' (import)'});
      $('note').value=String(draft.note||'').slice(0,240);
      changed();message('Imported copy · save to share');
    } catch(err){alert('Could not import. '+err.message);}
  };
  $('dismiss').onclick=()=>$('compare').hidden=true;
  $('reload').onclick=()=>{const r=latest.find(r=>r.id===id);if(r)open(id,r.head);};
  $('restore').onclick=()=>{
    if(!discard()) return;
    use(id,parent,selection);
    $('note').value='Restored '+selection.id;
    pending=null;dirty=true;save();
  };
  const previewResult=workflow($,db,email,role,api,()=>({id,parent,dirty,writer,busy}));
  use(uid(),'',{title:'New project',body:encode(project())});
  const stop=api.watch(rows=>{if(!disposed){latest=rows;render();}},fail);
  return ()=>{disposed=true;stop();stopHistory?.();window.removeEventListener('beforeunload',warn);};
}
