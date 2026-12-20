// Shared by the browser and the Node checker. Only plain JSON data crosses this boundary.
export const PLAYABLE = 'xox-playable/v1';
export const BACKUP = 'xox-backup/v1';
const record = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const text = x => typeof x === 'string' && x.trim().length > 0;
const key = x => typeof x === 'string' && /^[a-z][a-z0-9_-]{0,63}$/.test(x);
const boolean = x => typeof x === 'boolean';
const oneOf = (...values) => x => values.includes(x);
const pointer = (path,k) => path + '/' + String(k).replaceAll('~','~0').replaceAll('/','~1');

export function checkShape(bundle) {
  const issues = [];
  const error = (path,code,message) => issues.push({severity:'error',path,code,message});
  function inspect(value,rule,path) {
    if(typeof rule === 'function') {
      if(!rule(value,path)) error(path,'invalid-value','Expected '+rule.name+' or a supported value.');
    } else if(Array.isArray(rule)) {
      if(!Array.isArray(value)) return error(path,'invalid-list','Expected a list.');
      value.forEach((item,i)=>inspect(item,rule[0],pointer(path,i)));
    } else {
      if(!record(value)) return error(path,'invalid-record','Expected a record.');
      for(const k of Object.keys(value)) {
        if(k.endsWith('?') || !(Object.hasOwn(rule,k) || Object.hasOwn(rule,k+'?')))
          error(pointer(path,k),'unknown-field','Remove unsupported field.');
      }
      for(const [field,child] of Object.entries(rule)) {
        const k=field.replace(/\?$/,'');
        if(Object.hasOwn(value,k)) inspect(value[k],child,pointer(path,k));
        else if(field===k) error(pointer(path,k),'required','Supply '+k+'.');
      }
    }
  }
  function target(value,path) {
    if(typeof value==='string') return key(value);
    inspect(value,{chapter:key,scene:key},path);
    return true;
  }
  function assignments(value,path) {
    if(!record(value)) return false;
    for(const [k,v] of Object.entries(value))
      if(!key(k)||!boolean(v)) error(pointer(path,k),'assignment','Choose a fact and true or false.');
    return true;
  }
  function condition(value,path) {
    if(!record(value)) return false;
    inspect(value,Object.hasOwn(value,'fact') ? {fact:key,is:boolean}
      : {encounter:key,is:oneOf('win','loss','draw','unset')},path);
    return true;
  }
  const route = {target,'set?':assignments};
  const exits = {
    end:{},next:{target:key}, transfer:{target:{chapter:key,scene:key}},
    choice:{options:[{id:key,label:text,'when?':[condition],...route}]},
    fight:{id:key,preset:key,win:route,loss:route,draw:route}
  };
  function exit(value,path) {
    if(!record(value)) return false;
    if(typeof value.type!=='string' || !Object.hasOwn(exits,value.type))
      error(path+'/type','exit-type','Choose next, transfer, choice, fight or end.');
    else inspect(value,{type:key,...exits[value.type]},path);
    return true;
  }
  const beat={id:key,'text?':s=>typeof s==='string','placeholder?':boolean,
    'speaker?':key,'portrait?':key,'expression?':key,'side?':oneOf('left','right'),'when?':[condition]};
  const scene={id:key,title:text,'background?':key,beats:[beat],exit};
  const manifest={start:key,speakers:[key],expressions:[key],portraits:[key],
    backgrounds:[key],facts:[key],presets:[key]};
  inspect(bundle,{format:oneOf(PLAYABLE),manifest,chapters:[{id:key,title:text,entry:key,scenes:[scene]}]},'');
  return issues;
}

export function backup(story, author={}) {
  if(!record(story)||!record(author)) throw TypeError('Expected story and author records.');
  return JSON.stringify({format:BACKUP,story,author},null,2);
}
export function restore(json) {
  const value=JSON.parse(json);
  if(value?.format!==BACKUP || !record(value.story) || !record(value.author))
    throw TypeError('Unsupported project backup.');
  return value;
}
