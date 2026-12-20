import {BACKUP,PLAYABLE,restore,checkShape} from './story/format.mjs';
import {importPlayable} from './story/index.mjs';

export const id=()=> 'x'+crypto.randomUUID();
export const emptyBeat=()=>({id:id(),text:'',placeholder:true});
export const scene=(title='New scene')=>({id:id(),title,beats:[emptyBeat()],exit:{type:'end'}});
export function chapter(title='New chapter'){
  const first=scene('Opening');
  return {id:id(),title,entry:first.id,scenes:[first]};
}
export function project(title='Chapter 1',body=''){
  const c=chapter(title);
  if(body) Object.assign(c.scenes[0].beats[0],{text:body,placeholder:false});
  return {format:BACKUP,story:{format:PLAYABLE,manifest:{
    start:c.id,speakers:['rin','coach'],portraits:[],expressions:['neutral','focused','hurt','happy','angry','surprised'],
    backgrounds:[],presets:['training_club'],facts:[]},chapters:[c]},
    author:{notes:{},labels:{},layout:{}}};
}
export function readProject(data){
  const parsed=JSON.parse(data);
  if(parsed?.format===PLAYABLE) return {format:BACKUP,story:importPlayable(data),author:{}};
  const draft=restore(data);
  const issues=checkShape(draft.story);
  // Allow the editor's unfinished names, captions and destinations. Never
  // accept an unknown field, executable structure or unsupported data type.
  const invalid=issues.find(d=>{
    const unfinished=/\/(title|label|target|target\/chapter|target\/scene)$/.test(d.path);
    if(!unfinished||d.code!=='invalid-value') return true;
    const value=d.path.split('/').slice(1).reduce((o,k)=>o?.[k],draft.story);
    return typeof value!=='string'||value.trim()!=='';
  });
  if(invalid) throw Error(invalid.path+' — '+invalid.message);
  if(!draft.story.chapters.length || draft.story.chapters.some(c=>!c.scenes.length))
    throw Error('A project needs a chapter with a scene.');
  for(const key of ['labels','notes','layout','library','choiceLinks']){
    const map=draft.author[key];
    if(map!==undefined && (!map||typeof map!=='object'||Array.isArray(map)))
      throw Error('Invalid draft '+key);
    if(['notes','labels'].includes(key)&&Object.values(map||{}).some(v=>typeof v!=='string'))
      throw Error('Expected text in '+key);
  }
  return draft;
}
export function decode(body){
  if(!body?.startsWith('{"format":"xox-backup/v1",')) return null;
  return readProject(body);
}
export function encode(draft){
  return JSON.stringify({format:BACKUP,story:draft.story,author:draft.author});
}
export function routes(exit){
  switch(exit.type){
    case 'choice': return exit.options.map((row,i)=>[row.label||'Option '+(i+1),row,'/options/'+i]);
    case 'fight': return ['win','loss','draw'].map(k=>[k[0].toUpperCase()+k.slice(1),exit[k],'/'+k]);
    case 'end': return [];
    default: return [[exit.type==='transfer'?'Chapter':'Next',exit,'']];
  }
}
export function locationOf(c,t){
  return typeof t==='string'?c.id+'/'+t:t.chapter+'/'+t.scene;
}
export function allScenes(story){
  return story.chapters.flatMap((c,i)=>c.scenes.map((s,j)=>({
    c,s,i,j,key:c.id+'/'+s.id,path:'/chapters/'+i+'/scenes/'+j
  })));
}
export function incoming(story,node){
  return allScenes(story).flatMap(from=>routes(from.s.exit)
    .filter(([,r])=>locationOf(from.c,r.target)===node.key)
    .map(([label,row,path])=>({from,label,row,path})));
}
export function duplicate(node,draft){
  const copy=structuredClone(node.s);
  copy.id=id();
  copy.title+=' (copy)';
  for(const beat of copy.beats) beat.id=id();
  const exit=copy.exit;
  if(exit.type==='fight') exit.id=id();
  if(exit.type==='choice') for(const option of exit.options){
    const old=draft?.author.choiceLinks?.[node.c.id+'/'+option.id];
    option.id=id();
    if(old && option.set?.[old]===true){
      delete option.set[old];
      if(!Object.keys(option.set).length)delete option.set;
    }
  }
  for(const [,row] of routes(exit)) if(locationOf(node.c,row.target)===node.key) row.target=copy.id;
  node.c.scenes.splice(node.j+1,0,copy);
  return copy;
}

/** A backup's file name: the project title and the local date, e.g. "Film room 2026-12-20.draft.json".
 * Characters Windows and macOS refuse in a file name are dropped; an empty title is "Untitled project". */
export function backupName(title,date=new Date()){
  const clean=String(title??'').replace(/[<>:"/\\|?*\u0000-\u001f]/g,' ').replace(/\s+/g,' ').trim().replace(/[. ]+$/,'').slice(0,80).trim();
  const day=[date.getFullYear(),date.getMonth()+1,date.getDate()].map(n=>String(n).padStart(2,'0')).join('-');
  return (clean||'Untitled project')+' '+day+'.draft.json';
}
