import { chromium } from 'playwright-core';
import {writing} from './writing.mjs';
import {walkthrough} from './workflow.mjs';
import {tutorial} from './tutorial.mjs';
import { build } from 'esbuild';
import { createServer } from 'node:http';
import { readFileSync, mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';

export async function browsers(revoke,env) {
  assert.equal(process.env.FIRESTORE_EMULATOR_HOST,'127.0.0.1:8187');
  const bundle=await build({bundle:true,write:false,stdin:{resolveDir:process.cwd(),contents:`
    import {initializeApp} from 'firebase/app';
    import {getFirestore,connectFirestoreEmulator} from 'firebase/firestore';
    import {workspace} from './workspace.mjs';
    import {mountTutorial} from './molly/mount.mjs';
    const name=location.search.slice(1);
    const db=getFirestore(initializeApp({projectId:'demo-xox-studio'}));
    const email=name+'@example.test';
    connectFirestoreEmulator(db,'127.0.0.1',8187,{mockUserToken:{
      sub:name,email,email_verified:true,firebase:{sign_in_provider:'google.com'}
    }});
    document.querySelector('#gate').hidden=true;
    const desk=document.querySelector('#desk');
    desk.hidden=false;
    const close=workspace(db,email,()=>{close();desk.replaceChildren();desk.hidden=true;},()=>name);
    mountTutorial(desk,db,name);
  `}});
  const server=createServer((req,res)=>{
    if(req.url==='/studio.js') {res.setHeader('Content-Type','text/javascript');res.end(bundle.outputFiles[0].contents);}
    else if(req.url==='/studio.css'){res.setHeader('Content-Type','text/css');res.end(readFileSync('studio.css','utf8')+readFileSync('molly/tutorial.css','utf8'));}
    else res.end(readFileSync('index.html'));
  });
  await new Promise(done=>server.listen(0,'127.0.0.1',done));
  const browser=await chromium.launch({channel:'chrome'});
  try{
    async function page(role){
      const p=await browser.newPage({viewport:{width:1440,height:900}});
      p.setDefaultTimeout(10000);
      p.on('pageerror',e=>console.error(e.message));
      await p.goto('http://127.0.0.1:'+server.address().port+'/?'+role);
      return p;
    }
    const a=await page('artist'),d=await page('director');
    await a.click('#libraryToggle');await a.click('#plain');
    await d.click('#libraryToggle');
    await a.fill('#title','Film room');await a.fill('#body','First beat');
    await a.click('#save');
    await d.getByText('Film room',{exact:false}).first().click();
    await d.waitForFunction(()=>document.querySelector('#body').value==='First beat');
    await d.fill('#body','Second beat');await d.click('#save');
    await d.locator('#status').getByText('Saved',{exact:true}).waitFor();
    await a.fill('#body','Alternate');await a.click('#save');
    await a.getByText('Conflict · latest shared draft').waitFor();
    assert.match(await a.innerText('#other'),/Second beat/);
    assert.equal(await a.inputValue('#body'),'Alternate');
    await a.click('#copy');
    await d.waitForFunction(()=>document.querySelectorAll('#records button').length===3);
    mkdirSync('screenshots',{recursive:true});
    await d.screenshot({path:'screenshots/library.png'});
    await writing(page);
    await tutorial(page,env);
    await walkthrough(page);
    await revoke();
    await d.fill('#body','Third beat');await d.click('#save');
    await a.locator('#desk').waitFor({state:'hidden'});
    console.log('PASS two isolated browser contexts, save, remote open, conflict view, save copy and revocation');
  }finally{await browser.close();server.close();}
}
