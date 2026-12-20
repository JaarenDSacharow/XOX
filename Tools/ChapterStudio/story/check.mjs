import {readFileSync} from 'node:fs';
import {rehearsal} from './source.mjs';
import {BACKUP,restore} from './format.mjs';
import {check} from './index.mjs';

try {
  const file=process.argv[2];
  const source=file && readFileSync(file,'utf8');
  let story=file ? JSON.parse(source) : rehearsal();
  if(story?.format===BACKUP) story=restore(source).story;
  const issues=check(story);
  for(const {severity,path,code,message} of issues)
    console.log(severity,path||'/',code,message);
  const errors=issues.filter(d=>d.severity==='error').length;
  console.log(errors+' errors, '+(issues.length-errors)+' warnings');
  if(errors) process.exitCode=1;
} catch(err) {
  console.error(err.message);
  process.exitCode=1;
}
