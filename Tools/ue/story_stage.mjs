// Compile the Studio allowlist into immutable, column-oriented Blueprint instructions.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {check} from '../ChapterStudio/story/index.mjs';
import {rehearsal} from '../ChapterStudio/story/source.mjs';

export function wrap(text,width=62){
  const lines=[];
  for(const p of text.replaceAll('\r','').split('\n')){
    let line='',size=0;
    for(const word of p.trim().split(/\s+/)){
      const cells=c=>/[^\x00-\x7f]|[WM@%]/.test(c)?2:1;
      if(size && size+1+[...word].reduce((a,c)=>a+cells(c),0)>width){
        lines.push(line);line='';size=0;
      }
      if(size){line+=' ';size++;}
      for(const c of word){
        if(size+cells(c)>width){lines.push(line);line='';size=0;}
        line+=c;size+=cells(c);
      }
    }
    lines.push(line);
  }
  return lines;
}
const name=k=>k?.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())||'';
export function stage(story){
  const issues=check(story);
  if(issues.some(x=>x.severity==='error'))return {issues};
  const rows=[],targets=new Map();
  const version=createHash('sha256').update(JSON.stringify(story,null,2)).digest('hex');
  let base;
  function emit(op,fields={}){
    const i=rows.length;
    rows.push({...base,Op:op,Jump:i+1,Anchor:i,Token:'',Heading:'',CopyA:'',CopyB:'',CopyC:'',CopyD:'',
      Portrait:'',Expression:'',Side:'',...fields});
    return i;
  }
  function guarded(when,fn){
    const start=rows.length;
    for(const t of when??[]){
      const unset=t.is==='unset';
      const Token=t.fact?'|f/'+t.fact+'|':unset?'|seen/'+t.encounter+'|':'|r/'+t.encounter+'/'+t.is+'|';
      emit(unset||t.is===false?5:4,{Token});
    }
    const end=rows.length;
    fn();
    for(let i=start;i<end;i++)rows[i].Jump=rows.length;
  }
  for(const c of story.chapters)for(const s of c.scenes){
    const Key=c.id+'/'+s.id;
    targets.set(Key,rows.length);
    base={Place:c.title+'   /   '+s.title,Key,Backdrop:s.background??''};
    for(const b of s.beats)guarded(b.when,()=>{
      const Heading=name(b.speaker)||'Narration';
      const lines=wrap(b.text?.trim()?b.text:'['+Heading+' · dialogue pending]');
      for(let p=0;p<lines.length;p+=4){
        const [CopyA='',CopyB='',CopyC='',CopyD='']=lines.slice(p,p+4);
        emit(1,{Key:Key+'/'+b.id+'/'+(p/4),Heading,CopyA,CopyB,CopyC,CopyD,
          Portrait:b.speaker?(b.portrait||b.speaker):'',Expression:b.speaker?name(b.expression||'neutral'):'',
          Side:b.side??'left'});
      }
    });
    const e=s.exit;
    const dest=t=>typeof t==='string'?c.id+'/'+t:t.chapter+'/'+t.scene;
    if(e.type==='end'){emit(0,{Heading:'Story complete',Jump:0});continue;}
    if(e.target){emit(8,{Heading:e.type==='transfer'?'Next chapter':'Next scene',Jump:dest(e.target)});continue;}
    const fight=e.type==='fight';
    const options=fight?['win','loss','draw'].map(id=>({...e[id],id,label:name(id)})):e.options;
    const Anchor=rows.length;
    const picks=[];
    for(const o of options)guarded(o.when,()=>{
      picks.push(emit(3,{Heading:o.label,Key:Key+'/'+(fight?e.id+'/':'')+o.id}));
    });
    emit(2,{Anchor,Heading:fight?'Simulate fight  /  '+name(e.preset):'Choose a response',Token:e.id??''});
    for(const [i,o] of options.entries()){
      rows[picks[i]].Jump=rows.length;
      if(fight){
        for(const v of ['win','loss','draw'])emit(6,{Token:'|r/'+e.id+'/'+v+'|'});
        emit(6,{Token:'|seen/'+e.id+'|'});
        emit(7,{Token:'|seen/'+e.id+'|'});
        emit(7,{Token:'|r/'+e.id+'/'+o.id+'|'});
      }
      for(const [key,v] of Object.entries(o.set??{})){
        const Token='|f/'+key+'|';
        emit(6,{Token});if(v)emit(7,{Token});
      }
      if(rows.length===rows[picks[i]].Jump)rows[picks[i]].Jump=dest(o.target);
      else rows.at(-1).Jump=dest(o.target);
    }
  }
  for(const row of rows)if(typeof row.Jump==='string')row.Jump=targets.get(row.Jump);
  const open=story.chapters.find(c=>c.id===story.manifest.start);
  const columns=Object.fromEntries(Object.keys(rows[0]).map(k=>['Row'+k,rows.map(r=>r[k])]));
  return {issues,columns,version,entry:targets.get(open.id+'/'+open.entry)};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const file=process.argv[2];
  if(!file)throw Error('Specify a playable JSON file or --sample');
  const output=stage(file==='--sample'?rehearsal():JSON.parse(readFileSync(file,'utf8')));
  console.log(JSON.stringify(output));
  if(!output.columns)process.exitCode=1;
}
