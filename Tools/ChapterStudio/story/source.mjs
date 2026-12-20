import {readFileSync} from 'node:fs';

const root=new URL('../../../Story/',import.meta.url);
const read=name=>JSON.parse(readFileSync(new URL(name,root),'utf8'));

export function rehearsal() {
  const {files,...story}=read('catalogue.json');
  story.chapters=files.map(id=>{
    if(!/^[a-z][a-z0-9_-]{0,63}$/.test(id)) throw Error('Invalid chapter file ID');
    const chapter=read('Chapters/'+id+'.json');
    if(chapter.id!==id) throw Error('Chapter file and ID disagree for '+id);
    return chapter;
  });
  return story;
}
