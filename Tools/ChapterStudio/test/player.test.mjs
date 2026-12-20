import test from 'node:test';
import assert from 'node:assert/strict';
import {player} from '../story/player.mjs';
import {rehearsal} from '../story/source.mjs';
import {duplicate,allScenes,id} from '../draft.mjs';
import {factForChoice} from '../events.mjs';

test('rename keeps the binding, duplicate keeps only general effects',()=>{
  const story=rehearsal(),node=allScenes(story)[0],o=node.s.exit.options[0];
  const author={labels:{},choiceLinks:{}};
  const pick=()=>factForChoice(story,author.labels,node.c.id,node.s.id,o.id,id,author.choiceLinks);
  const k=pick();
  o.label='Yes';node.s.title='New';assert.equal(pick(),k);
  const copy=duplicate(node,{story,author});
  assert.deepEqual(copy.exit.options[0].set,{promised:true});
});
for(const open of [0,1])for(const [fight,response] of [[0,0],[1,0],[1,1],[2,0]]){
  test('route '+[open,fight,response],()=>{
    const story=rehearsal(),original=structuredClone(story),p=player(story);
    const read=()=>{while(p.view().beat)p.advance();return p.view();};
    read();p.advance(open);read();p.advance(0);
    assert.equal(p.view().facts.invited,true);
    p.back();assert.equal(p.view().facts.invited,false);
    assert.deepEqual(p.view().results,{});
    p.advance(fight);
    assert.equal(p.view().results.first_spar,['win','loss','draw'][fight]);
    if(fight===1){read();p.advance(response);assert.equal(p.view().facts.asked,response===0);}
    read();p.advance();
    assert.equal(p.view().s.id,'gym');
    const lines=[];
    while(p.view().beat){lines.push(p.view().beat.id);p.advance();}
    assert.deepEqual(lines,['arrival',['on_card','new_plan','undecided'][fight]]);
    assert.equal(read().actions.length,open?1:2);
    p.advance();if(!open){read();p.advance();}
    assert.equal(read().actions.length,0);
    assert.deepEqual(story,original);
  });
}
