import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,readdirSync} from 'node:fs';
import {guard,project} from '../target.mjs';

test('only the XOX site can be deployed',()=>{
  const config=JSON.parse(readFileSync('firebase.json'));
  guard(project,config);
  assert.throws(()=>guard('fog-case-studio-5dc38531',config));
  config.hosting.site='fog-case-studio-5dc38531';
  assert.throws(()=>guard(project,config));
});
test('only shell, style and browser bundle shipped',()=>{
  assert.deepEqual(readdirSync('dist').sort(),['index.html','studio.css','studio.js']);
  for(const f of readdirSync('dist')) assert.doesNotMatch(readFileSync('dist/'+f,'utf8'),
    /BEGIN PRIVATE KEY|@gmail\.com|fog-case-studio|XOX_LastBout|\.local\.json|private_key_id|Before the bell/);
});
