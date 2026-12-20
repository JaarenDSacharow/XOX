// Molly's tutorial in Chapter Studio (school-info-app openspec change molly-gamedev-tutorials).
// tutorial.js is the shared engine (a synced copy: edit it in school-info-app, never here).
// This file is Chapter Studio's own: the Tutorial button and the adapter to this project's
// Firestore. Questions go to molly_help (members only, see firestore.rules); Molly's bridge on
// the owner's PC answers them. Narration clips are read from tutorial_audio.
import {addDoc,collection,doc,getDoc,onSnapshot,query,serverTimestamp,where} from 'firebase/firestore';
import './tutorial.js';
import script from '../tutorial.json';

const DAY_MS=86400000;

export function helpAdapter(db,uid){
  return {
    async clip(id){
      const snap=await getDoc(doc(db,'tutorial_audio',id));
      return snap.exists()?snap.data():null;
    },
    ask({conversationId,text,block,step}){
      return addDoc(collection(db,'molly_help'),{
        role:'member',tool:'xox',conversation_id:conversationId,uid,text:text.slice(0,1000),
        block,step,status:'pending',created_at:serverTimestamp(),expireAt:new Date(Date.now()+30*DAY_MS),
      });
    },
    watch(conversationId,cb){
      const q=query(collection(db,'molly_help'),where('uid','==',uid),where('conversation_id','==',conversationId));
      return onSnapshot(q,s=>cb(s.docs.map(d=>({id:d.id,role:d.data().role,text:d.data().text,
        at:d.data().created_at?.toMillis?.()??Date.now()}))),()=>{});
    },
    watchStatus(cb){
      return onSnapshot(doc(db,'molly_help_status','bridge'),s=>cb(s.data()?.at?.toMillis?.()??null),()=>cb(null));
    },
  };
}

/** Show the Tutorial button in the desk's bar. `enabled`: while the gate is on, only with ?tutorial=1. */
export function mountTutorial(desk,db,uid,enabled=/[?&]tutorial=1\b/.test(location.search)){
  const bar=desk.querySelector('.bar');
  if(!enabled || !bar || desk.querySelector('#tutorial')) return;
  const b=document.createElement('button');
  b.id='tutorial';
  b.textContent='Tutorial';
  b.onclick=()=>window.MollyTutorial.start({script,adapter:helpAdapter(db,uid)});
  bar.insertBefore(b,desk.querySelector('#import'));
}
