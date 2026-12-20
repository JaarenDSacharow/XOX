import {collection,doc,getDocsFromServer,getDocFromServer,setDoc,updateDoc,serverTimestamp} from 'firebase/firestore';
import {decode} from './draft.mjs';
import {importPlayable} from './story/index.mjs';

export function checked(data){
  if(!data)throw Error('Create a scene-based copy first.');
  return importPlayable(JSON.stringify(data.story));
}
export function combine(stories){
  if(!stories.length)throw Error('Select approved revisions.');
  const copies=stories.map(story=>checked({story}));
  const base=copies.shift();
  for(const other of copies){
    for(const k of Object.keys(base.manifest)){
      if(k!=='start')base.manifest[k]=[...new Set([...base.manifest[k],...other.manifest[k]])];
    }
    base.chapters.push(...other.chapters);
  }
  return checked({story:base});
}
export async function digest(text){
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return Array.from(new Uint8Array(bytes),v=>v.toString(16).padStart(2,'0')).join('');
}
export function publication(db,email,api){
  const list=async name=>(await getDocsFromServer(collection(db,name))).docs
    .map(d=>({...d.data(),id:d.id})).sort((a,b)=>b.created.toMillis()-a.created.toMillis());
  const read=async r=>decode((await api.read(r.project,r.revision)).body);
  const review=id=>doc(db,'reviews',id);
  async function bundle(ids,expected){
    const stories=[];
    for(const id of ids){
      const r=(await getDocFromServer(review(id))).data();
      if(r?.state!=='approved'||id!==r.project+'_'+r.revision)throw Error('Approval missing for this revision.');
      stories.push(checked(await read(r)));
    }
    const text=JSON.stringify(combine(stories),null,2);
    const version=await digest(text);
    if(expected && version!==expected)throw Error('Catalogue differs from the frozen release.');
    return {text,version};
  }
  return {
    read, reviews:()=>list('reviews'),releases:()=>list('releases'),
    async submit(project,revision){
      const r=await api.read(project,revision);
      checked(decode(r.body));
      await setDoc(review(project+'_'+revision),{project,revision,title:r.title,author:email,created:serverTimestamp(),state:'submitted'});
    },
    async decide(r,state,note){
      if(state==='approved')checked(await read(r));
      await updateDoc(review(r.id),{state,note,reviewer:email,decided:serverTimestamp()});
    },
    async freeze(ids){
      if(ids.length>8)throw Error('Choose up to eight projects per release.');
      const {version}=await bundle(ids);
      await setDoc(doc(db,'releases',crypto.randomUUID()),{ids,version,author:email,created:serverTimestamp()});
    },
    exportRelease:r=>bundle(r.ids,r.version)
  };
}
