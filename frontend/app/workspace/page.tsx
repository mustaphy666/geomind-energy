"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { API_URL, analyzeWell, apiFetch, isPrivate, runTrustCheck, session } from "@/lib/api";
import { lengthLabel } from "@/lib/measurements";
import type { TrustResult } from "@/lib/trust";
import { reportNotes } from "@/lib/trust";
import Crossplots from "@/components/Crossplots";
import InterpretationLab from "@/components/InterpretationLab";
import IntervalTable from "@/components/IntervalTable";
import PetrophysicsSettings from "@/components/PetrophysicsSettings";
import ProjectShelf from "@/components/ProjectShelf";
import ResultSummary from "@/components/ResultSummary";
import TrustPanel from "@/components/TrustPanel";
import UncertaintyPanel from "@/components/UncertaintyPanel";
import WellLogViewer from "@/components/WellLogViewer";
import WellUpload from "@/components/WellUpload";

export default function Workspace() {
  const [state,set] = useState("Checking connection…");
  const [busy,wait] = useState(true);
  async function enter(token="") {
    wait(true);
    try { set(await session(token) ? "" : token ? "Invalid access key" : "Private workspace"); }
    catch { set("Cannot connect. Check the server and retry."); }
    finally { wait(false); }
  }
  useEffect(()=>{ void enter(); },[]);
  if (!state) return <Workbench/>;
  return <main className="min-h-screen bg-[#152529] px-6 py-24 text-white">
    <form className="mx-auto max-w-sm space-y-5" onSubmit={e=>{
      e.preventDefault();
      const input = e.currentTarget.elements.namedItem("key") as HTMLInputElement;
      void enter(input.value.trim());
      input.value="";
    }}>
      <Link href="/">GeoMind Energy</Link>
      <h1 role="status" className="text-2xl">{state}</h1>
      {!busy && <><label className="block">Access key
        <input name="key" type="password" autoComplete="off" className="mt-2 w-full border p-3"/>
      </label><button className="bg-teal-200 px-5 py-3 text-teal-950">Continue</button></>}
    </form>
  </main>;
}

function Workbench() {
  const [wellId, setWellId] = useState<string | null>(null);
  const [wellInfo, setWellInfo] = useState<any | null>(null);
  const [latest, setLatest] = useState<any>(null);
  const [baseline, setBaseline] = useState<any>(null);
  const [trust, setTrust] = useState<TrustResult | null>(null);
  const [trustError, setTrustError] = useState("");
  const [analyzingWell, setAnalyzingWell] = useState(false);
  const [uploadingWell, setUploadingWell] = useState(false);
  const trustRun = useRef(0);

  const [petroSettings, setPetroSettings] =
  useState({
    vsh_model: "linear",
    porosity_basis: "total",
    sw_model: "archie",
    phi_sh: null as number | null,
    r_sh: null as number | null,
    gr_clean: 20,
    gr_shale: 120,

    rho_matrix: 2.65,
    rho_fluid: 1.0,

    rw: 0.05,

    a: 1.0,
    m: 2.0,
    n: 2.0,

    vsh_cutoff: 0.40,
    porosity_cutoff: 0.10,
    sw_cutoff: 0.60,
    min_thickness: 2,
    max_gap_m: 0,
    rt_curve: "RT",
    nphi_curve: null as string | null,
    include_ai: false,
  });

  const [lastSettings, setLastSettings] = useState<typeof petroSettings | null>(null);
  const changed = lastSettings && Object.entries(lastSettings).some(
    ([key, value]) => key !== "include_ai" && value !== petroSettings[key as keyof typeof petroSettings]
  );

  // Runs after every evaluation. A slow answer for an earlier well is ignored.
  async function checkTrust(id: string, settings: typeof petroSettings) {
    const run = ++trustRun.current;
    setTrust(null);
    setTrustError("");
    try {
      const value = await runTrustCheck(id, settings.rt_curve, settings.nphi_curve);
      if (run === trustRun.current) setTrust(value as TrustResult);
    } catch (error) {
      if (run === trustRun.current) setTrustError(error instanceof Error ? error.message : "Trust check failed");
    }
  }

  async function handleWellAnalysis() {
    if (!wellId || uploadingWell || analyzingWell) return;
    setAnalyzingWell(true);
    try {
      const result = await analyzeWell(wellId, petroSettings);
      applyResult(result, petroSettings, wellId);
    } catch (error) {
      alert(error instanceof Error ? error.message : "Well analysis failed");
    } finally {
      setAnalyzingWell(false);
      // Every external interpretation needs a fresh opt-in.
      setPetroSettings((s) => ({ ...s, include_ai: false }));
    }
  }

const handleDownloadPDF = async () => {

  if (!latest?.report) {
    return;
  }

  try {

    const response = await apiFetch(
      API_URL + "/petrophysics/report/pdf",
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body: JSON.stringify(reportNotes(latest.report, trust, trustError)),
      }
    );

    if (!response.ok) {
      throw new Error(
        "Failed to generate PDF"
      );
    }

    const blob =
      await response.blob();

    const url =
      window.URL.createObjectURL(
        blob
      );

    const link =
      document.createElement("a");

    link.href = url;

    link.download =
      "GeoMind_Formation_Report.pdf";

    document.body.appendChild(link);

    link.click();

    link.remove();

    window.URL.revokeObjectURL(url);

  } catch (error) {

    alert(error instanceof Error ? error.message : "Failed to generate PDF");

  }
};


  const [demoError, setDemoError] = useState("");
  async function demo() {
    setDemoError("");
    setAnalyzingWell(true);
    try {
      const sample = await fetch("/Demo01_m.las");
      if (!sample.ok) throw Error("Demo file unavailable");
      const body = new FormData();
      body.append("file", await sample.blob(), "Demo01_m.las");
      const response = await apiFetch(API_URL + "/welllogs/upload", {method:"POST",body});
      if (!response.ok) throw Error("Demo upload failed");
      const info = await response.json();
      const settings = {...petroSettings,include_ai:false};
      const result = await analyzeWell(info.well_id,settings);
      restore({info,result,settings,baseline:null});
    } catch (e) {
      setDemoError("Could not run demo. Check the API connection and retry.");
    } finally { setAnalyzingWell(false); }
  }
  function applyResult(result: any, settings: typeof petroSettings, id: string) {
    setLatest(result);
    setLastSettings({ ...settings, include_ai: false });
    void checkTrust(id, settings);
  }
  function restore(value: any) {
    setWellInfo(value.info);
    setWellId(value.info.well_id);
    setPetroSettings({ ...value.settings, include_ai: false });
    setBaseline(value.baseline);
    applyResult(value.result, value.settings, value.info.well_id);
  }

  const summary = latest?.summary;
  const rows = latest?.data ?? [];
  const needsCurve = wellInfo && !wellInfo.curves?.some((c: any) => c.mnemonic === petroSettings.rt_curve);
  const drawer = "rounded-2xl border border-white/10 bg-white/5 px-5 py-4";

  return (
    <main className="workbench min-h-screen bg-[#152529] text-white">
      <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0f1d21] px-5 py-3">
        <Link href="/" className="font-semibold text-teal-200">GeoMind Energy</Link>
        <nav className="flex flex-wrap gap-5 text-sm text-slate-200">
          <a href="#projects">Wells</a>
          {summary && <><a href="#summary">Summary</a><a href="#logs">Logs</a><a href="#intervals">Intervals</a><a href="#advanced">Advanced</a></>}
          {isPrivate() && <button onClick={() => window.location.reload()}>Sign out</button>}
        </nav>
      </header>

      <div className="mx-auto grid items-start gap-5 px-4 py-5 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside id="projects" className="scroll-mt-28 space-y-5 lg:sticky lg:top-16 lg:max-h-[calc(100vh-5rem)] lg:overflow-auto">
          <WellUpload
            disabled={analyzingWell}
            onUploading={setUploadingWell}
            onUploaded={(result) => {
              trustRun.current++;
              setWellId(result.well_id);
              setWellInfo(result);
              setLatest(null);
              setTrust(null);
              setTrustError("");
              setBaseline(null);
              setLastSettings(null);
              setPetroSettings((s) => ({ ...s, include_ai: false, rt_curve: "RT", nphi_curve: null }));
            }}
          />
          <ProjectShelf batchSettings={petroSettings} busy={uploadingWell || analyzingWell} restore={restore}
            snapshot={latest && !changed ? { result: latest, info: wellInfo, settings: lastSettings, baseline } : null} />
        </aside>

        <div className="min-w-0 space-y-6">
          <section id="evaluation" className="scroll-mt-28">
            <h1 className="break-words text-2xl font-semibold">{wellInfo?.filename || "Formation evaluation"}</h1>
            {wellInfo && (
              <p className="mt-1 text-sm text-slate-300">
                {wellInfo.metadata?.well_name || "Unnamed well"} · {lengthLabel(wellInfo.metadata?.start_depth, wellInfo.metadata?.depth_unit)} to{" "}
                {lengthLabel(wellInfo.metadata?.end_depth, wellInfo.metadata?.depth_unit)} · Logs:{" "}
                {wellInfo.curves?.slice(1).map((c: any) => c.mnemonic).join(", ")}
              </p>
            )}
          {!wellInfo && <section id="demo" className="scroll-mt-24 mt-7 border-l-4 border-[#ad4822] bg-[#f6f4ed] p-6 text-[#193937]">
            <h2 className="text-xl font-semibold">Explore a synthetic well</h2>
            <p className="my-2 text-sm text-slate-700">Find two separate 3 m pay intervals. Then lower Max Sw to 0.50 and rerun to see what changes.</p>
            <button disabled={analyzingWell || uploadingWell} className="rounded-lg bg-[#15584e] px-4 py-2 font-semibold text-white disabled:opacity-50" onClick={demo}>
              {analyzingWell ? "Evaluating…" : "Run sample well"}
            </button>
            {demoError && <p role="alert">{demoError}</p>}
          </section>}
            {!wellInfo && <div className="mt-8 max-w-2xl space-y-4 leading-7 text-slate-300">
              <h2 className="text-xl font-semibold text-white">Working with your own logs</h2>
              <p>For one well, choose <b>Upload Well Log</b>. Check the depth units and curve names before you run the evaluation.</p>
              <p>For two to six wells, use <b>Bulk LAS import</b> under Projects &amp; wells. Select the saved evaluations and choose <b>Compare wells</b>.</p>
              <p className="border-t border-white/20 pt-4 text-sm">Only upload files you have permission to share with the analysis server. Saved evaluations stay in this browser.</p>
            </div>}
            {wellInfo && (
              <div className="mt-4 space-y-3">
                {needsCurve && <p className="text-sm text-amber-200">This file has no curve named RT. Choose the resistivity curve below, then run.</p>}
                <details key={wellId} open={needsCurve || undefined} className={drawer}>
                  <summary className="cursor-pointer text-sm font-medium">Advanced settings (Rw, cutoffs, curves)</summary>
                  <div className="mt-4">
                    <PetrophysicsSettings settings={petroSettings} setSettings={setPetroSettings}
                      curves={wellInfo.curves} analyzing={analyzingWell} />
                  </div>
                </details>
                <button onClick={handleWellAnalysis} disabled={analyzingWell || uploadingWell}
                  className="rounded-xl bg-teal-200 px-6 py-3 text-sm font-semibold text-teal-950 hover:bg-teal-100 disabled:opacity-50">
                  {analyzingWell ? "Analyzing well…" : "Run Formation Evaluation"}
                </button>
                {changed && (
                  <p role="status" className="text-sm text-amber-300">
                    Settings changed. Results and PDF still show the last successful evaluation.
                  </p>
                )}
              </div>
            )}
          </section>

          {summary && <>
            <ResultSummary result={latest} trust={trust} trustError={trustError} onDownloadPDF={handleDownloadPDF} />

            <div id="logs" className="scroll-mt-28">
              <WellLogViewer data={rows} trust={trust} excluded={summary.excluded ?? []} depthUnit={summary.depth_unit}
                baseline={baseline?.summary.source_sha256 === summary.source_sha256 ? baseline.rows : undefined} />
            </div>

            <IntervalTable result={latest} trust={trust} trustError={trustError} />
            {trust && <TrustPanel result={trust} />}

            <section id="advanced" className="scroll-mt-28 space-y-4">
              <h2 className="text-lg font-semibold">Advanced</h2>
              {wellId && (
                <details className={drawer}>
                  <summary className="cursor-pointer text-sm font-medium">How sure is the net pay?</summary>
                  <UncertaintyPanel key={wellId} wellId={wellId} settings={petroSettings} busy={analyzingWell} />
                </details>
              )}
              <details className={drawer}>
                <summary className="cursor-pointer text-sm font-medium">Compare two sets of settings</summary>
                <InterpretationLab a={baseline} save={setBaseline} dirty={Boolean(changed || analyzingWell || uploadingWell)}
                  b={{ summary, rows }} />
              </details>
              <Crossplots rows={rows} summary={summary} />
            </section>
          </>}
        </div>
      </div>
    </main>
  );
}
