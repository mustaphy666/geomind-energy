import Link from "next/link";
import { ArrowUpRight, Layers3 } from "lucide-react";

export default function Home() {
  return <main className="min-h-screen bg-[#071719] text-white">
    <div className="mx-auto max-w-6xl px-7">
      <header className="flex items-center justify-between border-b border-white/15 py-7">
        <span className="flex items-center gap-3 font-semibold"><Layers3 className="text-teal-300"/> GeoMind Energy</span>
        <Link href="/workspace" className="text-sm text-teal-200">Workspace ↗</Link>
      </header>
      <div className="grid items-center gap-12 py-16 lg:grid-cols-2 lg:py-28">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-teal-300">Formation evaluation · Single well</p>
          <h1 className="my-7 text-5xl font-medium tracking-tight lg:text-7xl">See why your <span className="text-teal-200">net pay</span> changed.</h1>
          <p className="max-w-md text-lg leading-relaxed text-slate-300">Read LAS logs, test reservoir cutoffs and trace each gain or loss back to the measured depth.</p>
          <Link href="/workspace" className="mt-9 inline-flex gap-4 rounded-lg bg-teal-200 px-6 py-4 font-semibold text-teal-950">Open workspace <ArrowUpRight/></Link>
          <Link href="/workspace#demo" className="inline-flex px-5 py-4 text-teal-200 underline underline-offset-4">Try the demo</Link>
          <p className="mt-5 text-sm text-slate-400">Local analysis · No AI key required</p>
        </div>
        <figure className="rounded-2xl border border-white/15 bg-[#102528] p-7">
          <figcaption className="flex justify-between text-sm"><strong>Demo 01</strong><span className="text-slate-300">Synthetic log · 1 m spacing</span></figcaption>
          <div className="mt-7 grid grid-cols-3 gap-3 text-right font-mono text-xs text-slate-300"><span>Depth (m)</span><span>A · Sw ≤ 60%</span><span>B · Sw ≤ 50%</span></div>
          {Array.from({length:13},(_,i)=><div key={i} className="mt-1 grid grid-cols-3 gap-3 text-right font-mono text-xs text-slate-400">
            <span>{1000+i}</span><span className={i<3 || i>=10 ? "bg-teal-300":"bg-white/5"}/>
            <span className={i<3 ? "bg-teal-300":i>=10 ? "bg-rose-400/70":"bg-white/5"}/>
          </div>)}
          <div className="mt-6 grid grid-cols-3 gap-3 text-right text-lg"><span>Net pay</span><strong>6 m</strong><strong>3 m</strong></div>
          <p className="mt-5 border-t border-white/15 pt-4 text-sm text-slate-300">Pink marks lost pay. Two samples exceed the tighter saturation limit. The remaining metre falls below the 2 m minimum.</p>
        </figure>
      </div>
    </div>
  </main>;
}
