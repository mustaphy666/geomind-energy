"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight } from "lucide-react";

// GR from Demo01_m.las. Retained samples follow docs/single-well.md.
const gamma = [46,30,38,107,95,109,103,100,98,93,52,51,42];
const scenarios = [
  { sw:60, min:2, retained:[0,1,2,10,11,12], note:"Seven metres of non-pay separate the two intervals." },
  { sw:50, min:2, retained:[0,1,2], note:"Only one sample qualifies in the lower interval. It falls short of the two-metre minimum." },
  { sw:50, min:1, retained:[0,1,2,10], note:"The sample at 1010 m now meets the minimum thickness." }
];

export default function Home() {
  const [index, choose] = useState(0);
  const scenario = scenarios[index];
  return <main className="min-h-screen bg-[#f6f4ed] text-[#172e31]">
    <div className="mx-auto max-w-7xl px-5 md:px-12">
      <header className="flex items-center justify-between border-b border-[#193937] py-5">
        <span className="flex items-center gap-2 text-lg font-bold tracking-tight">
          <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
            <path fill="#176356" d="M0 0H32V7L0 17ZM0 20L32 10V17L0 27Z"/>
            <path fill="#ad4822" d="M0 30L32 20V32H0Z"/>
          </svg>GeoMind Energy
        </span>
        <Link className="text-sm underline underline-offset-4" href="/workspace#demo">Try the demo</Link>
      </header>
      <div className="grid items-center gap-10 py-10 lg:grid-cols-[4fr_5fr] lg:gap-20 lg:py-16">
        <section>
          <p className="text-sm font-semibold text-[#96401d]">Well logs / Formation evaluation</p>
          <h1 className="my-6 text-[clamp(2.9rem,5.3vw,5rem)] leading-[1.03] tracking-tight" style={{fontFamily:"Georgia, serif"}}>Where does the pay begin and end?</h1>
          <p className="max-w-md text-lg leading-8">Read your LAS curves, compare wells and see which depths drop out when you tighten a cutoff.</p>
          <Link className="my-7 inline-flex items-center gap-6 rounded bg-[#15584e] px-5 py-3 font-semibold text-white hover:bg-[#103b36]" href="/workspace">Open workspace <ArrowRight size={18}/></Link>
          <p className="text-sm">No log handy? The demo includes a real North Sea well.</p>
        </section>
        <figure className="min-w-0 border-y-2 border-[#193937] py-4">
          <figcaption className="flex flex-wrap items-baseline justify-between gap-2">
            <strong>Demo 01 · Synthetic well</strong>
            <output className="text-xl font-bold tabular-nums text-[#15584e]">{scenario.retained.length} m net pay</output>
          </figcaption>
          <svg className="my-4 w-full bg-[#fffef9]" viewBox="0 0 448 322" role="img" aria-label="Measured depth, gamma ray and retained pay at one-metre sampling">
            <g fontFamily="monospace" fontSize="13" fill="#263f40">
              <text x="9" y="22">MD (m)</text><text x="95" y="22">GR (API)</text><text x="324" y="22">Retained pay</text>
              <text x="90" y="42">0</text><text x="273" y="42">150</text>
              {gamma.map((v,i)=><g key={i}>
                <path d={"M0 "+(52+i*20)+"h448"} stroke="#d9ded8"/>
                <text x="15" y={67+i*20}>{1000+i}</text>
                {scenario.retained.includes(i) && <rect x="326" y={52+i*20} width="94" height="20" fill="#176356"/>}
              </g>)}
              {[90,160,230,300].map(x=><path key={x} d={"M"+x+" 52v260"} stroke="#ccd4cf"/>)}
              <polyline points={gamma.map((v,i)=>(90+1.4*v)+","+(62+i*20)).join(" ")} fill="none" stroke="#aa431a" strokeWidth="2.5"/>
            </g>
          </svg>
          <fieldset>
            <legend className="mb-2 text-sm">Compare water saturation and minimum gross thickness</legend>
            <div className="grid grid-cols-3 gap-1">
              {scenarios.map((s,i)=><button key={i} aria-pressed={index===i} onClick={()=>choose(i)}
                className="cursor-pointer border border-[#526967] py-2 text-sm aria-pressed:bg-[#193937] aria-pressed:text-white">
                Sw ≤ {s.sw}% · {s.min} m
              </button>)}
            </div>
          </fieldset>
          <p className="mt-3 min-h-10 text-sm" aria-live="polite">{scenario.note}</p>
        </figure>
      </div>
    </div>
  </main>;
}
