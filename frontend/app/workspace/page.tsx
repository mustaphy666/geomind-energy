"use client";

import { session, isPrivate } from "@/lib/api";
import { useEffect, useRef, useState } from "react";

import {
  FileText,
  Upload,
  Send,
  Plus,
  Sparkles,
  Download
} from "lucide-react";
import { lengthLabel } from "@/lib/measurements";
import InterpretationLab from "@/components/InterpretationLab";
import Link from "next/link";
import ProjectShelf from "@/components/ProjectShelf";
import Crossplots from "@/components/Crossplots";
import WellLogViewer from "@/components/WellLogViewer";
import WellUpload from "@/components/WellUpload";
import {
  uploadDocument,
  chatWithDocument,
  API_URL, apiFetch, analyzeWell,      
} from "@/lib/api";
import PetrophysicsSettings from "@/components/PetrophysicsSettings";
import FormationInterpretation from "@/components/FormationInterpretation";
import PayIntervalTable from "@/components/PayIntervalTable";
import ReservoirIntervalTable
  from "@/components/ReservoirIntervalTable";
import ZoneTable from "@/components/ZoneTable";
import ReservoirQuality from "@/components/ReservoirQuality";
import UncertaintyPanel from "@/components/UncertaintyPanel";
import TrustPanel from "@/components/TrustPanel";
import DataQualityCard
  from "@/components/DataQualityCard";

import FormationReport
  from "@/components/FormationReport";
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
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<any[]>([]);
  const [asking, setAsking] = useState(false);
  const [selectedDocument, setSelectedDocument] =
    useState<any | null>(null);
  const [zones, setZones] =
  useState<any[]>([]);
  const [documents, setDocuments] = useState<any[]>([]);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [wellData, setWellData] = useState<any[]>([]);

  const [analyzingWell, setAnalyzingWell] =
    useState(false);
  const [wellId, setWellId] = useState<string | null>(
   null
   );
  const [wellInfo, setWellInfo] = useState<any | null>(
  null
);
  const [reservoirQuality, setReservoirQuality] =
  useState<any[]>([]);
  const [dataQuality, setDataQuality] =
  useState<any | null>(null);
  const [report, setReport] =
  useState<any | null>(null);
  const [reservoirIntervals, setReservoirIntervals] =
  useState<any[]>([]);
  const [formationSummary, setFormationSummary] =
  useState<any | null>(null);
  const [payIntervals, setPayIntervals] =
  useState<any[]>([]);
  const [aiInterpretation, setAiInterpretation] =
  useState("");
  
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

  const [baseline, setBaseline] = useState<any>(null);
  const [lastSettings, setLastSettings] = useState<typeof petroSettings | null>(null);
  const [uploadingWell, setUploadingWell] = useState(false);
  const changed = lastSettings && Object.entries(lastSettings).some(
    ([key, value]) => key !== "include_ai" && value !== petroSettings[key as keyof typeof petroSettings]
  );

async function handleUpload(
  event: React.ChangeEvent<HTMLInputElement>
) {

  const file = event.target.files?.[0];

  if (!file) return;


  if (file.type !== "application/pdf") {

    alert("Please upload a PDF file.");

    return;
  }


  try {

    setUploading(true);


    const result = await uploadDocument(file);


    setDocuments((previous) => [
      ...previous,
      result,
    ]);


  } catch (error) {

    console.error(error);

    alert("Something went wrong while uploading.");


  } finally {

    setUploading(false);

  }
}
async function handleAsk() {
  if (!question.trim()) return;

  if (!selectedDocument) {
    alert("Please upload and select a document first.");
    return;
  }

  try {
    setAsking(true);
    setAnswer("");
    setSources([]);

    const result = await chatWithDocument(
      question,
      selectedDocument.document_id
    );

    setAnswer(result.answer);
    setSources(result.sources || []);

  } catch (error) {
    console.error(error);

    setAnswer(
      "Sorry, I couldn't process that question."
    );

  } finally {
    setAsking(false);
  }
}
async function handleWellAnalysis() {
  if (!wellId || uploadingWell || analyzingWell) return;
  setAnalyzingWell(true);
  try {
    const result = await analyzeWell(wellId, petroSettings);
    applyResult(result, petroSettings);
  } catch (error) {
    alert(error instanceof Error ? error.message : "Well analysis failed");
  } finally {
    setAnalyzingWell(false);
    // Every external interpretation needs a fresh opt-in.
    setPetroSettings((s) => ({ ...s, include_ai: false }));
  }
}

const handleDownloadPDF = async () => {

  if (!report) {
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

        body: JSON.stringify(report),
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

    console.error(
      "PDF generation failed:",
      error
    );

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
  const [latest, setLatest] = useState<any>(null);
  function applyResult(result: any, settings: typeof petroSettings) {
    setLatest(result);
    setLastSettings({...settings, include_ai:false});
    setFormationSummary(result.summary);
    setZones(result.zones || []);
    setReservoirIntervals(result.reservoir_intervals || []);
    setReservoirQuality(result.reservoir_quality || []);
    setDataQuality(result.data_quality || null);
    setReport(result.report || null);
    setPayIntervals(result.pay_intervals?.pay || []);
    setAiInterpretation(result.interpretation);
    setWellData(result.data);
  }
  function restore(value:any) {
    setWellInfo(value.info);
    setWellId(value.info.well_id);
    setPetroSettings({...value.settings, include_ai:false});
    setBaseline(value.baseline);
    applyResult(value.result,value.settings);
  }
  return (
    <main className="workbench min-h-screen bg-[#152529] text-white">
      <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#0f1d21] px-5 py-3">
        <Link href="/" className="font-semibold text-teal-200">GeoMind Energy</Link>
        <nav className="flex flex-wrap gap-5 text-sm text-slate-200">
          <a href="#projects">Wells</a><a href="#evaluation">Evaluation</a>
          {formationSummary && <><a href="#lab">Interpretation Lab</a><a href="#logs">Well logs</a><a href="#report">Report</a></>}
        {isPrivate() && <button onClick={()=>window.location.reload()}>Sign out</button>}</nav>
      </header>
      <div className="mx-auto grid items-start gap-5 px-4 py-5 lg:grid-cols-[275px_minmax(0,1fr)]">
        <aside id="projects" className="scroll-mt-28 space-y-5 lg:sticky lg:top-16 lg:max-h-[calc(100vh-5rem)] lg:overflow-auto">

              <WellUpload
                disabled={analyzingWell}
                onUploading={setUploadingWell}
                onUploaded={(result) => {



                    setWellId(
                    result.well_id
                    );
                    setWellInfo(result);
                    setLatest(null);
                    setPetroSettings((s) => ({
                      ...s, include_ai: false, rt_curve: "RT", nphi_curve: null,
                    }));
                    setBaseline(null);
                    setLastSettings(null);
                    setFormationSummary(null);
                    setWellData([]);
                    setPayIntervals([]);
                    setReservoirIntervals([]);
                    setReservoirQuality([]);
                    setZones([]);
                    setReport(null);
                    setDataQuality(null);
                    setAiInterpretation("");

                }}
              />

          <ProjectShelf batchSettings={petroSettings} busy={uploadingWell || analyzingWell} restore={restore}
            snapshot={latest && !changed ? {result:latest, info:wellInfo, settings:lastSettings, baseline} : null}/>
        </aside>
        <div className="min-w-0 space-y-6">
          <section id="evaluation" className="scroll-mt-28">
            <p className="text-xs uppercase tracking-widest text-teal-300">{wellInfo ? "Measured depth · Active log" : "Well logs"}</p>
            <h1 className="mt-1 break-words text-2xl font-semibold">{wellInfo?.filename || "Formation evaluation"}</h1>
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
  <div className="mt-4 rounded-xl border border-white/10 bg-white/5 p-4">

    <div className="flex items-center gap-3 mb-4">

      <FileText size={18} />

      <div>
        <p className="text-sm font-medium">
          Well details
        </p>

        <p className="text-xs text-gray-500">
          Well uploaded successfully
        </p>
      </div>

    </div>


    <div className="grid grid-cols-2 gap-3 text-xs">

      <div>
        <p className="text-gray-500">
          Well
        </p>

        <p>
          {wellInfo.metadata?.well_name || "Unknown"}
        </p>
      </div>


      <div>
        <p className="text-gray-500">
          Curves
        </p>

        <p>
          {wellInfo.metadata?.curve_count || 0}
        </p>
      </div>


      <div>
        <p className="text-gray-500">
          Start Depth
        </p>

        <p>
          {lengthLabel(wellInfo.metadata?.start_depth, wellInfo.metadata?.depth_unit)}
        </p>
      </div>


      <div>
        <p className="text-gray-500">
          End Depth
        </p>

        <p>
          {lengthLabel(wellInfo.metadata?.end_depth, wellInfo.metadata?.depth_unit)}
        </p>
      </div>

    </div>


    <div className="mt-4">

      <p className="text-xs text-gray-500 mb-2">
        Available Curves
      </p>

      <div className="flex flex-wrap gap-2">

        {wellInfo.curves?.map(
                (curve: any) => (

                    <span
                    key={curve.mnemonic}
                    className="
                        rounded-lg
                        border
                        border-white/10
                        bg-white/5
                        px-2
                        py-1
                        text-xs
                    "
                    >
                    {curve.mnemonic}
                    </span>

                )
                )}

            </div>

            </div>

        </div>
        )}
                {wellInfo && (
  <div className="mt-6">

    <PetrophysicsSettings
      settings={petroSettings}
      setSettings={setPetroSettings}
      curves={wellInfo.curves}
      analyzing={analyzingWell}
    />

  </div>
)}
              {wellInfo && (
                <button
                    onClick={handleWellAnalysis}
                    disabled={analyzingWell || uploadingWell}
                    className="
                    mt-4
                    w-full
                    rounded-xl
                    bg-white
                    px-4
                    py-3
                    text-sm
                    font-medium
                    text-black
                    transition
                    hover:bg-gray-200
                    disabled:opacity-50
                    "
                >
                    {analyzingWell
                    ? "Analyzing Well..."
                    : "Run Formation Evaluation"}
                </button>
                )}
                {changed && (
                  <p role="status" className="mt-4 text-sm text-amber-300">
                    Settings changed. Results and PDF still show the last successful evaluation.
                  </p>
                )}
                 {formationSummary && (
  <FormationInterpretation
    summary={formationSummary}
    interpretation={aiInterpretation}
  />
)}

          </section>
          <div id="lab" className="scroll-mt-28">
                {formationSummary && (
                  <InterpretationLab a={baseline} save={setBaseline} dirty={Boolean(changed || analyzingWell || uploadingWell)}
                    b={{summary: formationSummary, rows: wellData}} />
                )}

          </div>
          {formationSummary && <Crossplots rows={wellData} summary={formationSummary}/>}
          <div id="logs" className="scroll-mt-28">
                {wellData.length > 0 && (
                <div className="mt-8">
                    <WellLogViewer
                    data={wellData}
                    baseline={baseline?.summary.source_sha256 === formationSummary.source_sha256 ? baseline.rows : undefined}
                    depthUnit={formationSummary.depth_unit}
                    />
                </div>
                )}

          </div>
                {dataQuality && (
  <DataQualityCard
    report={dataQuality}
  />
)}
                {zones.length > 0 && (
  <ZoneTable
    zones={zones}
  />
)}
                {reservoirIntervals.length > 0 && (
  <ReservoirIntervalTable
    intervals={Array.isArray(reservoirIntervals) ? reservoirIntervals : []}
  />
)}
                {reservoirQuality.length > 0 && (
  <ReservoirQuality
    intervals={reservoirQuality}
  />
)}
                {wellData.length > 0 && (
  <PayIntervalTable
    intervals={Array.isArray(payIntervals) ? payIntervals : []}
  />
)}
                {wellData.length > 0 && wellId && (
  <UncertaintyPanel wellId={wellId} settings={petroSettings} busy={analyzingWell}/>
)}
                {wellData.length > 0 && wellId && (
  <TrustPanel key={wellId} wellId={wellId} rtCurve={petroSettings.rt_curve} nphiCurve={petroSettings.nphi_curve}/>
)}

          <div id="report" className="scroll-mt-28">
                {report && (
  <FormationReport
    report={report}
    onDownloadPDF={handleDownloadPDF}
  />
)}

          </div>
          {!isPrivate() && <details className="border-t border-white/10 pt-4">
            <summary className="cursor-pointer text-slate-300">Document assistant · Optional services</summary>
            <div className="flex flex-wrap">
      {/* Sidebar */}
      <aside className="w-72 border-r border-white/10 p-5 flex flex-col">

        {/* Logo */}
        <div className="flex items-center gap-3 mb-10">
          <div className="h-9 w-9 rounded-xl bg-white text-black flex items-center justify-center">
            <Sparkles size={18} />
          </div>

          <div>
            <h1 className="font-semibold">
              GeoMind
            </h1>

            <p className="text-xs text-gray-500">
              AI for Geoscience
            </p>
          </div>
        </div>


        {/* Upload */}
        
        <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="
                flex items-center justify-center gap-2
                rounded-xl
                bg-white
                text-black
                px-4
                py-3
                text-sm
                font-medium
                hover:bg-gray-200
                transition
                disabled:opacity-50
            "
            >
            <Upload size={17} />

            {uploading
                ? "Processing..."
                : "Upload Document"}
            </button>
            

            <input
            ref={fileInputRef}
            type="file"
            accept=".pdf"
            onChange={handleUpload}
            className="hidden"
            />



        {/* Documents */}
        <div className="mt-8">

          <p className="text-xs uppercase tracking-wider text-gray-500 mb-3">
            Documents
          </p>

         {documents.length === 0 ? (

  <div className="text-sm text-gray-600 text-center py-10">
    No documents yet
  </div>

) : (

  <div className="space-y-2">

    {documents.map((document) => (

      <div
        key={document.document_id}
        onClick={() => setSelectedDocument(document)}
        className={`
            flex
            items-center
            gap-3
            rounded-xl
            p-3
            cursor-pointer
            transition
            ${
            selectedDocument?.document_id === document.document_id
                ? "bg-white/10"
                : "hover:bg-white/5"
            }
        `}
        >

        <FileText
          size={18}
          className="text-gray-400"
        />

        <div className="min-w-0">

          <p className="text-sm truncate">
            {document.filename}
          </p>

          <p className="text-xs text-gray-600">
            {document.chunks} chunks
          </p>

        </div>

      </div>

    ))}

  </div>

)}

        </div>

      </aside>


      {/* Main workspace */}
      <section className="flex-1 flex flex-col">

        {/* Header */}
        <header className="h-16 border-b border-white/10 flex items-center px-8">

          <div>
            <h2 className="font-medium">
              Geological Intelligence
            </h2>

            <p className="text-xs text-gray-500">
              Analyze your geological data with AI
            </p>
          </div>

        </header>


        {/* Chat area */}
        <div className="flex-1 flex flex-col items-center justify-center px-6">

          <div className="max-w-2xl w-full text-center">

            <div className="mx-auto mb-6 h-16 w-16 rounded-2xl border border-white/10 flex items-center justify-center">

              <Sparkles size={28} />

            </div>


            <h2 className="text-3xl font-semibold mb-3">
              Welcome to GeoMind
            </h2>
            {answer && (
                <div className="mb-8 text-left">

                    <div className="rounded-2xl border border-white/10 bg-white/5 p-6">

                    <div className="flex items-center gap-2 mb-4">
                        <Sparkles size={17} />

                        <span className="text-sm font-medium">
                        GeoMind
                        </span>
                    </div>

                    <p className="text-gray-300 leading-7 whitespace-pre-wrap">
                        {answer}
                    </p>

                    </div>


                    {sources.length > 0 && (
                    <div className="mt-4">

                        <p className="text-xs uppercase tracking-wider text-gray-500 mb-2">
                        Sources
                        </p>

                        <div className="space-y-2">

                        {sources.map((source, index) => (
                            <div
                            key={index}
                            className="text-xs text-gray-500"
                            >
                            📄 {source.filename}
                            {" · "}
                            relevance: {source.score.toFixed(2)}
                            </div>
                        ))}

                        </div>

                    </div>
                    )}

                </div>
                )}


            <p className="text-gray-500 mb-10">
              Upload a geological document and ask questions
              about its contents.
            </p>


            {/* Input */}
            <div className="relative">

              <input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => {
                    if (e.key === "Enter") {
                    handleAsk();
                    }
                }}
                placeholder={
                    selectedDocument
                    ? `Ask about ${selectedDocument.filename}...`
                    : "Upload a document first..."
                }
                disabled={!selectedDocument || asking}
                className="
                  w-full
                  rounded-2xl
                  border
                  border-white/10
                  bg-white/5
                  px-5
                  py-4
                  pr-14
                  outline-none
                  focus:border-white/30
                  transition
                  disabled:opacity-50
                "
              />

              <button
                onClick={handleAsk}
                disabled={!question.trim() || !selectedDocument || asking}
                className="
                  absolute
                  right-2
                  top-2
                  h-10
                  w-10
                  rounded-xl
                  bg-white
                  text-black
                  flex
                  items-center
                  justify-center
                  hover:bg-gray-200
                  transition
                "
              >
                <Send size={17} />
              </button>
            </div>

          </div>

        </div>

      </section>

            </div>
          </details>}
        </div>
      </div>
    </main>
  );
}
