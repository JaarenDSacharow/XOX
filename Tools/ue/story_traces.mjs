import {player} from '../ChapterStudio/story/player.mjs';
import {rehearsal} from '../ChapterStudio/story/source.mjs';
const story=rehearsal(),runs=[];
for(const open of [0,1])for(const [fight,film] of [[0,0],[1,0],[1,1],[2,0]]){
  const p=player(story),run=[];
  for(let i=0;i<50;i++){
    const {c,s,beat,actions,facts,results}=p.view();
    const position=c.id+'/'+s.id+(beat?'/'+beat.id+'/0':'');
    const menu=!beat&&['fight','choice'].includes(s.exit.type);
    const select=menu?({promise:open,spar:fight,film}[s.id]??0):0;
    run.push({position,facts:{...facts},results:{...results},select,labels:menu?actions.map(a=>a.label):[]});
    if(!actions.length)break;
    p.advance(select);
  }
  runs.push(run);
}
console.log(JSON.stringify(runs));
