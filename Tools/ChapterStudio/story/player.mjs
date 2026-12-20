import {allScenes,locationOf} from '../draft.mjs';

export function player(story,start,labels={}){
  const nodes=new Map(allScenes(story).map(n=>[n.key,n]));
  const first=story.chapters.find(c=>c.id===story.manifest.start);
  let state={key:start??first.id+'/'+first.entry,index:0,facts:Object.fromEntries(
    story.manifest.facts.map(k=>[k,false])),results:{}};
  const history=[];
  const visible=row=>(row.when??[]).every(t=>t.fact?state.facts[t.fact]===t.is:
    (Object.hasOwn(state.results,t.encounter)?state.results[t.encounter]:'unset')===t.is);
  function view(){
    const {s,c}=nodes.get(state.key);
    const index=s.beats.findIndex((b,i)=>i>=state.index&&visible(b));
    const beat=s.beats[index], e=s.exit;
    let actions=[];
    if(beat) actions=[{label:'Continue'}];
    else if(e.type==='choice') actions=e.options.filter(visible).map(row=>({label:row.label,row}));
    else if(e.type==='fight') actions=['win','loss','draw'].map(result=>({
      label:result[0].toUpperCase()+result.slice(1),row:e[result],result}));
    else if(e.target) actions=[{label:e.type==='next'?'Next scene':'Next chapter',row:e}];
    return {s,c,beat,index,actions,...state,trail:history.map(h=>h.label)};
  }
  function record(label){
    history.push({state:structuredClone(state),label});
  }
  function advance(i=0){
    const {s,c,beat,index,actions}=view(),action=actions[i];
    if(!action) throw Error('Unavailable route');
    const {row,result,label}=action;
    const changes=Object.entries(row?.set??{}).filter(([k,v])=>state.facts[k]!==v)
      .map(([k,v])=>(Object.hasOwn(labels,k)?labels[k]:k)+' → '+(v?'yes':'no'));
    record([s.title,beat?'Line '+(index+1):label,...changes].join(' · '));
    if(beat){state.index=index+1;return;}
    if(result)state.results[s.exit.id]=result;
    Object.assign(state.facts,row.set);
    state.key=locationOf(c,row.target);
    state.index=0;
  }
  return {view,advance,back(){if(history.length)state=history.pop().state;},
    toggle(key){
      if(!Object.hasOwn(state.facts,key))return;
      record('Test · '+(Object.hasOwn(labels,key)?labels[key]:key)+' → '+(state.facts[key]?'no':'yes'));
      state.facts[key]=!state.facts[key];
    }};
}
