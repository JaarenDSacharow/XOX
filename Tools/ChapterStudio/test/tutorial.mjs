// Molly's tutorial in Chrome against the emulator (school-info-app openspec change
// molly-gamedev-tutorials, spec tool-tutorial): every target exists, the tour walks each block
// and stops at the question, a question reaches molly_help and Molly's answer shows, the
// offline note follows the heartbeat, Escape closes, resume is offered, mute is remembered,
// and the tour writes nothing to the chapters.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {collection,deleteDoc,doc,getDocs,setDoc} from 'firebase/firestore';

const script=JSON.parse(readFileSync('tutorial.json','utf8'));
const CHECK='Anything you need to ask about this so far before we continue?';

export async function tutorial(page,env){
  // withSecurityRulesDisabled returns nothing, so results come out through a variable.
  const admin=async fn=>{let out;await env.withSecurityRulesDisabled(async ctx=>{out=await fn(ctx.firestore());});return out;};
  const chapters=()=>admin(async f=>(await getDocs(collection(f,'chapters'))).size);
  const before=await chapters();
  await env.withSecurityRulesDisabled(ctx=>deleteDoc(doc(ctx.firestore(),'molly_help_status/bridge')));
  const p=await page('artist');
  const missing=[];
  p.on('console',m=>{if(m.text().startsWith('tutorial target not shown'))missing.push(m.text());});
  await p.locator('#tutorial').waitFor();
  assert.deepEqual(await p.evaluate(s=>window.MollyTutorial.validateScript(s,document),script),[]);
  await p.click('#tutorial');
  const panel=p.locator('.mt-panel');
  const text=()=>panel.locator('.mt-text').innerText();
  for(const [bi,b] of script.blocks.entries()){
    for(const s of b.steps){
      assert.equal(await text(),s.text,'step '+s.id);
      if(s.id==='scene-stage'){await p.waitForTimeout(500);await p.screenshot({path:'screenshots/tutorial-step.png'});}
      await panel.getByRole('button',{name:'Next'}).click();
    }
    assert.equal(await text(),CHECK,'checkpoint after '+b.id);
    if(bi===0){
      // No heartbeat yet: Molly is offline, and a question still queues.
      await panel.locator('.mt-offline').waitFor({state:'visible'});
      await panel.locator('textarea').fill('How do fights branch after a loss?');
      await panel.getByRole('button',{name:'Send'}).click();
      await panel.locator('.mt-wait').waitFor();
      const asked=await admin(async f=>(await getDocs(collection(f,'molly_help'))).docs
        .map(d=>({id:d.id,...d.data()})).filter(d=>d.role==='member'&&d.uid==='artist'&&d.block==='desk'));
      assert.equal(asked.length,1);
      assert.equal(asked[0].status,'pending');
      await env.withSecurityRulesDisabled(async ctx=>{
        const f=ctx.firestore();
        await setDoc(doc(f,'molly_help',asked[0].id+'-a'),{role:'molly',tool:'xox',conversation_id:asked[0].conversation_id,
          uid:'artist',text:'Use + Create scene beside Loss.',reply_to:asked[0].id,kind:'answer',created_at:new Date()});
        await setDoc(doc(f,'molly_help_status/bridge'),{at:new Date()});
      });
      await panel.locator('.mt-molly').getByText('Use + Create scene beside Loss.').waitFor();
      await panel.locator('.mt-offline').waitFor({state:'hidden'});
      await p.screenshot({path:'screenshots/tutorial.png'});
      const mute=panel.locator('.mt-mute');
      await mute.click();
      assert.equal(await mute.innerText(),'Sound off');
      assert.equal(await p.evaluate(()=>JSON.parse(localStorage.getItem('molly.tutorial.xox')).muted),true);
      await mute.click();
    }
    if(bi===1){
      // Leave in the middle of block 3 with Escape, then come back.
      await panel.getByRole('button',{name:'Continue'}).click();
      await p.keyboard.press('Escape');
      assert.equal(await p.locator('.mt-panel,.mt-spot').count(),0);
      await p.click('#tutorial');
      await panel.getByRole('button',{name:'Resume at block 3'}).click();
      assert.equal(await text(),script.blocks[2].steps[0].text);
      continue;
    }
    await panel.getByRole('button',{name:bi+1<script.blocks.length?'Continue':'Finish'}).click();
  }
  // The resumed block 3 was walked by the loop's third pass; the tour then runs to the end.
  await panel.getByText("That's the whole tour.",{exact:false}).waitFor();
  await panel.getByRole('button',{name:'Close',exact:true}).click();
  assert.equal(await p.locator('.mt-panel').count(),0);
  assert.deepEqual(missing,[],'every step found its target');
  assert.equal(await chapters(),before,'the tour wrote no chapter');
  await p.close();
  console.log('PASS tutorial: targets, steps, checkpoint chat, offline note, escape, resume, mute, no data written');
}
