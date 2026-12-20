import test from 'node:test';
import assert from 'node:assert/strict';
import {project} from '../draft.mjs';
import {choiceFactLabel,eventsOf,factForChoice,matchEvents} from '../events.mjs';
import {check} from '../story/index.mjs';

function sample(){
  const d=project('Chapter 1');
  const c=d.story.chapters[0];
  const [opening]=c.scenes;
  opening.title='Before the bell';
  const film={id:'film',title:'Film room',beats:[{id:'b2',text:'Again.'}],exit:{type:'end'}};
  const won={id:'won',title:'Victory lap',beats:[{id:'b3',text:'Yes!'}],exit:{type:'end'}};
  const coach={id:'coach',title:'Coach talk',beats:[{id:'b4',text:'Well?'}],exit:{type:'choice',options:[
    {id:'ask',label:'Ask coach',target:'film'},{id:'walk',label:'Walk away',target:'won'}]}};
  c.scenes.push(film,won,coach);
  d.story.manifest.facts.push('promised');
  d.author.labels={promised:'Promised to return'};
  opening.exit={type:'fight',id:'first_spar',preset:d.story.manifest.presets[0],
    win:{target:'won',set:{promised:true}},loss:{target:'coach'},draw:{target:'film'}};
  return d;
}

test('every fact, fight and choice is an event, with where it lives',()=>{
  const d=sample();
  const list=eventsOf(d.story,d.author.labels);
  const by=v=>list.find(e=>e.value===v);
  assert.equal(by('fact/promised').title,'Fact · Promised to return');
  assert.match(by('fact/promised').detail,/Set by: Win of the fight in Chapter 1 \/ Before the bell/);
  assert.equal(by('encounter/first_spar').title,'Fight · Before the bell');
  assert.match(by('encounter/first_spar').detail,/fight id first_spar/);
  const c=d.story.chapters[0].id;
  assert.equal(by('choice/'+c+'/coach/ask').title,'Choice · “Ask coach”');
  assert.match(by('choice/'+c+'/coach/ask').detail,/Coach talk/);
});

test('search matches every word, in titles, places and fight ids',()=>{
  const list=eventsOf(sample().story,sample().author.labels);
  assert.deepEqual(matchEvents(list,'fight spar').map(e=>e.value),['encounter/first_spar']);
  assert.deepEqual(matchEvents(list,'COACH ask').map(e=>e.title),['Choice · “Ask coach”']);
  assert.equal(matchEvents(list,'').length,list.length);
  assert.deepEqual(matchEvents(list,'nothing like this'),[]);
});

test('picking a choice uses a fact that option sets, once, and the story still checks out',()=>{
  const d=sample();
  const c=d.story.chapters[0].id;
  let n=0;
  const key=factForChoice(d.story,d.author.labels,c,'coach','ask',()=>'picked_'+(++n));
  assert.equal(key,'picked_1');
  const ask=d.story.chapters[0].scenes.find(s=>s.id==='coach').exit.options[0];
  assert.deepEqual(ask.set,{picked_1:true});
  assert.equal(d.author.labels.picked_1,choiceFactLabel(ask,{title:'Coach talk'}));
  assert.equal(d.author.labels.picked_1,'Picked “Ask coach” in Coach talk');
  assert.equal(factForChoice(d.story,d.author.labels,c,'coach','ask',()=>'picked_'+(++n)),'picked_1');
  assert.equal(d.story.manifest.facts.filter(k=>k==='picked_1').length,1);
  d.story.chapters[0].scenes.find(s=>s.id==='film').beats.push({id:'b5',text:'You asked for help.',when:[{fact:key,is:true},{encounter:'first_spar',is:'loss'}]});
  assert.deepEqual(check(d.story).filter(i=>i.severity==='error'),[]);
  assert.throws(()=>factForChoice(d.story,d.author.labels,c,'coach','gone',()=>'x'),/no longer exists/);
});
