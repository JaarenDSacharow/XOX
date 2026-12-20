import {id,scene,chapter,emptyBeat,allScenes,duplicate,incoming,locationOf,routes} from './draft.mjs';
import {check} from './story/index.mjs';
import {eventsOf,factForChoice,matchEvents} from './events.mjs';

function el(tag,cls,...children){
  const element=document.createElement(tag);
  if(cls) element.className=cls;
  element.append(...children);
  return element;
}
function button(label,action,cls=''){
  const b=el('button',cls,label);
  b.onclick=action;
  return b;
}
const pretty=s=>s.replaceAll('_',' ').replace(/^./,ch=>ch.toUpperCase());
const heading=name=>el('div','eyebrow',name);
const group=(...kids)=>el('div','group',...kids);
function field(name,control){
  control.setAttribute('aria-label',name);
  return el('label','field',name,control);
}
const clear=(o,k,v)=>{if(v==='') delete o[k];else o[k]=v;};
function mark(input,path){
  if(path) input.dataset.path=path;
  return input;
}
function select(items,value,action,path){
  const input=el('select');
  for(const [v,label] of items) input.add(new Option(label,v));
  input.value=value??'';
  input.onchange=()=>action(input.value);
  return mark(input,path);
}

export function editor($,initial,changed,previewResult){
  let draft=initial, active=initial.story.manifest.start, current, line=0, mapping=false;
  // Recover legacy choice bindings before titles or captions change.
  for(const {c,s} of allScenes(initial.story)){
    for(const o of s.exit.options??[]){
      const ref=c.id+'/'+o.id;
      for(const [key,value] of Object.entries(o.set??{})){
        if(value && initial.author.labels?.[key]?.startsWith('Picked “'))
          (initial.author.choiceLinks??={})[ref]??=key;
      }
    }
  }
  let checksOpen=false, previousInput;
  const history=[];
  const outline=$('outline'),script=$('script'),preview=$('preview'),checks=$('checks');
  const nodes=()=>allScenes(draft.story);
  const manifest=()=>draft.story.manifest;
  const label=k=>Object.hasOwn(draft.author.labels??{},k)?draft.author.labels[k]:pretty(k);
  const selected=()=>nodes().find(n=>n.c.id===active && n.s.id===current);
  const jump=(node,index=0)=>{
    active=node.c.id;current=node.s.id;line=index;mapping=false;draw();
  };
  function snapshot(input){
    if(!input || previousInput!==input){
      history.push(structuredClone({draft,active,current,line}));
      if(history.length>40) history.shift();
    }
    previousInput=input;
  }
  function notify(){
    changed();
    if(checksOpen) diagnostics();
  }
  function edit(action){
    snapshot();action();draw();notify();
  }
  function undo(){
    if(!history.length) return;
    ({draft,active,current,line}=history.pop());
    mapping=false;draw();notify();
  }
  function text(value,update,path,multi=false,placeholder=''){
    const t=el(multi?'textarea':'input');
    t.value=value||''; t.placeholder=placeholder;
    t.oninput=()=>{
      snapshot(t);update(t.value);notify();stage();
      const b=$('undo');if(b)b.disabled=false;
    };
    t.onblur=()=>{previousInput=null;};
    return mark(t,path);
  }
  function chosen(items,key,action,path,blank='Select…'){
    return select([[ '',blank],...items],key,v=>edit(()=>action(v)),path);
  }
  function asset(row,k,collection,path,empty,extra=[]){
    const keys=manifest()[collection];
    const list=new Set([...keys,...extra]);
    if(row[k]) list.add(row[k]);
    const options=[['',empty],...[...list].map(v=>[v,label(v)]),['+','+ Add '+k]];
    const input=select(options,row[k],value=>{
      if(value==='+'){
        const name=prompt('New '+k+' name')?.trim();
        if(!name) {input.value=row[k]||'';return;}
        const key=id();
        edit(()=>{
          keys.push(key);
          (draft.author.labels??={})[key]=name;
          row[k]=key;
        });
      } else edit(()=>clear(row,k,value));
    },path+'/'+k);
    return input;
  }
  function move(list,i,delta,after){
    const b=button(delta<0?'↑':'↓',()=>edit(()=>{
      list.splice(i+delta,0,...list.splice(i,1));
      after(i+delta);
    }));
    b.disabled=!list[i+delta];
    b.title=b.ariaLabel=delta<0?'Move up':'Move down';
    return b;
  }
  function stage(){
    const node=selected();
    if(!node)return;
    const s=node.s,b=s.beats[line];
    const picture=el('div','picture');
    picture.append(document.getElementById('stageArt').content.cloneNode(true));
    picture.classList.toggle('right',b?.side==='right');
    picture.classList.toggle('empty',!b?.speaker&&!b?.portrait);
    picture.append(el('span','stamp',s.background?label(s.background):'Backdrop pending'));
    const who=b?.speaker?label(b.speaker):'Narration';
    const details=[b?.portrait&&label(b.portrait),b?.expression&&label(b.expression)].filter(Boolean);
    const caption=el('div','caption',el('b','',who),el('p','',b?.text?.trim()||
      (b?'[Dialogue pending]':'[Scene transition]')));
    preview.replaceChildren(heading('Live stage'),el('div','stage',picture,caption),
      el('small','',details.length?'Placeholder · '+details.join(' / '):'Placeholder artwork'));
  }
  function showLine(i){
    line=i;
    for(const card of script.querySelectorAll('.beat')) card.classList.toggle('selected',+card.dataset.index===line);
    stage();
  }
  function drawOutline(node){
    const {c,s,j,i}=node;
    const list=el('div','scenes');
    c.scenes.forEach((item,index)=>{
      const b=button('',()=>jump(nodes().find(n=>n.s===item)),item===s?'current':'');
      b.append(el('span','number',String(index+1).padStart(2,'0')),
        el('span','',item.title||'Untitled',el('small','',pretty(item.exit.type)+(item.id===c.entry?' · Entry':''))));
      list.append(b);
    });
    const chapters=draft.story.chapters;
    outline.replaceChildren(heading('Story outline'),
      field('Chapter',select(chapters.map(a=>[a.id,a.title||'Untitled']),c.id,
        v=>jump(nodes().find(n=>n.c.id===v&&n.s.id===n.c.entry)||nodes().find(n=>n.c.id===v)))),
      button('+ Chapter',()=>edit(()=>{
        const next=chapter('Chapter '+(chapters.length+1));
        chapters.push(next);active=next.id;current=next.entry;line=0;mapping=false;
      })),
      field('Chapter title',text(c.title,v=>{
        c.title=v;outline.querySelector('select').selectedOptions[0].textContent=v||'Untitled';
      },'/chapters/'+i+'/title')),
      field('Entry scene',select(c.scenes.map(a=>[a.id,a.title||'Untitled']),c.entry,
        v=>edit(()=>c.entry=v),'/chapters/'+i+'/entry')),
      group(heading('Scenes'),button('+ Scene',()=>edit(()=>{
        const next=scene('Scene '+(c.scenes.length+1));c.scenes.push(next);
        current=next.id;line=0;mapping=false;
      }))),list,
      button(mapping?'← Writing view':'Branch map',()=>{mapping=!mapping;draw();},'wide'));
  }
  function drawBeat(node,b,i){
    const list=node.s.beats,p=node.path+'/beats/'+i;
    const card=el('article','beat'+(i===line?' selected':''));
    card.dataset.index=i;
    card.onfocusin=()=>showLine(i);
    const placeholder=el('input');placeholder.type='checkbox';placeholder.checked=!!b.placeholder;
    placeholder.onchange=()=>edit(()=>b.placeholder=placeholder.checked);
    const t=text(b.text,v=>{
      b.text=v;
      if(v.trim() && b.placeholder && !t.dataset.typed){
        b.placeholder=false;placeholder.checked=false;
      }
      t.dataset.typed='yes';
    },p+'/text',true,'Write dialogue or narration…');
    card.append(group(el('b','line-no','Line '+(i+1)),
      mark(el('label','check',placeholder,'Placeholder'),p+'/placeholder'),
      move(list,i,-1,k=>line=k),move(list,i,1,k=>line=k),
      button('Remove',()=>edit(()=>{list.splice(i,1);line=Math.max(0,i-1);}))),
      el('div','assets',
        field('Speaker',asset(b,'speaker','speakers',p,'Narration')),
        field('Expression',asset(b,'expression','expressions',p,'Neutral')),
        field('Portrait',asset(b,'portrait','portraits',p,'Silhouette',manifest().speakers)),
        field('Position',select([['left','Left'],['right','Right']],b.side||'left',
          v=>edit(()=>b.side=v),p+'/side'))),t,conditions(b,p));
    return card;
  }
  function remove(node){
    const links=incoming(draft.story,node);
    const refs=links.map(r=>r.from.c.title+' / '+r.from.s.title+' — '+r.label);
    if(node.c.entry===node.s.id) refs.push('Chapter entry');
    if(!confirm('Delete “'+node.s.title+'”?\nIncoming links\n'+(refs.join('\n')||'None')+
        '\nAffected links will need new destinations. Undo restores the scene.'))return;
    edit(()=>{
      const {c,s,j}=node;
      c.scenes.splice(j,1);
      if(c.entry===s.id)c.entry=c.scenes[0].id;
      for(const {row} of links){
        if(typeof row.target==='string')row.target='';
        else row.target.scene='';
      }
      if(draft.author.notes)delete draft.author.notes[s.id];
      current=c.scenes[Math.min(j,c.scenes.length-1)].id;line=0;
    });
  }
  function draw(){
    previousInput=null;
    const node=selected()||nodes().find(n=>n.c.id===active&&n.s.id===n.c.entry)||nodes()[0];
    const {s,c,path,j}=node;
    active=c.id;current=s.id;
    line=Math.max(0,Math.min(line,s.beats.length-1));
    drawOutline(node);
    stage();
    const back=button('Undo',undo);back.id='undo';back.disabled=!history.length;
    const del=button('Delete',()=>remove(node));del.disabled=c.scenes.length===1;
    const tools=group(heading('Scene '+(j+1)),back,move(c.scenes,j,-1,()=>{}),move(c.scenes,j,1,()=>{}),
      button('Duplicate',()=>edit(()=>{
        const copy=duplicate(node,draft);current=copy.id;
        if(draft.author.notes?.[s.id]) draft.author.notes[current]=draft.author.notes[s.id];
      })),del);
    script.replaceChildren();
    if(mapping){script.append(branchMap());return;}
    const title=text(s.title,v=>{
      s.title=v;outline.querySelector('.current span:last-child').firstChild.textContent=v||'Untitled';
      outline.querySelectorAll('select')[1].options[j].textContent=v||'Untitled';
    },path+'/title');
    script.append(tools,el('div','scene-title',field('Scene title',title),
      field('Background',asset(s,'background','backgrounds',path,'Temporary',['gym','street','arena']))),
      ...s.beats.map((b,i)=>drawBeat(node,b,i)),
      button('+ Dialogue line',()=>{
        edit(()=>{s.beats.push(emptyBeat());line=s.beats.length-1;});
        script.querySelector('.beat.selected textarea').focus();
      },'wide'),
      exitPanel(node),
      field('Private scene notes',text(draft.author.notes?.[s.id],v=>(draft.author.notes??={})[s.id]=v,
        '',true,'For the writing team only')));
  }
  // "Show if": a searchable picker of every fact, fight and choice (events.mjs). A choice is
  // stored as a fact that option sets, so the chapter format never changes (owner, 2026-12-20).
  function eventPicker(value,onPick,path){
    const all=()=>eventsOf(draft.story,draft.author.labels??{});
    const current=all().find(e=>e.value===value);
    const wrap=el('div','event-pick');
    const input=mark(el('input'),path);
    input.type='search';
    input.value=current?current.title:'Missing condition';
    input.placeholder='Search facts, fights and choices…';
    input.setAttribute('aria-label','Show if event');
    input.setAttribute('role','combobox');
    input.setAttribute('aria-autocomplete','list');
    input.setAttribute('aria-expanded','false');
    const list=el('div','event-list');
    list.setAttribute('role','listbox');
    list.hidden=true;
    const options=()=>[...list.querySelectorAll('[role=option]')];
    function show(query){
      const found=matchEvents(all(),query).slice(0,40);
      list.replaceChildren(...found.map(e=>{
        const b=el('button','event-option',el('b','',e.title),el('small','',e.detail));
        b.type='button';
        b.setAttribute('role','option');
        b.setAttribute('aria-selected',String(e.value===value));
        b.onmousedown=ev=>ev.preventDefault();
        b.onclick=()=>onPick(e.value);
        return b;
      }));
      if(!found.length) list.append(el('div','event-empty','Nothing matches. Try another word, or make a new fact.'));
      const more=button('+ New fact',()=>onPick('+'),'event-new');
      more.setAttribute('role','option');
      more.onmousedown=ev=>ev.preventDefault();
      list.append(more);
      list.hidden=false;
      input.setAttribute('aria-expanded','true');
    }
    function hide(){
      list.hidden=true;
      input.setAttribute('aria-expanded','false');
      input.value=current?current.title:'Missing condition';
    }
    input.onfocus=()=>{input.select();show('');};
    input.oninput=()=>show(input.value);
    input.onblur=()=>setTimeout(()=>{if(!wrap.contains(document.activeElement)) hide();},120);
    wrap.onkeydown=e=>{
      const opts=options(),at=opts.indexOf(document.activeElement);
      if(e.key==='ArrowDown'){e.preventDefault();(opts[at+1]||opts[0])?.focus();}
      else if(e.key==='ArrowUp'){e.preventDefault();at<=0?input.focus():opts[at-1].focus();}
      else if(e.key==='Enter'&&document.activeElement===input){e.preventDefault();opts[0]?.click();}
      else if(e.key==='Escape'&&!list.hidden){e.preventDefault();e.stopPropagation();hide();input.blur();}
    };
    wrap.addEventListener('focusout',()=>setTimeout(()=>{if(!wrap.contains(document.activeElement)) hide();},120));
    wrap.append(input,list);
    return wrap;
  }
  function conditions(row,p){
    const box=mark(el('div','logic'),p+'/when');
    for(const [i,t] of (row.when||[]).entries()){
      const path=p+'/when/'+i;
      const value=t.fact?'fact/'+t.fact:'encounter/'+t.encounter;
      const pick=eventPicker(value,v=>{
        if(v==='+') return createFact(k=>row.when[i]={fact:k,is:true});
        const [kind,...rest]=v.split('/');
        if(kind==='choice') return edit(()=>{
          const k=factForChoice(draft.story,draft.author.labels??={},rest[0],rest[1],rest[2],id,draft.author.choiceLinks??={});
          row.when[i]={fact:k,is:true};
        });
        edit(()=>row.when[i]={[kind]:rest.join('/'),is:kind==='fact'?true:'win'});
      },path+(t.fact?'/fact':'/encounter'));
      const states=t.fact?[['true','Yes'],['false','No']]:['win','loss','draw','unset'].map(k=>[k,pretty(k)]);
      const is=select(states,String(t.is),v=>edit(()=>{
        t.is=t.fact?v==='true':v;
      }),path+'/is');
      is.setAttribute('aria-label',t.fact?'Is it so':'Fight result');
      box.append(group('Show if',pick,is,button('Remove',()=>edit(()=>row.when.splice(i,1)))));
    }
    box.append(button('+ Show if',()=>{
      const first=manifest().facts[0];
      const fight=nodes().find(n=>n.s.exit.type==='fight');
      if(first)edit(()=>(row.when??=[]).push({fact:first,is:true}));
      else if(fight)edit(()=>(row.when??=[]).push({encounter:fight.s.exit.id,is:'win'}));
      else createFact(k=>(row.when??=[]).push({fact:k,is:true}));
    },'subtle'));
    return box;
  }
  function createFact(apply){
    const name=prompt('Name a fact to remember, e.g. Promised to return')?.trim();
    if(!name){draw();return;}
    const found=manifest().facts.find(k=>label(k).toLowerCase()===name.toLowerCase());
    edit(()=>{
      const key=found||id();
      if(!found){
        manifest().facts.push(key);
        (draft.author.labels??={})[key]=name;
      }
      apply(key);
    });
  }
  function effects(row,p){
    const box=el('div','logic');
    for(const [k,v] of Object.entries(row.set||{})){
      box.append(group('Remember',el('b','',label(k)),select([['true','Yes'],['false','No']],String(v),
        value=>edit(()=>row.set[k]=value==='true'),p+'/set/'+k),
        button('Remove',()=>edit(()=>delete row.set[k]))));
    }
    const add=k=>(row.set??={})[k]=true;
    const unused=manifest().facts.filter(k=>!Object.hasOwn(row.set||{},k));
    box.append(select([['','+ Remember…'],...unused.map(k=>[k,label(k)]),['+','+ New fact']],'',
      k=>{if(k==='+')createFact(add);else if(k)edit(()=>add(k));},p+'/set'));
    return box;
  }
  function target(node,row,p,name){
    const {c,s}=node;
    const key=locationOf(c,row.target);
    const list=nodes().filter(n=>s.exit.type==='transfer'?n.c!==c:s.exit.type==='next'?n.c===c:true);
    const set=n=>row.target=n.c===c?n.s.id:{chapter:n.c.id,scene:n.s.id};
    const pick=select([['','Choose destination…'],...list.map(n=>[n.key,n.c.title+' / '+n.s.title])],
      list.some(n=>n.key===key)?key:'',v=>edit(()=>{
        if(v)set(list.find(n=>n.key===v));
        else row.target=s.exit.type==='transfer'?{chapter:'',scene:''}:'';
      }),p+'/target');
    pick.ariaLabel=name+' destination';
    const open=button('Open',()=>jump(list.find(n=>n.key===key)));
    open.disabled=!pick.value;
    const transfer=s.exit.type==='transfer';
    const create=button(transfer?'+ Create chapter':'+ Create scene',()=>{
      const title=prompt(transfer?'Chapter name':'Scene name',name+' aftermath')?.trim();
      if(!title)return;
      edit(()=>{
        if(transfer){
          const next=chapter(title);draft.story.chapters.push(next);
          set({c:next,s:next.scenes[0]});
        }else{
          const next=scene(title);c.scenes.push(next);set({c,s:next});
        }
      });
    });
    if(s.exit.type!=='fight')return group(pick,open,create);
    const play=button('Preview from here',()=>previewResult(node.key,name.toLowerCase()));
    play.disabled=!pick.value;
    return group(pick,open,create,play);
  }
  function exitPanel(node){
    const {s,path}=node,e=s.exit,p=path+'/exit';
    const panel=mark(el('section','exits'),p);
    const types=[['end','End story'],['next','Next scene'],['choice','Player choice'],['fight','Fight'],['transfer','Next chapter']];
    const option=()=>({id:id(),label:'',target:''});
    const picker=select(types,e.type,v=>{
      if((routes(e).some(([,r])=>typeof r.target==='object'||r.target)||e.type==='choice') &&
          !confirm('Replace this exit and its routes? You can undo this change.')){picker.value=e.type;return;}
      edit(()=>{
        const next={type:v};
        if(v==='fight')Object.assign(next,{id:id(),preset:manifest().presets[0]||'training_club',
          win:{target:''},loss:{target:''},draw:{target:''}});
        if(v==='choice') next.options=[option(),option()];
        if(v==='next')next.target='';
        if(v==='transfer')next.target={chapter:'',scene:''};
        s.exit=next;
      });
    },p+'/type');
    panel.append(heading('After this scene'),field('Exit',picker));
    if(e.type==='fight'){
      panel.append(field('Fight preset',select(manifest().presets.map(k=>[k,pretty(k)]),e.preset,
        v=>edit(()=>e.preset=v),p+'/preset')));
    }
    routes(e).forEach(([name,row,suffix],i)=>{
      const dest=p+suffix;
      const block=mark(el('div','route'),dest);
      if(e.type==='choice'){
        block.append(group(el('b','','Option '+(i+1)),move(e.options,i,-1,()=>{}),move(e.options,i,1,()=>{}),
          button('Remove',()=>edit(()=>e.options.splice(i,1)))),
          field('Choice text',text(row.label,v=>row.label=v,dest+'/label')),conditions(row,dest));
      }else block.append(el('b','',name));
      block.append(target(node,row,dest,name));
      if(e.type==='fight'||e.type==='choice') block.append(effects(row,dest));
      panel.append(block);
    });
    if(e.type==='choice')panel.append(mark(button('+ Option',()=>edit(()=>e.options.push(option()))),p+'/options'));
    const links=incoming(draft.story,node);
    panel.append(el('small','',links.length+' incoming '+(links.length===1?'link':'links')));
    for(const {from,label} of links)panel.append(button(from.s.title+' · '+label,()=>jump(from),'subtle'));
    return panel;
  }
  function branchMap(){
    const map=el('section','map',heading('Branch map'),el('small','','Select a scene to write, or an arrow to edit its route.'));
    const list=nodes();
    const find=new Map(list.map(n=>[n.key,n]));
    for(const n of list){
      if(n.j===0)map.append(el('h3','',n.c.title));
      const source=button('',()=>jump(n),'source');
      source.append(n.s.title||'Untitled',el('small','',pretty(n.s.exit.type)+' · '+incoming(draft.story,n).length+' in'));
      const links=el('div','links');
      for(const [title,row,suffix] of routes(n.s.exit)){
        const next=find.get(locationOf(n.c,row.target));
        const arrow=button(title+' →',()=>focus(n.path+'/exit'+suffix+'/target'),'arrow');
        const dest=button(next?(n.c===next.c?'':next.c.title+' / ')+next.s.title:'Connect…',
          ()=>next?jump(next):arrow.click(),next?'dest':'missing');
        links.append(el('div','edge',arrow,dest));
      }
      if(!links.childElementCount)links.append(el('small','',n.s.exit.type==='end'?'Story ends':'Add an option'));
      map.append(el('div','fork',source,links));
    }
    return map;
  }
  function focus(path){
    const bits=path.split('/');
    const i=Number(bits[2]),j=Number(bits[4]);
    const node=nodes().find(n=>n.i===i && n.j===(Number.isInteger(j)?j:0));
    jump(node||selected(),bits[5]==='beats'?Number(bits[6]):0);
    const fields=[...document.querySelectorAll('#desk [data-path]')];
    let control;
    while(path&&!control){
      control=fields.find(f=>f.dataset.path===path);
      path=path.slice(0,path.lastIndexOf('/'));
    }
    if(!control)control=script.querySelector('input');
    control.scrollIntoView({block:'center'});
    (control.querySelector('select, input, textarea, button')||control).focus({preventScroll:true});
    control.classList.add('highlight');
    setTimeout(()=>control.classList.remove('highlight'),2000);
  }
  function diagnostics(){
    const results=check(draft.story);
    const errors=results.filter(r=>r.severity==='error').length;
    const summary=button('Check story',()=>{checksOpen=!checksOpen;diagnostics();},'wide primary');
    checks.replaceChildren(summary);
    if(!checksOpen)return;
    checks.append(el('strong','',errors+' errors · '+(results.length-errors)+' warnings'));
    for(const d of results.sort((a,b)=>a.severity.localeCompare(b.severity))){
      const parts=d.path.split('/');
      const c=draft.story.chapters[parts[2]],s=c?.scenes[parts[4]];
      const b=button('',()=>focus(d.path),d.severity);
      b.append(el('b','',[c?.title,s?.title,parts[5]==='beats'?'Line '+(+parts[6]+1):null,
        ['win','loss','draw'].includes(parts[6])?pretty(parts[6]):null].filter(Boolean).join(' / ')),
        el('small','',d.message));
      checks.append(b);
    }
  }
  draw();diagnostics();
  return {data:()=>draft,selected};
}
