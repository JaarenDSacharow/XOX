import { collection, doc, getDocFromServer, onSnapshot, query, orderBy,
  runTransaction, serverTimestamp } from 'firebase/firestore';

export function library(db, email) {
  const chapters = collection(db, 'chapters');
  const revision = (id,key) => doc(chapters,id,'revisions',key);
  const list = (ref,next,fail) => onSnapshot(query(ref,orderBy('updated','desc')),
    snapshot => next(snapshot.docs.map(d => ({...d.data(),id:d.id}))), fail);
  return {
    watch: (next,fail) => list(chapters,next,fail),
    history: (id,next,fail) => list(collection(chapters,id,'revisions'),next,fail),
    async read(id,key) {
      const result = await getDocFromServer(revision(id,key));
      if (!result.exists()) throw Error('Revision unavailable');
      return result.data();
    },
    async save({id,head,parent,title,body,note}) {
      const ref = doc(chapters,id), rev = revision(id,head);
      const data = {parent, title, body, note, author:email};
      const attempt=()=>runTransaction(db,async tx => {
        const existing = await tx.get(rev);
        if (existing.exists()) {
          if (!Object.entries(data).every(([k,v])=>existing.data()[k]===v))
            throw Error('Revision ID reused');
          return { head };
        }
        const current = (await tx.get(ref)).data()?.head || '';
        if (current !== parent) return { conflict: current };
        const updated = serverTimestamp();
        tx.set(rev,{...data,updated});
        tx.set(ref,{head,title,updated,author:email});
        return {head};
      });
      try { return await attempt(); }
      catch(err) {
        // Rules can see a concurrent commit before the SDK reports a stale read.
        if(err.code!=='permission-denied') throw err;
        const current=(await getDocFromServer(ref)).data()?.head || '';
        if(current===parent) throw err;
        return attempt();
      }
    }
  };
}
