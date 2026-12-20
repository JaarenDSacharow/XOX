import {initializeTestEnvironment,assertFails} from '@firebase/rules-unit-testing';
import {doc,getDoc,getDocs,collection,setDoc,updateDoc,deleteDoc,writeBatch,serverTimestamp,setLogLevel} from 'firebase/firestore';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {library} from '../library.mjs';
import {browsers} from './browser.mjs';

const projectId='demo-xox-studio';
assert.equal(process.env.FIRESTORE_EMULATOR_HOST,'127.0.0.1:8187');
const env=await initializeTestEnvironment({projectId,firestore:{rules:readFileSync('firestore.rules','utf8')}});
setLogLevel('silent');
const client=(name,verified=true,provider='google.com')=>env.authenticatedContext(name,{
  email:name+'@example.test',email_verified:verified,firebase:{sign_in_provider:provider}
}).firestore();
const member=(name,enabled=true)=>env.withSecurityRulesDisabled(ctx=>
  setDoc(doc(ctx.firestore(),'members',name+'@example.test'),{enabled,role:name}));
const uuid=()=>crypto.randomUUID();
const id=uuid(), path='chapters/'+id;
const a=client('artist'),d=client('director');
const artist=library(a,'artist@example.test'),director=library(d,'director@example.test');
try {
  await env.clearFirestore();
  await member('artist');await member('director');
  const first={id,head:uuid(),parent:'',title:'',body:'',note:''};
  await artist.save(first);
  assert.equal((await director.read(id,first.head)).body,'');
  for(const db of [env.unauthenticatedContext().firestore(),client('outsider'),client('artist',false),client('artist',true,'password')]){
    await assertFails(getDoc(doc(db,path)));
    await assertFails(getDocs(collection(db,path+'/revisions')));
    await assertFails(setDoc(doc(db,'members/outsider@example.test'),{role:'director',enabled:true}));
  }
  await assertFails(updateDoc(doc(a,'members/artist@example.test'),{role:'director'}));
  await assertFails(getDoc(doc(a,'members/director@example.test')));
  await assertFails(getDoc(doc(a,'projects/other/chapters/'+id)));
  await assertFails(setDoc(doc(a,'releases/approved'),{approved:true}));
  const rev=doc(a,path+'/revisions/'+first.head);
  await assertFails(updateDoc(rev,{body:'changed'}));
  await assertFails(deleteDoc(rev));
  await assertFails(updateDoc(doc(a,path),{title:'orphan'}));
  await assertFails(artist.save({...first,id:uuid(),head:uuid(),body:'x'.repeat(100001)}));
  await assertFails(library(a,'director@example.test').save({...first,id:uuid(),head:uuid()}));
  const r1={...first,parent:first.head,head:uuid(),body:'A'};
  const r2={...r1,head:uuid(),body:'B'};
  const results=await Promise.all([artist.save(r1),director.save(r2)]);
  assert.equal(results.filter(v=>!!v.conflict).length,1);
  const [winner,api]=results[0].head?[r1,artist]:[r2,director];
  assert.equal((await director.read(id,winner.head)).body,winner.body);
  const restore={...first,parent:winner.head,head:uuid(),note:'restore'};
  await director.save(restore);
  assert.deepEqual(await api.save(winner),{head:winner.head});
  assert.equal((await getDoc(doc(d,path))).data().head,restore.head);
  assert.equal((await getDocs(collection(d,path+'/revisions'))).size,3);
  assert.equal((await artist.read(id,restore.head)).body,'');
  const batch=writeBatch(a), key=uuid();
  batch.update(doc(a,path),{head:key,author:'artist@example.test',updated:serverTimestamp()});
  batch.set(doc(a,path+'/revisions/'+key),{parent:first.head,body:'stale',note:'',title:'',author:'artist@example.test',updated:serverTimestamp()});
  await assertFails(batch.commit());
  await member('artist',false);
  await assertFails(getDoc(rev));
  await assertFails(getDocs(collection(a,'chapters')));
  await assertFails(artist.save({...first,id:uuid(),head:uuid()}));
  await getDoc(doc(d,path));
  console.log('PASS permissions, revocation, attribution, limits, stale batch, concurrency, replay and restore');
  await member('artist');
  await browsers(()=>member('artist',false));
} finally {await env.cleanup();}
