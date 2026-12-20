import {chromium} from 'playwright-core';
import {project,appId} from '../target.mjs';
import assert from 'node:assert/strict';
import {mkdirSync,readFileSync} from 'node:fs';

const url='https://'+project+'.web.app';
for(const file of ['index.html','studio.css','studio.js']){
  const response=await fetch(url+'/'+file,{cache:'no-store'});
  assert.equal(response.status,200);
  assert.ok(readFileSync('dist/'+file).equals(Buffer.from(await response.arrayBuffer())),file+' differs on staging');
}
const config=await (await fetch(url+'/__/firebase/init.json')).json();
assert.equal(config.projectId,project);
assert.equal(config.appId,appId);
for(const path of ['members','chapters','reviews','releases']){
  const r=await fetch('https://firestore.googleapis.com/v1/projects/'+project+
    '/databases/(default)/documents/'+path);
  assert.equal(r.status,403);
}
for(const path of ['/auth.local.json','/firestore.rules','/ops.mjs','/package.json']){
  assert.equal((await fetch(url+path)).status,404);
}
const browser=await chromium.launch({channel:'chrome'});
try{
  for(const [width,height] of [[1440,900],[390,844]]){
    const p=await browser.newPage({viewport:{width,height}});
    p.on('pageerror',e=>console.error(e.message));
    p.on('console',m=>{if(m.type()==='error') console.error(m.text().slice(0,130));});
    await p.goto(url);
    await p.locator('#login:enabled').waitFor({timeout:12000});
    assert.equal(await p.locator('#desk').isVisible(),false);
    assert.equal(await p.evaluate(()=>document.body.scrollWidth<=window.innerWidth),true);
    mkdirSync('screenshots',{recursive:true});
    await p.screenshot({path:'screenshots/gate-'+width+'.png',fullPage:true});
    if(width===1440){
      const popup=p.waitForEvent('popup',{timeout:12000});
      await p.click('#login');
      const auth=await popup;
      await auth.waitForURL('https://accounts.google.com/**',{timeout:18000,waitUntil:'commit'});
      await auth.close();
    }
    await p.close();
  }
  console.log('PASS hosted site, signed-out rules, private files, sign-in redirect, desktop and mobile layouts');
}finally{await browser.close();}
