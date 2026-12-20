// Invoke with npx --package firebase-tools@latest -c "node ops.mjs ...".
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { guard, project } from './target.mjs';

const [action, id, emailArg, role, extra] = process.argv.slice(2);
const config = JSON.parse(readFileSync('firebase.json'));
guard(id,config);
const bin = process.env.PATH.split(path.delimiter).find(dir =>
  existsSync(path.resolve(dir,'../firebase-tools/lib/auth.js')));
if (!bin) throw Error('Run via npx with firebase-tools.');
const lib = path.resolve(bin,'../firebase-tools/lib');
const cli = (...args) => execFileSync(process.execPath, [path.join(lib,'bin/firebase.js'),
  ...args,'--project',project,'--non-interactive'], {stdio:'inherit'});
if (action === 'deploy' && !emailArg) {
  await import('./build.mjs');
  cli('deploy','--only','firestore:rules,firestore:indexes');
  cli('deploy','--only','hosting');
} else {
  const auth = createRequire(import.meta.url)(path.join(lib,'auth.js'));
  const account = auth.getGlobalDefaultAccount();
  if (!account) throw Error('Firebase CLI sign-in required.');
  if (action === 'auth' && !emailArg) {
    const googleSignIn = {oAuthBrandDisplayName:'XOX Chapter Studio',
      supportEmail:account.user.email, authorizedRedirectUris:[
        'https://'+project+'.firebaseapp.com/__/auth/handler',
        'https://'+project+'.web.app/__/auth/handler']};
    writeFileSync('auth.local.json',JSON.stringify({auth:{providers:{googleSignIn}}}));
    cli('deploy','--only','auth','--config','auth.local.json');
  } else if (action === 'member' && !extra && ['artist','director','off'].includes(role)) {
    const email = (emailArg === 'self' ? account.user.email : emailArg).toLowerCase();
    if (!/^[a-z0-9._+-]+@[a-z0-9.-]+\.[a-z]+$/.test(email)) throw Error('Invalid email');
    const token = await auth.getAccessToken(account.tokens.refresh_token,
      ['https://www.googleapis.com/auth/cloud-platform']);
    const url = 'https://firestore.googleapis.com/v1/projects/'+project+
      '/databases/(default)/documents/members/'+encodeURIComponent(email);
    const res = await fetch(url,{method:'PATCH',headers:{Authorization:'Bearer '+token.access_token,
      'Content-Type':'application/json'}, body:JSON.stringify({fields:{
        enabled:{booleanValue:role!=='off'},role:{stringValue:role==='off'?'artist':role}
      }})});
    if (!res.ok) throw Error('Membership update failed: '+res.status+' '+(await res.json()).error.message);
    console.log('Membership updated for', email, role);
  } else throw Error('Expected auth, deploy, or member <project> <email|self> <artist|director|off>');
}
