import {build} from 'esbuild';
import {mkdir,copyFile,readdir,readFile,writeFile} from 'node:fs/promises';
import {guard,project} from './target.mjs';
guard(project,JSON.parse(await readFile('firebase.json')));
await mkdir('dist',{recursive:true});
const files=['index.html','studio.css','studio.js'];
for(const entry of await readdir('dist',{withFileTypes:true})) {
  if(!entry.isFile() || !files.includes(entry.name)) throw Error('Unexpected public file '+entry.name);
}
await copyFile('index.html','dist/index.html');
// Molly's tutorial styles ride in the one stylesheet (the CSP allows no inline <style>).
await writeFile('dist/studio.css',(await readFile('studio.css','utf8'))+'\n'+(await readFile('molly/tutorial.css','utf8')));
const result=await build({entryPoints:['main.mjs'],bundle:true,metafile:true,
  minify:true,format:'esm',outfile:'dist/studio.js',legalComments:'inline'});
for (const name of Object.keys(result.metafile.inputs)) {
  if(!name.startsWith('node_modules/') && !['main.mjs','workspace.mjs','library.mjs','target.mjs',
    'draft.mjs','editor.mjs','story/index.mjs','story/graph.mjs','story/format.mjs',
    'story/player.mjs','publication.mjs','workflow.mjs',
    'molly/mount.mjs','molly/tutorial.js','tutorial.json','events.mjs'].includes(name))
    throw Error('Unapproved input '+name);
}
