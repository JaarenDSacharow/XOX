import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {rehearsal} from '../story/source.mjs';
import {backup} from '../story/format.mjs';
import {check,exportPlayable,importPlayable} from '../story/index.mjs';

for(const file of ['routes.json','fights.json']) {
  const cases=JSON.parse(readFileSync(new URL(file,import.meta.url),'utf8'));
  for(const {name,field,value,code,path,severity} of cases) test(name,()=>{
    const story=rehearsal();
    const parts=field.slice(1).split('/');
    const last=parts.pop(), parent=parts.reduce((v,k)=>v[k],story);
    if(value===null) delete parent[last];
    else parent[last]=value;
    const issues=check(story);
    assert.ok(issues.some(d=>d.path===path && d.code===code && d.severity===severity),
      JSON.stringify(issues.filter(d=>d.severity===severity)));
    if(severity==='error'){
      assert.throws(()=>exportPlayable(backup(story)));
      assert.throws(()=>importPlayable(JSON.stringify(story)));
    } else {
      assert.deepEqual(importPlayable(exportPlayable(backup(story))),story);
    }
  });
}
