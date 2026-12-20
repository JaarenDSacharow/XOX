import {build} from 'esbuild';
import {mkdir,copyFile,readdir,readFile} from 'node:fs/promises';
import {guard,project} from './target.mjs';
guard(project,JSON.parse(await readFile('firebase.json')));
await mkdir('dist',{recursive:true});
const files=['index.html','studio.css','studio.js'];
for(const entry of await readdir('dist',{withFileTypes:true})) {
  if(!entry.isFile() || !files.includes(entry.name)) throw Error('Unexpected public file '+entry.name);
}
for (const file of files.slice(0,2)) await copyFile(file,'dist/'+file);
const result=await build({entryPoints:['main.mjs'],bundle:true,metafile:true,
  minify:true,format:'esm',outfile:'dist/studio.js',legalComments:'inline'});
for (const name of Object.keys(result.metafile.inputs)) {
  if(!name.startsWith('node_modules/') && !['main.mjs','workspace.mjs','library.mjs','target.mjs',
    'draft.mjs','editor.mjs','story/index.mjs','story/graph.mjs','story/format.mjs'].includes(name))
    throw Error('Unapproved input '+name);
}
