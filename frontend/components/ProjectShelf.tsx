"use client";

import { useEffect, useState } from "react";

type Entry = { id: string; project: string; file: string; date: string; net: number };
type Save = Entry & { snapshot: any };

async function access(mode: "list" | "save" | "open" | "remove", id = "", data?: Save) {
  const db = await new Promise<IDBDatabase>((resolve,reject) => {
    const request = indexedDB.open("geomind-local",1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore("entries",{keyPath:"id"});
      request.result.createObjectStore("results");
    };
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
  });
  try {
    return await new Promise<any>((resolve,reject) => {
      const tx = db.transaction(["entries","results"],mode === "list" || mode === "open" ? "readonly":"readwrite");
      const entries = tx.objectStore("entries"), results = tx.objectStore("results");
      let read: IDBRequest | undefined;
      if (mode === "list") read = entries.getAll();
      if (mode === "open") read = results.get(id);
      if (mode === "remove") { entries.delete(id); results.delete(id); }
      if (mode === "save" && data) {
        const {snapshot,...entry} = data;
        entries.put(entry);
        results.put(snapshot,entry.id);
      }
      tx.oncomplete = () => resolve(read?.result);
      tx.onabort = () => reject(tx.error);
    });
  } finally { db.close(); }
}

export default function ProjectShelf({snapshot,restore,busy}: {
  snapshot: any; restore: (value:any)=>void; busy:boolean;
}) {
  const [entries,setEntries] = useState<Entry[]>([]);
  const [project,setProject] = useState("My project");
  const [filter,setFilter] = useState("");
  const [pending,setPending] = useState(false);
  const [message,setMessage] = useState("");
  useEffect(()=>{ access("list").then(setEntries).catch(()=>setMessage("Browser storage unavailable.")); },[]);
  async function act(mode:"save"|"open"|"remove",entry?:Entry) {
    if (mode==="remove" && !confirm("Remove this saved evaluation from this browser?")) return;
    setPending(true);
    setMessage('Working…');
    try {
      if (mode==="save") {
        await access(mode,"",{id:crypto.randomUUID(),date:new Date().toISOString(),project:project.trim(),
          file:snapshot.info.filename,net:snapshot.result.summary.net_pay,snapshot});
      } else if (entry && mode==="open") {
        const value = await access(mode,entry.id);
        if (!value) throw Error();
        restore(value);
        setMessage("Evaluation restored");
        setProject(entry.project);
      } else if (entry) await access(mode,entry.id);
      if (mode === 'open') return;
      setEntries(await access("list"));
      setMessage(mode==="save"?"Evaluation saved":"Evaluation removed");
    } catch (error) { console.error("Project storage", error); setMessage("Storage operation failed. Check browser permissions and free space."); }
    finally { setPending(false); }
  }
  return <fieldset disabled={pending || busy} className="min-w-0 space-y-3 rounded-xl border border-white/10 bg-white/5 p-4 text-sm">
    <h2 className="font-semibold">Projects &amp; wells</h2>
    <p className="text-xs text-slate-400">Saving keeps measurements, results and baseline in this browser. Recalculation needs the original server log.</p>
    <input aria-label="Project name" className="w-full rounded border border-white/20 p-2" value={project} onChange={e=>setProject(e.target.value)}/>
    <button className="w-full rounded bg-teal-200 p-2 font-semibold text-teal-950 disabled:opacity-40" disabled={!snapshot || !project.trim()} onClick={()=>act("save")}>Save evaluation</button>
    {message && <p role="status">{message}</p>}
    {entries.length>0 && <input className="w-full rounded border border-white/20 p-2" placeholder="Find project or well" value={filter} onChange={e=>setFilter(e.target.value)}/>}
    <div className="max-h-80 overflow-auto">
      {entries.slice().sort((a,b)=>b.date.localeCompare(a.date)).filter(e=>(e.project+" "+e.file).toLowerCase().includes(filter.toLowerCase())).map(e=>
        <article className="border-t border-white/10 py-3 break-all" key={e.id}>
          <strong>{e.project} / {e.file}</strong>
          <p className="text-xs text-slate-300">{new Date(e.date).toLocaleString()} · {e.net.toFixed(3)} m net</p>
          <button type="button" className="my-2 mr-5 rounded border border-teal-200/40 px-4 py-2 text-teal-200" onClick={()=>act("open",e)}>Restore</button>
          <button className="text-rose-300" onClick={()=>act("remove",e)}>Remove</button>
        </article>)}
    </div>
  </fieldset>;
}
