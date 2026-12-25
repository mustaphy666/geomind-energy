"use client";

import { curvePicks } from "@/lib/curves";
import { isPrivate, API_URL, apiFetch, analyzeWell } from "@/lib/api";
import { useRef, useEffect, useState } from "react";

type Entry = { id: string; project: string; file: string; date: string; net: number };
type Save = Entry & { snapshot: any };

const temporary = new Map<string,Save>();
async function access(mode: "list" | "save" | "open" | "remove", id = "", data?: Save) {
  if (isPrivate()) {
    if (mode==="list") return Array.from(temporary.values(), ({id,project,file,date,net})=>({id,project,file,date,net}));
    if (mode==="open") return temporary.get(id)?.snapshot;
    if (mode==="save" && data) temporary.set(id,data);
    if (mode==="remove") temporary.delete(id);
    return;
  }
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

export default function ProjectShelf({snapshot,restore,busy,batchSettings}: {
  batchSettings: Parameters<typeof analyzeWell>[1];
  snapshot: any; restore: (value:any)=>void; busy:boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [selected, select] = useState<string[]>([]);
  const [wells, show] = useState<Track[]>([]);
  const [progress, report] = useState<string[]>([]);
  async function batch(files: File[]) {
    if (!files.length) return;
    if (files.length>6) return setMessage("Select at most six files per batch.");
    setPending(true);
    setMessage("");
    report([]);
    const settings = {...batchSettings,include_ai:false};
    const ids:string[] = [];
    const seen = new Set<string>();
    setFilter("");
    try {
      for (const file of files) {
        let status = "Saved";
        try {
          if (!/\.las$/i.test(file.name)) throw Error("Expected LAS");
          const body = new FormData();
          body.append("file",file);
          const response = await apiFetch(API_URL + "/welllogs/upload",{method:"POST",body});
          if (!response.ok) throw Error("Upload rejected");
          const info = await response.json();
          const result = await analyzeWell(info.well_id,{...settings,...curvePicks(info)});
          const hash = result.summary.source_sha256;
          if (!hash || !Number.isFinite(result.summary.net_pay)) throw Error("Incomplete evaluation");
          if (seen.has(hash)) throw Error("Duplicate in batch");
          const id = crypto.randomUUID();
          const entry = {id,project:project.trim(),file:file.name,date:new Date().toISOString(),net:result.summary.net_pay};
          await access("save","",{...entry,snapshot:{info,result,settings:{...settings,...curvePicks(info)},baseline:null}});
          seen.add(hash);
          ids.push(id);
          setEntries(old=>[...old,entry]);
        } catch (err) {
          status = err instanceof Error ? err.message : "Import failed";
        }
        report(old=>[...old,file.name+" · "+status]);
      }
      if (ids.length) select(ids);
      setMessage("Saved "+ids.length+" of "+files.length+" evaluations");
    } finally { setPending(false); }
  }
  async function compare() {
    setPending(true);
    try {
      const tracks: Track[] = [];
      for (const id of selected) {
        const entry = entries.find(e=>e.id===id)!;
        const {result,settings,info} = await access("open",id);
        const {source_sha256,net_pay,gross_pay_thickness} = result.summary;
        if (!source_sha256 || !Number.isFinite(net_pay) || !Number.isFinite(gross_pay_thickness))
          throw Error();
        if (tracks.some(t=>t.source===source_sha256)) {
          setMessage("Choose only one evaluation per source file.");
          return;
        }
        const zones = (result.pay_intervals?.pay ?? []).map((z:any)=>{
          const scale = z.depth_unit==="ft" ? 0.3048 : z.depth_unit==="m" ? 1 : NaN;
          if (!Number.isFinite(scale*z.top) || !Number.isFinite(scale*z.base) || z.base<z.top)
            throw Error();
          return {top:z.top*scale,base:z.base*scale};
        });
        const factor = result.summary.depth_unit==="ft" ? 0.3048 : result.summary.depth_unit==="m" ? 1 : NaN;
        if (!Number.isFinite(factor)) throw Error();
        const samples = result.data.map((r:any)=>({
          md:Number.isFinite(r.DEPTH) ? r.DEPTH*factor : NaN, gap:r.DEPTH_BREAK,
          GR:r.GR, POROSITY:r.POROSITY, SW:r.SW
        }));
        tracks.push({samples,entry, name:info.metadata?.well_name, source:source_sha256,
          net:net_pay,gross:gross_pay_thickness,zones,settings:JSON.stringify(settings)});
      }
      show(tracks.sort((a,b)=>b.net-a.net));
      setMessage("");
      dialog.current?.showModal();
    } catch { setMessage("Cannot compare these evaluations. Reload and check units or save fresh results."); }
    finally { setPending(false); }
  }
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
      } else if (entry) { await access(mode,entry.id); select(ids=>ids.filter(id=>id!==entry.id)); }
      if (mode === 'open') return;
      setEntries(await access("list"));
      setMessage(mode==="save"?"Evaluation saved":"Evaluation removed");
    } catch (error) { console.error("Project storage", error); setMessage("Storage operation failed. Check browser permissions and free space."); }
    finally { setPending(false); }
  }
  return <fieldset disabled={pending || busy} className="min-w-0 space-y-3 rounded-xl border border-white/10 bg-white/5 p-4 text-sm">
    <h2 className="font-semibold">Projects &amp; wells</h2>
    <p className="text-xs text-slate-400">{isPrivate() ? "Private session. Saved evaluations clear on reload or sign out. Server files remain." : "Saving keeps results in this browser. Recalculation needs the original server log."}</p>
    <input aria-label="Project name" className="w-full rounded border border-white/20 p-2" value={project} onChange={e=>setProject(e.target.value)}/>
    <button className="w-full rounded bg-teal-200 p-2 font-semibold text-teal-950 disabled:opacity-40" disabled={!snapshot || !project.trim()} onClick={()=>act("save")}>Save evaluation</button>
    <label className="block rounded-lg border border-teal-300/30 p-3">
      <strong>Bulk LAS import</strong>
      <span className="block text-xs text-slate-300">Up to six files. Uses current settings without AI. Saves and selects successful evaluations.</span>
      <input type="file" multiple accept=".las" aria-label="Bulk LAS files" disabled={!project.trim()}
        className="mt-2 w-full text-xs" onChange={e=>{
          const files = Array.from(e.target.files ?? []);
          e.target.value="";
          void batch(files);
        }}/>
    </label>
    <ul className="break-words text-xs" aria-live="polite">{progress.map((line,i)=><li key={i}>{line}</li>)}</ul>
    {message && <p role="status">{message}</p>}
    {entries.length>0 && <input className="w-full rounded border border-white/20 p-2" placeholder="Find project or well" value={filter} onChange={e=>setFilter(e.target.value)}/>}
    <button type="button" className="w-full rounded border border-teal-300 p-2 disabled:opacity-50"
      disabled={selected.length<2} onClick={compare}>Compare wells ({selected.length}/6)</button>
    {selected.length>0 && <button type="button" onClick={()=>select([])}>Clear selection</button>}
    <dialog onClose={()=>show([])} ref={dialog} className="m-auto w-[92vw] max-w-6xl rounded-xl bg-slate-950 p-6 text-slate-100 backdrop:bg-black/70">
      <button type="button" className="float-right rounded border px-3 py-1" onClick={()=>dialog.current?.close()}>Close comparison</button>
      {wells.length>0 && <Comparison wells={wells}/>}
    </dialog>
    <div className="max-h-80 overflow-auto">
      {entries.slice().sort((a,b)=>b.date.localeCompare(a.date)).filter(e=>(e.project+" "+e.file).toLowerCase().includes(filter.toLowerCase())).map(e=>
        <article className="border-t border-white/10 py-3 break-all" key={e.id}>
          <input type="checkbox" className="mr-2" aria-label={"Compare "+e.project+" "+e.file}
            checked={selected.includes(e.id)} disabled={selected.length>=6 && !selected.includes(e.id)}
            onChange={()=>select(ids=>ids.includes(e.id)?ids.filter(id=>id!==e.id):[...ids,e.id])}/>
          <strong>{e.project} / {e.file}</strong>
          <p className="text-xs text-slate-300">{new Date(e.date).toLocaleString()} · {e.net.toFixed(3)} m net</p>
          <button type="button" className="my-2 mr-5 rounded border border-teal-200/40 px-4 py-2 text-teal-200" onClick={()=>act("open",e)}>Restore</button>
          <button className="text-rose-300" onClick={()=>act("remove",e)}>Remove</button>
        </article>)}
    </div>
  </fieldset>;
}

type Curve = "GR" | "POROSITY" | "SW";
type Sample = {md:number; gap:boolean} & Record<Curve, number|null>;
type Track = {
  samples: Sample[];
  entry: Entry;
  source: string;
  name?: string;
  settings: string;
  net: number;
  gross: number;
  zones: {top:number; base:number}[];
};

function Comparison({wells}:{wells:Track[]}) {
  const zones = wells.flatMap(w=>w.zones);
  const [curve,setCurve] = useState<Curve>("GR");
  let start = zones.reduce((v,z)=>Math.min(v,z.top),Infinity);
  let end = zones.reduce((v,z)=>Math.max(v,z.base),-Infinity);
  let low = 0, high = curve==="GR" ? 150 : 1;
  for (const well of wells) for (const sample of well.samples) {
    if (!Number.isFinite(sample.md)) continue;
    start = Math.min(start,sample.md);
    end = Math.max(end,sample.md);
    const v = sample[curve];
    if (v!=null && Number.isFinite(v)) {
      low = Math.min(low,v);
      high = Math.max(high,v);
    }
  }
  function trace(samples:Sample[]) {
    let connected = false;
    const path:string[] = [];
    for (const sample of samples) {
      const value = sample[curve];
      if (value==null || !Number.isFinite(value) || !Number.isFinite(sample.md)) {
        connected=false;
        continue;
      }
      const x = 65+110*(value-low)/(high-low);
      path.push((connected && !sample.gap ? "L":"M")+x.toFixed(2)+" "+y(sample.md).toFixed(2));
      connected=true;
    }
    return path.join("");
  }
  const y = (md:number)=>20+320*(md-start)/(end-start);
  return <>
    <h2 className="text-xl font-semibold">Multi-well interpretation</h2>
    <p className="my-3 text-slate-300">Ranked by candidate net pay. Check well identities, logged coverage and depth references.
      Shared measured depth (m) does not establish formation correlation or true vertical thickness.</p>
    {wells.some(w=>w.settings!==wells[0].settings) &&
      <p className="text-amber-300">Interpretation settings differ. Match settings before comparing reservoir quality.</p>}
    <label>Shared curve <select className="rounded bg-slate-800 p-2" value={curve}
      onChange={e=>setCurve(e.target.value as Curve)}>
      <option value="GR">Gamma ray (GR, native units)</option>
      <option value="POROSITY">Porosity (fraction)</option>
      <option value="SW">Water saturation (fraction)</option>
    </select></label>
    <p className="text-xs text-amber-200">Gold line · {low} to {high} left to right. Verify GR units match. Teal bands show gross pay windows.</p>
    <div className="flex overflow-x-auto py-4">
      {wells.map(w=><article key={w.entry.id} className="w-64 shrink-0 border-l border-slate-700 px-3">
        <h3 className="truncate font-bold">{w.name || "Unnamed"}</h3>
        <p className="truncate" title={w.entry.file}>{w.entry.file}</p>
        <p className="truncate text-slate-400">{w.entry.project}</p>
        <p className="mt-4 text-lg text-teal-300">Net {w.net.toFixed(3)} m</p>
        <p>Gross {w.gross.toFixed(3)} m</p>
        <p>NTG {w.gross ? (100*w.net/w.gross).toFixed(1)+"%" : "—"}</p>
        {end>start && <svg viewBox="0 0 180 360" className="h-80 w-full" role="img" aria-label={"Gross pay windows for "+w.entry.file}>
          {[0,1,2,3,4].map(i=><g key={i}>
            <text x="0" y={24+80*i} fill="#cbd5e1" fontSize="11">{(start+(end-start)*i/4).toFixed(2)}</text>
            <path d={"M65 "+(20+80*i)+"h110"} stroke="#475569"/>
          </g>)}
          {w.zones.map((z,i)=><rect key={i} x="74" width="92" opacity="0.4" y={y(z.top)}
            height={Math.max(1,y(z.base)-y(z.top))} fill="#2dd4bf"/>)}
          <path data-curve={curve} d={trace(w.samples)} fill="none" stroke="#fcd34d" strokeWidth="1.5"/>
        </svg>
        }
        {!w.samples.some(s=>Number.isFinite(s[curve])) && <p>Curve unavailable</p>}
        <p>Gross windows · MD (m)</p>
        {!w.zones.length && <p>No candidate pay</p>}
        {w.zones.map((z,i)=><p key={i} className="tabular-nums">{z.top.toFixed(3)} – {z.base.toFixed(3)}</p>)}
      </article>)}
    </div>
  </>;
}
