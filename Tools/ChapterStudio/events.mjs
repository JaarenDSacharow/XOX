// The events a "Show if" test can name, for the editor's searchable picker.
// The chapter format tests only facts (yes/no) and fight results (win/loss/draw/unset).
// A choice is offered too: picking "Player chose X" uses a fact that option sets, so the saved
// format never changes (owner, 2026-12-20).
import {allScenes,routes} from './draft.mjs';

const pretty=s=>s.replaceAll('_',' ').replace(/^./,ch=>ch.toUpperCase());
const where=(c,s)=>(c.title||'Untitled chapter')+' / '+(s.title||'Untitled scene');

/** The label a choice's fact gets: what writers see in Show if and Remember. */
export const choiceFactLabel=(option,scene)=>'Picked “'+(option.label||'Untitled option')+'” in '+(scene.title||'Untitled scene');

/**
 * Every event in the project: [{kind, value, title, detail, search}].
 * value: 'fact/<key>', 'encounter/<fight id>' or 'choice/<chapter>/<scene>/<option>'.
 */
export function eventsOf(story,labels={}){
  const label=k=>Object.hasOwn(labels,k)?labels[k]:pretty(k);
  const setBy=new Map(story.manifest.facts.map(k=>[k,[]]));
  const out=[];
  for(const {c,s} of allScenes(story)){
    for(const [name,row] of routes(s.exit)){
      for(const [k,v] of Object.entries(row.set||{})){
        const how=s.exit.type==='fight'?name+' of the fight in '+where(c,s)
          :s.exit.type==='choice'?'Choice “'+name+'” in '+where(c,s):'Leaving '+where(c,s);
        setBy.get(k)?.push((v?'':'cleared by ')+how);
      }
    }
    if(s.exit.type==='fight') out.push({kind:'encounter',value:'encounter/'+s.exit.id,
      title:'Fight · '+(s.title||'Untitled scene'),detail:where(c,s)+' · fight id '+s.exit.id});
    if(s.exit.type==='choice') for(const o of s.exit.options) out.push({kind:'choice',
      value:'choice/'+c.id+'/'+s.id+'/'+o.id,title:'Choice · “'+(o.label||'Untitled option')+'”',detail:where(c,s)});
  }
  const facts=story.manifest.facts.map(k=>({kind:'fact',value:'fact/'+k,title:'Fact · '+label(k),
    detail:setBy.get(k).length?'Set by: '+setBy.get(k).join('; '):'Not set anywhere yet'}));
  return [...facts,...out].map(e=>({...e,search:(e.title+' '+e.detail+' '+e.value).toLowerCase()}));
}

/** The events matching every word of the query (case ignored); all of them for an empty query. */
export function matchEvents(list,query){
  const words=String(query??'').toLowerCase().split(/\s+/).filter(Boolean);
  return list.filter(e=>words.every(w=>e.search.includes(w)));
}

/**
 * The fact that records "the player chose this option": the one the option already sets
 * under its choice label, or a new one (key from newKey()) added to the facts and to the
 * option's set. Mutates story and labels; returns the fact key.
 */
export function factForChoice(story,labels,chapterId,sceneId,optionId,newKey,links={}){
  const c=story.chapters.find(x=>x.id===chapterId);
  const s=c?.scenes.find(x=>x.id===sceneId);
  const o=s?.exit.type==='choice'?s.exit.options.find(x=>x.id===optionId):null;
  if(!o) throw Error('That choice no longer exists.');
  const name=choiceFactLabel(o,s);
  const existing=Object.entries(o.set||{}).find(([k,v])=>v===true&&labels[k]===name);
  const ref=chapterId+'/'+optionId;
  const bound=links[ref];
  const key=bound && o.set?.[bound]===true && story.manifest.facts.includes(bound)
    ? bound : existing?.[0]??newKey();
  links[ref]=key;
  if(!story.manifest.facts.includes(key)) story.manifest.facts.push(key);
  labels[key]=name;
  (o.set??={})[key]=true;
  return key;
}
