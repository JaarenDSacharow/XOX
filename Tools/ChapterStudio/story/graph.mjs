// Paths are JSON Pointers into the playable story, independent of translated titles.
function walk(seeds, adjacent) {
  const visited=new Set(seeds);
  for(const node of visited) for(const next of adjacent(node)) visited.add(next);
  return visited;
}

function checkFight(fight, endings, error) {
  const {win,loss,draw}=fight.outcomes;
  const path=fight.path+'/exit/';
  if(win===loss)
    error(path+'loss/target','same-aftermath','Create a separate scene for the loss.');
  for(const [result,node] of Object.entries({win,loss,draw})) {
    if(!node.readable)
      error(path+result+'/target','aftermath','Add an unconditional beat to the '+result+' scene.');
  }
  // A route that comes back through this encounter before ending is a forced rematch.
  // Walk backwards without that fight, then look for another beat on a viable path.
  const escape=walk(endings,n=>n.incoming.filter(prev=>prev!==fight));
  const onward=walk([loss],node=>{
    if(node.scene.exit.type==='fight') return [];
    return node.edges.filter(e=>e.required && escape.has(e.to)).map(e=>e.to);
  });
  for(const next of onward) if(next!==loss && next.readable) return;
  error(path+'loss/target','loss-dead-end',
    'Give the loss an unconditional route to another readable scene without replaying this fight.');
}

export function graphIssues({manifest,chapters}) {
  const issues=[];
  const error=(path,code,message)=>issues.push({severity:'error',path,code,message});
  const warn=(path,code,message)=>issues.push({severity:'warning',path,code,message});
  function register(set,id,path) {
    if(set.has(id)) error(path,'duplicate','Duplicate ID '+id+'.');
    set.add(id);
  }
  const keys={};
  for(const [name,list] of Object.entries(manifest)) {
    if(name==='start') continue;
    const ids=keys[name]=new Set();
    list.forEach((id,i)=>register(ids,id,'/manifest/'+name+'/'+i));
  }
  const names=new Set(), encounters=new Set(), nodes=new Map();
  const address=(chapter,scene)=>chapter+'/'+scene;
  for(const [i,c] of chapters.entries()){
    const root='/chapters/'+i;
    register(names,c.id,root+'/id');
    const scenes=new Set(), beats=new Set(), options=new Set();
    for(const [j,scene] of c.scenes.entries()){
      const path=root+'/scenes/'+j;
      register(scenes,scene.id,path+'/id');
      scene.beats.forEach((b,k)=>register(beats,b.id,path+'/beats/'+k+'/id'));
      const exit=scene.exit;
      if(exit.type==='choice') exit.options.forEach((o,k)=>register(options,o.id,path+'/exit/options/'+k+'/id'));
      if(exit.type==='fight') register(encounters,exit.id,path+'/exit/id');
      nodes.set(address(c.id,scene.id),{chapter:c.id,scene,path,edges:[],incoming:[]});
    }
    if(!scenes.has(c.entry)) error(root+'/entry','entry','Choose an existing entry scene.');
  }
  const start=chapters.find(c=>c.id===manifest.start);
  if(!start) error('/manifest/start','start','Choose an existing starting chapter.');
  if(issues.length) return issues; // Ambiguous addresses would give misleading route diagnostics.

  function conditions(row,path) {
    const seen=new Map();
    for(const [i,test] of (row.when||[]).entries()){
      const p=path+'/when/'+i;
      if(test.fact && !keys.facts.has(test.fact)) error(p+'/fact','fact','Unknown fact '+test.fact+'.');
      if(test.encounter && !encounters.has(test.encounter))
        error(p+'/encounter','encounter','Unknown encounter '+test.encounter+'.');
      const key=test.fact?'fact/'+test.fact:'result/'+test.encounter;
      if(seen.has(key) && seen.get(key)!==test.is) error(p+'/is','contradiction','These tests cannot both be true.');
      seen.set(key,test.is);
    }
  }
  function route(node,row,path) {
    conditions(row,path);
    for(const k of Object.keys(row.set||{})) {
      if(!keys.facts.has(k)) error(path+'/set/'+k,'fact','Unknown assignment '+k+'.');
    }
    const t=row.target;
    const key=typeof t==='string'?address(node.chapter,t):address(t.chapter,t.scene);
    const to=nodes.get(key);
    if(!to) {
      const field=typeof t==='string'?'':names.has(t.chapter)?'/scene':'/chapter';
      error(path+'/target'+field,'target','Missing destination '+key+'.');
      return;
    }
    const required=!row.when?.length;
    node.edges.push({to,required});
    if(required) to.incoming.push(node);
    return to;
  }
  for(const node of nodes.values()){
    const {scene,path}=node;
    if(scene.background && !keys.backgrounds.has(scene.background))
      warn(path+'/background','background','Use a temporary background for '+scene.background+'.');
    node.readable=scene.beats.some(b=>!b.when?.length);
    scene.beats.forEach((b,i)=>{
      const p=path+'/beats/'+i;
      if(b.placeholder) warn(p+'/placeholder','placeholder','Replace temporary dialogue before final release.');
      else if(!b.text?.trim()) error(p+'/text','empty-line','Write a line or mark it as a placeholder.');
      if(b.speaker && !keys.speakers.has(b.speaker)) error(p+'/speaker','speaker','Choose a known speaker.');
      if(b.portrait && !keys.portraits.has(b.portrait)) warn(p+'/portrait','portrait','Use a silhouette for '+b.portrait+'.');
      if(b.expression && !keys.expressions.has(b.expression)) warn(p+'/expression','expression','Use a neutral expression.');
      conditions(b,p);
    });
    const e=scene.exit,p=path+'/exit';
    switch(e.type){
      case 'choice':
        if(!e.options.some(o=>!o.when?.length)) error(p+'/options','fallback','Add an unconditional option.');
        e.options.forEach((o,i)=>route(node,o,p+'/options/'+i));
        break;
      case 'fight':
        if(!keys.presets.has(e.preset)) error(p+'/preset','preset','Choose an approved fight preset.');
        node.outcomes={};
        for(const result of ['win','loss','draw']) node.outcomes[result]=route(node,e[result],p+'/'+result);
        break;
      case 'transfer':
        if(e.target.chapter===node.chapter) error(p+'/target/chapter','transfer','For a local link use Next.');
        route(node,e,p);
        break;
      case 'next': route(node,e,p); break;
    }
  }
  if(issues.some(d=>d.severity==='error')) return issues;
  const all=[...nodes.values()];
  const reachable=walk([nodes.get(address(start.id,start.entry))],n=>n.edges.map(e=>e.to));
  // A conditional way out can disappear. Require a structural path to an ending
  // via unconditional choices or fight outcomes, even for detached draft scenes.
  const endings=all.filter(n=>n.scene.exit.type==='end');
  const canEnd=walk(endings,n=>n.incoming);
  for(const node of all){
    if(node.outcomes) checkFight(node,endings,error);
    if(!reachable.has(node)) warn(node.path+'/id','unreachable','No link from the story opening.');
    if(!canEnd.has(node)) error(node.path+'/exit','closed-route','Add a way out toward an ending.');
  }
  return issues;
}
