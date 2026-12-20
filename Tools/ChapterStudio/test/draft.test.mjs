import test from 'node:test';
import assert from 'node:assert/strict';
import {project,decode,encode,duplicate,incoming,allScenes,id,backupName} from '../draft.mjs';

test('legacy prose stays text and can seed a separate scene',()=>{
  const text='First line.\nSecond line.';
  assert.equal(decode(text),null);
  const draft=project('Chapter',text);
  const beat=decode(encode(draft)).story.chapters[0].scenes[0].beats[0];
  assert.equal(beat.text,text);
  assert.equal(beat.placeholder,false);
});

test('unfinished routes survive save and reopen but unknown fields fail',()=>{
  const draft=project();
  const s=draft.story.chapters[0].scenes[0];
  s.title='';
  s.exit={type:'choice',options:[{id:id(),label:'',target:''}]};
  assert.deepEqual(decode(encode(draft)),draft);
  s.exit.options[0].script='unexpected';
  assert.throws(()=>decode(encode(draft)),/script/);
});

test('duplicating a fight preserves external destinations and redirects a self link',()=>{
  const {story}=project();
  const node=allScenes(story)[0];
  const other=project().story.chapters[0];
  story.chapters.push(other);
  node.s.exit={type:'fight',preset:'training_club',id:id(),win:{target:{chapter:other.id,scene:other.entry}},
    loss:{target:node.s.id},draw:{target:''}};
  const copy=duplicate(node);
  assert.notEqual(copy.exit.id,node.s.exit.id);
  assert.notEqual(copy.beats[0].id,node.s.beats[0].id);
  assert.equal(copy.exit.loss.target,copy.id);
  assert.equal(node.s.exit.loss.target,node.s.id);
  assert.equal(incoming(story,allScenes(story)[2]).length,2);
});

test('backups are named after the project title and the local date',()=>{
  const day=new Date(2026,11,20);
  assert.equal(backupName('Film room',day),'Film room 2026-12-20.draft.json');
  assert.equal(backupName('  Round 2: "Rematch" / B?  ',day),'Round 2 Rematch B 2026-12-20.draft.json');
  assert.equal(backupName('',day),'Untitled project 2026-12-20.draft.json');
  assert.equal(backupName('Ends with dots...',day),'Ends with dots 2026-12-20.draft.json');
  assert.ok(backupName('x'.repeat(300),day).length<=80+' 2026-12-20.draft.json'.length);
});
