"use client";

import dynamic from "next/dynamic";
import { useState } from "react";

const Plot = dynamic(() => import("react-plotly.js"), {ssr:false});

export default function Crossplots({rows,summary}:{rows:any[]; summary:any}) {
  const [open,setOpen] = useState(false);
  const s = summary.settings;
  return <section id="diagnostics" className="rounded-xl border border-white/10 p-5 text-sm">
    {summary.model_notes?.map((note:string) => <p className="mb-2 text-amber-200" key={note}>{note}</p>)}
    <button className="rounded border border-teal-300/50 px-4 py-2 text-teal-200"
      aria-expanded={open} onClick={()=>setOpen(!open)}>Petrophysical crossplots</button>
    {open && <div className="mt-5 grid gap-6 xl:grid-cols-2">
      {[false,true].map(pickett=>{
        const valid = rows.filter(r=>pickett ? r.RT > 0 && r.POROSITY > 0 :
          Number.isFinite(r.NPHI) && r.RHOB > 0);
        const stride = Math.max(1,Math.ceil(valid.length / 4000));
        const points = valid.filter((_,i)=>i%stride===0);
        const phi = Array.from({length:81},(_,i)=>10**(-2+i/40));
        return <div key={String(pickett)} className="min-w-0">
          <h3 className="font-medium">{pickett ? "Pickett · " + (s.porosity_basis ?? "total") : "Neutron–density"}</h3>
          {!points.length ? <p>No usable paired measurements.</p> : <>
            <Plot useResizeHandler style={{width:"100%",height:390}}
              config={{responsive:true,displaylogo:false}}
              layout={{paper_bgcolor:"#102528",plot_bgcolor:"#102528",font:{color:"#d7e7ed"},
                margin:{l:70,t:20,b:80,r:25},legend:{orientation:"h",y:-.21},
                xaxis:{type:pickett?"log":"linear",title:{text:pickett?"Porosity (fraction)":"NPHI (fraction)"}},
                yaxis:{type:pickett?"log":"linear",title:{text:pickett?"Rt (ohm m)":"RHOB (g/cm³)"}}}}
              data={[{type:"scatter",mode:"markers",name:"Samples",
                x:points.map(r=>pickett?r.POROSITY:r.NPHI),y:points.map(r=>pickett?r.RT:r.RHOB),
                text:points.map(r=>r.DEPTH+" "+summary.depth_unit),
                marker:{size:5,color:points.map(r=>r.RETAINED_PAY?"#5eead4":"#94a3b8")}},
                ...(pickett?[1,.5].map(sw=>({type:"scatter" as const,mode:"lines" as const,
                  name:"Archie "+(100*sw)+"%",x:phi,y:phi.map(p=>s.a*s.rw/(p**s.m*sw**s.n))})):[])]}/>
            <p className="text-xs text-slate-300">{points.length} of {valid.length} usable pairs displayed. Teal marks retained pay.
              {pickett && " Archie lines are clean-rock references only, even for Indonesia."}</p>
          </>}
        </div>;
      })}
    </div>}
  </section>;
}
