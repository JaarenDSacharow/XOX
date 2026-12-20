import {initializeApp} from 'firebase/app';
import {getAuth,GoogleAuthProvider,onAuthStateChanged,signInWithPopup,signOut} from 'firebase/auth';
import {getFirestore,doc,onSnapshot} from 'firebase/firestore';
import {project,appId} from './target.mjs';
import {workspace} from './workspace.mjs';
import {mountTutorial} from './molly/mount.mjs';

const el=id=>document.getElementById(id);
const notice=msg=>el('notice').textContent=msg;
async function boot(){
  const cfg=await (await fetch('/__/firebase/init.json',{cache:'no-store'})).json();
  if(cfg.projectId!==project || cfg.appId!==appId) throw Error('Unexpected Firebase project');
  const app=initializeApp(cfg), auth=getAuth(app), db=getFirestore(app);
  let unwatch, close, role;
  function clear(){
    window.MollyTutorial?.stop();
    close?.();
    close=null;
    el('desk').replaceChildren();
    el('desk').hidden=true;
    el('gate').hidden=false;
    el('identity').textContent='';
  }
  el('login').onclick=async()=>{
    try {
      el('login').disabled=true;
      await signInWithPopup(auth,new GoogleAuthProvider());
    } catch {
      notice('Sign-in did not finish. Allow pop-ups and try again.');
    } finally {el('login').disabled=false;}
  };
  el('logout').onclick=()=>{
    if(!close || confirm('Sign out? Any unsaved edits in this tab will be lost.')) signOut(auth);
  };
  onAuthStateChanged(auth,user=>{
    unwatch?.();
    clear();
    el('logout').hidden=!user;
    el('login').hidden=!!user;
    el('login').disabled=false;
    if(!user) return notice('Access is limited to invited Google accounts.');
    const email=user.email?.toLowerCase();
    if(!email) return notice('A verified Google account is required.');
    notice('Checking your invitation…');
    const denied=()=>{clear();notice('This account has no workspace access. Sign out to switch accounts.');};
    unwatch=onSnapshot(doc(db,'members',email),{includeMetadataChanges:true},snap=>{
      if(snap.metadata.fromCache) return;
      const m=snap.data();
      if(!m?.enabled || !['director','artist'].includes(m.role)) return denied();
      el('identity').textContent=email+' · '+m.role;
      el('gate').hidden=true;
      el('desk').hidden=false;
      if(role!==m.role)el('workflow')?.close();
      role=m.role;
      if(!close){close=workspace(db,email,denied,()=>role);mountTutorial(el('desk'),db,user.uid);}
    },denied);
  });
}
boot().catch(()=>notice('Unable to connect to Chapter Studio. Reload to retry.'));
