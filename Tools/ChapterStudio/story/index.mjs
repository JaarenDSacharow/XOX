import { checkShape, restore } from './format.mjs';
import { graphIssues } from './graph.mjs';

export function check(story) {
  const issues=checkShape(story);
  return issues.length ? issues : graphIssues(story);
}

function playable(story) {
  const issues=check(story);
  if(issues.some(d=>d.severity==='error'))
    throw Object.assign(Error('Invalid playable story'),{issues});
  return story;
}

export function exportPlayable(backupJSON) {
  return JSON.stringify(playable(restore(backupJSON).story),null,2);
}

export function importPlayable(json) {
  return playable(JSON.parse(json));
}
