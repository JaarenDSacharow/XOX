import {player} from './story/player.mjs';
import {publication,checked} from './publication.mjs';
import {check} from './story/index.mjs';

function tag(name,cls,...children){
  const node=document.createElement(name);
  node.className=cls;
  node.append(...children);
  return node;
}
const group=(...kids)=>tag('div','group',...kids);
const title=text=>tag('div','eyebrow',text);
const hint=text=>tag('p','hint',text);
const pretty=k=>k.replaceAll('_',' ').replace(/^./,s=>s.toUpperCase());

export function workflow($,db,email,role,api,current){
  const service=publication(db,email,api);
  const dialog=$('workflow'),body=tag('section','flow-body'),status=tag('div','flow-error');
  status.setAttribute('role','alert');
  let generation=0;
  const active=n=>dialog.isConnected&&dialog.open&&generation===n;
  dialog.onclose=()=>{generation++;body.replaceChildren();};
  function button(text,fn,primary=false){
    const b=tag('button',primary?'primary':'',text);
    b.onclick=async()=>{
      status.textContent='';
      b.disabled=true;
      try{await fn();}
      catch(e){status.textContent=e.issues?.find(i=>i.severity==='error')?.message ??
        (e.code==='permission-denied'?'Access denied or revision already reviewed. Refresh the queue.':e.message);}
      finally{b.disabled=false;}
    };
    return b;
  }
  function open(name){
    if(current().busy)return false;
    generation++;
    status.textContent='';
    body.replaceChildren();
    dialog.replaceChildren(group(title(name),button('Close',()=>dialog.close())),status,body);
    if(!dialog.open)dialog.showModal();
    return true;
  }
  function save(text,name){
    if(!dialog.isConnected||!dialog.open)return;
    const a=tag('a','');
    a.href=URL.createObjectURL(new Blob([text],{type:'application/json'}));
    a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  }
  function rehearse(data,selected,returnTo,revision,result){
    if(!open(revision?'Review · '+revision:'Rehearsal'))return;
    const issues=check(data.story),errors=issues.filter(d=>d.severity==='error');
    if(returnTo)body.append(button('Back to reviews',returnTo));
    if(errors.length){
      body.append(hint('Use Check story to fix '+errors.length+' error(s) before playing.'),hint(errors[0].message));
      return;
    }
    const story=checked(data), names=data.author.labels??{};
    const entry=tag('select','');
    entry.setAttribute('aria-label','Start at');
    entry.add(new Option('Story opening',''));
    for(const c of story.chapters)for(const s of c.scenes)
      entry.add(new Option(c.title+' / '+s.title+(c.entry===s.id?' · Entry':''),c.id+'/'+s.id));
    if(selected)entry.value=selected;
    const screen=tag('div','play-grid');
    let run;
    function start(){
      run=player(story,entry.value||undefined,names);
      if(result){
        while(run.view().beat)run.advance();
        run.advance(run.view().actions.findIndex(a=>a.result===result));
      }
      render();
    }
    entry.onchange=()=>{result=null;start();};
    body.append(group(entry,button('Restart',start),button('Export test',()=>save(JSON.stringify(story,null,2),'xox-test'))),
      hint(issues.length+' warnings · Test facts and results stay in this window.'),screen);
    function render(){
      const {c,s,beat,actions,results,trail,facts}=run.view();
      const art=document.getElementById('stageArt').content.cloneNode(true);
      const speaker=beat?.speaker?pretty(beat.speaker):'Narration';
      const caption=beat?(beat.text?.trim()?beat.text:'['+speaker+' · dialogue pending]'):
        ({fight:'Simulate a result',choice:'Choose a response',end:'End of story'}[s.exit.type]??'Continue the story');
      const stage=tag('div','stage',tag('div','picture '+(beat?.speaker?beat.side??'left':'empty'),art),
        tag('div','caption',tag('b','',beat?speaker:pretty(s.exit.type)),tag('p','',caption)));
      const back=button('Back',()=>{run.back();render();});
      back.disabled=!trail.length;
      const controls=group(back,...actions.map((a,i)=>button(a.label,()=>{run.advance(i);render();},true)));
      const info=[s.background||'Temporary backdrop',beat?.speaker?'Silhouette':'',beat?.expression||'',!beat&&s.exit.preset||''].filter(Boolean);
      const panel=tag('div','',title(c.title),tag('h2','',s.title),stage,hint(info.join(' · ')),controls);
      const side=tag('aside','play-state',title('Test facts'));
      for(const k of Object.keys(facts)){
        const box=tag('input','');box.type='checkbox';box.checked=facts[k];
        box.onchange=()=>{run.toggle(k);render();};
        side.append(tag('label','group',box,Object.hasOwn(names,k)?names[k]:pretty(k)));
      }
      if(!Object.keys(facts).length)side.append(hint('No facts declared.'));
      for(const chapter of story.chapters)for(const scene of chapter.scenes){
        if(scene.exit.type==='fight'&&Object.hasOwn(results,scene.exit.id))
          side.append(hint(scene.title+' · '+pretty(results[scene.exit.id])));
      }
      side.append(title('Route'),tag('ol','',...trail.map(t=>tag('li','',t))),tag('strong','',s.title));
      screen.replaceChildren(panel,side);
    }
    start();
  }
  async function queue(){
    if(!open('Review & release'))return;
    const n=generation, director=role()==='director';
    body.append(hint('Loading saved revisions…'));
    const [reviews,releases]=await Promise.all([service.reviews(),service.releases()]);
    if(!active(n))return;
    const {id,parent,dirty,writer}=current();
    const chosen=new Set();
    body.replaceChildren();
    if(parent&&!dirty&&writer&&!reviews.some(r=>r.project===id&&r.revision===parent)){
      body.append(group(button('Submit for review',async()=>{
        await service.submit(id,parent);if(active(n))await queue();
      },true),hint('Saved revision · '+parent)));
    }else body.append(hint('Save a new scene-based revision to submit it. Each revision can be submitted once.'));
    body.append(title('Review queue'),button('Refresh',queue));
    if(!reviews.length)body.append(hint('No submissions yet.'));
    for(const r of reviews){
      const card=tag('article','review',group(tag('b','',r.title||'Untitled'),title(r.state)),
        hint(r.author+' · '+r.created.toDate().toLocaleString()+' · '+r.revision));
      const actions=group(button('Preview revision',async()=>{
        const data=await service.read(r);if(active(n))rehearse(data,null,queue,r.revision);
      }));
      if(r.note||r.reviewer)card.append(hint(r.reviewer+' · '+(r.note||'Approved')));
      if(director&&r.state==='submitted'){
        const note=tag('textarea','');note.placeholder='Feedback for the writer';note.maxLength=2000;
        note.setAttribute('aria-label','Review feedback');
        card.append(note);
        for(const [label,state] of [['Request changes','returned'],['Approve','approved']]){
          actions.append(button(label,async()=>{
            if(!note.value.trim()&&state==='returned')throw Error('Add feedback for the writer.');
            if(!confirm(label+' for revision '+r.revision+'?'))return;
            await service.decide(r,state,note.value.trim());if(active(n))await queue();
          },state==='approved'));
        }
      }
      if(director&&r.state==='approved'){
        const box=tag('input','');box.type='checkbox';
        box.onchange=()=>box.checked?chosen.add(r.id):chosen.delete(r.id);
        actions.append(tag('label','group',box,'Include in release'));
      }
      card.append(actions);body.append(card);
    }
    body.append(title('Frozen releases'));
    if(director)body.append(hint('Select up to eight approved projects above. The first selected supplies the opening.'),
      button('Freeze release',async()=>{
        if(!chosen.size)throw Error('Select approved revisions first.');
        if(!confirm('Freeze '+chosen.size+' approved project(s)?'))return;
        await service.freeze([...chosen]);if(active(n))await queue();
      },true));
    for(const r of releases){
      const card=tag('article','review',tag('strong','',r.created.toDate().toLocaleString()),
        hint('Catalogue · '+r.version),...r.ids.map(k=>{
          const item=reviews.find(v=>v.id===k);
          return hint(item?item.title+' · '+item.revision:k);
        }));
      if(director)card.append(button('Download release',async()=>{
        const {text}=await service.exportRelease(r);if(active(n))save(text,'xox-release-'+r.version.slice(0,12));
      }));
      body.append(card);
    }
  }
  $('play').onclick=()=>{
    const {writer}=current();
    if(writer)rehearse(writer.data(),writer.selected()?.key);
  };
  $('reviews').onclick=()=>queue().catch(e=>{status.textContent=e.message;});
  return (key,result)=>rehearse(current().writer.data(),key,null,null,result);
}
