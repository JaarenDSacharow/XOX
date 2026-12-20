import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {stage,wrap} from '../../ue/story_stage.mjs';
import {check} from '../story/index.mjs';
import {rehearsal} from '../story/source.mjs';

for(const file of ['routes.json','fights.json']){
  const examples=JSON.parse(readFileSync(new URL(file,import.meta.url)));
  test('Unreal stage agrees with Studio for '+file,()=>{
    for(const {field,value,severity} of examples){
      const story=rehearsal(),keys=field.slice(1).split('/'),last=keys.pop();
      const object=keys.reduce((o,k)=>o[k],story);
      if(value===null)delete object[last];else object[last]=value;
      const output=stage(story);
      assert.deepEqual(output.issues,check(story));
      assert.equal(!!output.columns,severity!=='error');
    }
  });
}
test('long prose wraps, pages and retains stable references',()=>{
  const story=rehearsal(),text='Step into the light. '.repeat(40)+'W'.repeat(154);
  story.chapters[0].scenes[0].beats[0].text=text;
  const {columns:c}=stage(story);
  const lines=wrap(text);
  assert.ok(lines.every(x=>x.length<=62));
  assert.equal(lines.join('').replaceAll(' ',''),text.replaceAll(' ',''));
  for(let i=0;i<Math.ceil(lines.length/4);i++){
    assert.equal(c.RowKey[i],'before/promise/question/'+i);
    assert.equal(c.RowCopyA[i],lines[i*4]);
  }
});
