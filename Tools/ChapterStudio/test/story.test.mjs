import test from 'node:test';
import assert from 'node:assert/strict';
import {backup,restore} from '../story/format.mjs';
import {exportPlayable,importPlayable,check} from '../story/index.mjs';
import {rehearsal} from '../story/source.mjs';

test('backup preserves incomplete work and private author data',()=>{
  const story={chapters:[{title:'',entry:null}]};
  const author={library:{revision:7},notes:['not for release'],layout:{x:123}};
  const json=backup(story,author);
  assert.deepEqual(restore(json),{format:'xox-backup/v1',story,author});
  assert.throws(()=>exportPlayable(json),/Invalid playable/);
  assert.throws(()=>restore(json.replace('v1','v2')));
});

test('playable round trip preserves stable IDs across retitle and reordering',()=>{
  const original=rehearsal();
  const playable=exportPlayable(backup(original,{notes:'private marker',layout:{},library:{}}));
  assert.ok(!playable.includes('private marker'));
  const imported=importPlayable(playable);
  assert.deepEqual(imported,original);
  imported.chapters.reverse();
  imported.chapters[1].scenes.reverse();
  imported.chapters[1].title='再会';
  assert.deepEqual(importPlayable(exportPlayable(backup(imported))),imported);
  assert.equal(imported.chapters[1].entry,'promise');
});

test('three distinct aftermaths converge on the next chapter',()=>{
  const story=rehearsal();
  const [before,after]=story.chapters;
  const scenes=new Map(before.scenes.map(s=>[s.id,s]));
  const fight=scenes.get('spar').exit;
  assert.deepEqual([fight.win.target,fight.loss.target,fight.draw.target],['invitation','film','split']);
  const gym={chapter:after.id,scene:after.entry};
  for(const id of ['invitation','review','split']) assert.deepEqual(scenes.get(id).exit.target,gym);
  assert.deepEqual(scenes.get('film').exit.options.map(o=>o.target),['review','review']);
  assert.deepEqual(after.scenes[0].beats.slice(1).map(b=>b.when[0].is),['win','loss','draw']);
  assert.deepEqual(check(story).filter(d=>d.severity==='error'),[]);
});

test('optional rematch and explicitly shared draw remain playable',()=>{
  const story=rehearsal();
  const scenes=story.chapters[0].scenes;
  scenes[1].exit.draw.target='invitation';
  scenes[3].exit.options.unshift({id:'rematch',label:'Try again',target:'spar'});
  assert.deepEqual(importPlayable(exportPlayable(backup(story))),story);
});

test('loss can advance through an empty link into a different chapter',()=>{
  const story=rehearsal();
  story.chapters[0].scenes[4].beats=[];
  assert.deepEqual(check(story).filter(d=>d.severity==='error'),[]);
});

test('strict field allowlist, versions and data-only references',()=>{
  for(const change of [
    s=>s.format='xox-playable/v2',
    s=>s.chapters[0].scenes[0].beats[0].notes='private',
    s=>s.chapters[0].scenes[0].background='../asset',
    s=>s.chapters[0].scenes[0].exit.options[0].when='evaluate()',
    s=>s.chapters[0].scenes[0].exit.options[0].set.promised=1,
    s=>s.chapters[0].scenes[0].exit.type='constructor'
  ]) {
    const story=rehearsal();change(story);
    assert.throws(()=>exportPlayable(backup(story)));
    assert.throws(()=>importPlayable(JSON.stringify(story)));
  }
  assert.throws(()=>importPlayable('{'));
});
