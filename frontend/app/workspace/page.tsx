"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

import { API_URL, analyzeWell, apiFetch, guestOpen, isGuest, isPrivate, runTrustCheck, session } from "@/lib/api";
import { lengthLabel } from "@/lib/measurements";
import { curvePicks, PICKS, untouched } from "@/lib/curves";
import type { TrustResult } from "@/lib/trust";
import { reportPage } from "@/lib/report";
import GuestFeedback from "@/components/GuestFeedback";
import CurvePicker from "@/components/CurvePicker";
import Crossplots from "@/components/Crossplots";
import InterpretationLab from "@/components/InterpretationLab";
import IntervalTable from "@/components/IntervalTable";
import PetrophysicsSettings from "@/components/PetrophysicsSettings";
import ProjectShelf from "@/components/ProjectShelf";
import ResultSummary from "@/components/ResultSummary";
import TrustPanel from "@/components/TrustPanel";
import UncertaintyPanel, { type UncertaintyResult } from "@/components/UncertaintyPanel";
import WellLogViewer from "@/components/WellLogViewer";
import WellUpload from "@/components/WellUpload";

export default function Workspace() {
  const [state,set] = useState("Checking connection…");
  const [busy,wait] = useState(true);
  const [guest,setGuest] = useState(false);
  async function enter(token="") {
    wait(true);
    try {
      const open = await session(token);
      if (!open) setGuest(await guestOpen());
      set(open ? "" : token ? "Invalid access key" : "Welcome");
    }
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
      {busy && <p className="text-sm text-slate-300">The free server sleeps when nobody is using it. Waking up can take a minute.</p>}
      {!busy && guest && <div className="space-y-2 border-b border-white/10 pb-6">
        <button type="button" onClick={()=>void enter("guest")} className="w-full rounded-lg bg-teal-200 px-5 py-3 font-semibold text-teal-950">Try it as a guest</button>
        <p className="text-sm text-slate-300">No account needed. A real well is ready to run.</p>
      </div>}
      {!busy && <><label className="block">Access key
        <input name="key" type="password" autoComplete="off" className="mt-2 w-full border p-3"/>
      </label><button className="rounded-lg border border-teal-200 px-5 py-3 text-teal-200">Continue</button></>}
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
  const feedbackDialog = useRef<HTMLDialogElement>(null);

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
    gr_curve: null as string | null,
    rhob_curve: null as string | null,
    include_ai: false,
  });

  const [lastSettings, setLastSettings] = useState<typeof petroSettings | null>(null);
  const differs = (other: typeof petroSettings) => Boolean(lastSettings) && Object.entries(lastSettings!).some(
    ([key, value]) => key !== "include_ai" && value !== other[key as keyof typeof petroSettings]
  );
  const changed = differs(petroSettings);
  const [spread, setSpread] = useState<{ wellId: string; settings: typeof petroSettings; result: UncertaintyResult } | null>(null);
  // Only a spread run on this well with these settings belongs in the PDF.
  const spreadNow = spread && spread.wellId === wellId && !differs(spread.settings) ? spread.result : null;

  // Runs after every evaluation. A slow answer for an earlier well is ignored.
  async function checkTrust(id: string, settings: typeof petroSettings) {
    const run = ++trustRun.current;
    setTrust(null);
    setTrustError("");
    try {
      const value = await runTrustCheck(id, settings);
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

        body: JSON.stringify({ ...latest.report, page: reportPage(latest, trust, trustError, wellInfo, spreadNow) }),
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
  async function demo(name: string) {
    setDemoError("");
    setAnalyzingWell(true);
    try {
      const sample = await fetch("/" + name);
      if (!sample.ok) throw Error("Demo file unavailable");
      const body = new FormData();
      body.append("file", await sample.blob(), name);
      const response = await apiFetch(API_URL + "/welllogs/upload", {method:"POST",body});
      if (!response.ok) throw Error("Demo upload failed");
      const info = await response.json();
      const settings = {...petroSettings,...curvePicks(info),include_ai:false};
      const result = await analyzeWell(info.well_id,settings);
      restore({info: {...info, demoKind: name === "North_Sea_17_11-1.las" ? "North Sea demo" : "Synthetic demo"}, result,settings,baseline:null});
    } catch {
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
  const matches = wellInfo?.matches;
  const needsCurve = Boolean(matches) && PICKS.some(([role, key]) => matches[role].required &&
    !matches[role].options.some((o: any) => o.curve === petroSettings[key]));
  const starting = untouched(petroSettings);
  const drawer = "rounded-2xl border border-white/10 bg-white/5 px-5 py-4";

  return (
    <main className="workbench min-h-screen bg-[#152529] text-white">
      <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0f1d21] px-5 py-3">
        <Link href="/" className="font-semibold text-teal-200">GeoMind Energy</Link>
        <nav className="flex flex-wrap gap-5 text-sm text-slate-200">
          <a href="#projects">Wells</a>
          {summary && <><a href="#summary">Summary</a><a href="#logs">Logs</a><a href="#intervals">Intervals</a><a href="#advanced">Advanced</a></>}
          {isGuest() && <GuestFeedback dialog={feedbackDialog} key={wellId ?? "start"} initialSource={wellInfo?.demoKind ?? (wellInfo ? "Own LAS upload" : "No result yet")} />}
          {isPrivate() && <button onClick={() => window.location.reload()}>Sign out</button>}
        </nav>
      </header>

      <div className="mx-auto grid items-start gap-5 px-4 py-5 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside id="projects" className="order-2 scroll-mt-28 lg:order-none space-y-5 lg:sticky lg:top-16 lg:max-h-[calc(100vh-5rem)] lg:overflow-auto">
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
              setPetroSettings((s) => ({ ...s, include_ai: false, ...curvePicks(result) }));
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
            <h2 className="text-xl font-semibold">Try a real North Sea well</h2>
            <p className="my-2 text-sm text-slate-700">Well 17/11-1 runs into salt, which simple cutoffs mistake for pay. See what GeoMind trusts and what it doesn&apos;t.</p>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
              <button disabled={analyzingWell || uploadingWell} className="rounded-lg bg-[#15584e] px-4 py-2 font-semibold text-white disabled:opacity-50" onClick={() => demo("North_Sea_17_11-1.las")}>
                Run real well
              </button>
              <button disabled={analyzingWell || uploadingWell} className="text-sm underline underline-offset-4 disabled:opacity-50" onClick={() => demo("Demo01_m.las")}>
                Run sample well
              </button>
            </div>
            {analyzingWell && <p role="status" className="mt-3 text-sm">Evaluating. This can take up to a minute on the free server.</p>}
            <p className="mt-3 text-xs text-slate-600">The sample well is small and synthetic. The real well contains FORCE 2020 data under NLOD 2.0.</p>
            {demoError && <p role="alert">{demoError}</p>}
          </section>}
            {!wellInfo && <div className="mt-8 max-w-2xl space-y-4 leading-7 text-slate-300">
              <h2 className="text-xl font-semibold text-white">Working with your own logs</h2>
              <p>For one well, choose <b>Upload Well Log</b>. Check the depth units and curve names before you run the evaluation.</p>
              <p>For two to six wells, use <b>Bulk LAS import</b> under Projects &amp; wells. Select the saved evaluations and choose <b>Compare wells</b>.</p>
              {isGuest() && <p className="border-l-2 border-amber-300 pl-4 text-amber-100">You are a guest. Files you upload go to a shared demo server, so don&apos;t upload confidential logs.</p>}
              <p className="border-t border-white/20 pt-4 text-sm">Only upload files you have permission to share with the analysis server. Saved evaluations stay in this browser.</p>
            </div>}
            {wellInfo && (
              <div className="mt-4 space-y-3">
                {matches && <CurvePicker key={wellId} matches={matches} settings={petroSettings} setSettings={setPetroSettings} disabled={analyzingWell} />}
                <details key={`${wellId}-settings`} className={drawer}>
                  <summary className="cursor-pointer text-sm font-medium">Advanced settings (Rw, cutoffs, models)</summary>
                  <div className="mt-4">
                    <PetrophysicsSettings settings={petroSettings} setSettings={setPetroSettings}
                      analyzing={analyzingWell} />
                  </div>
                </details>
                {!latest && starting.length > 0 && (
                  <p className="border-l-2 border-amber-300/60 pl-4 text-sm text-amber-100">
                    GeoMind will start with general values, not values measured in this well: {starting.join(", ")}. If you know better ones, change them in Advanced settings.
                  </p>
                )}
                <button onClick={handleWellAnalysis} disabled={analyzingWell || uploadingWell || needsCurve}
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

            {isGuest() && <p className="border-l-2 border-teal-300 pl-3 text-sm text-teal-100">
              Which result would you double-check?{" "}
              <button type="button" aria-haspopup="dialog" className="font-semibold underline underline-offset-4"
                onClick={() => feedbackDialog.current?.showModal()}>Share feedback</button>
            </p>}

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
                  <UncertaintyPanel key={wellId} wellId={wellId} settings={petroSettings} busy={analyzingWell}
                    onResult={(result) => wellId && setSpread({ wellId, settings: petroSettings, result })} />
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
