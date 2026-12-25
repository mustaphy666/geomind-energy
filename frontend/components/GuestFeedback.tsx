"use client";

import { useState, type FormEvent, type RefObject } from "react";
import { MessageSquareText, X } from "lucide-react";
import { feedbackFormId } from "@/lib/api";

const roles = ["Prefer not to say", "Petrophysicist", "Geologist", "Geophysicist", "Reservoir engineer", "Student", "Other"];
const sources = ["North Sea demo", "Synthetic demo", "Own LAS upload", "No result yet"];
const control = "mt-1.5 w-full rounded-lg border border-white/20 bg-[#112226] p-2.5 text-base text-white focus-visible:outline-2 focus-visible:outline-teal-200";
const secondary = "rounded-lg border border-white/25 px-4 py-2.5 text-sm font-semibold hover:bg-white/10";
const primary = "rounded-lg bg-teal-200 px-4 py-2.5 text-sm font-semibold text-teal-950 hover:bg-teal-100 disabled:opacity-60";

export default function GuestFeedback({ initialSource, dialog }: {
  initialSource: string; dialog: RefObject<HTMLDialogElement | null>;
}) {
  const [role, setRole] = useState(roles[0]);
  const [source, setSource] = useState(initialSource);
  const [rating, setRating] = useState("");
  const [message, setMessage] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent" | "failed" | "empty" | "copied" | "manual">("idle");
  const formId = feedbackFormId();
  const waiting = state === "sending";
  const note = message.trim();
  const text = ["GeoMind guest feedback", source, role, rating ? "Usefulness " + rating + "/5" : "", note].filter(Boolean).join("\n");
  function check() {
    if (rating || note) return true;
    setState("empty");
    return false;
  }
  async function copy() {
    if (!check()) return;
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("manual");
    }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (waiting || !check()) return;
    if (!formId) return copy();
    setState("sending");
    const abort = new AbortController();
    const timer = window.setTimeout(() => abort.abort(), 15000);
    try {
      // Keep third-party requests separate from apiFetch, which attaches the access key.
      // Only the four visible answers may leave the page.
      const body = new FormData();
      body.set("role", role);
      body.set("example", source);
      body.set("usefulness", rating || "Unrated");
      body.set("message", note);
      const response = await fetch("https://formspree.io/f/" + formId, {
        method: "POST", headers: { Accept: "application/json" }, body,
        credentials: "omit", redirect: "error", referrerPolicy: "origin", signal: abort.signal,
      });
      if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) throw Error();
      const result = await response.json();
      if (result.ok === false || result.error || result.errors?.length) throw Error();
      setState("sent");
    } catch {
      setState("failed");
    } finally {
      window.clearTimeout(timer);
    }
  }

  return <>
    <button type="button" onClick={() => dialog.current?.showModal()} aria-haspopup="dialog"
      className="flex items-center gap-1.5 text-teal-200 hover:underline">
      <MessageSquareText size={16} aria-hidden="true" /> Feedback
    </button>
    <dialog ref={dialog} aria-labelledby="guest-feedback-heading" className="fixed inset-0 m-auto max-h-[90dvh] w-[min(92vw,29rem)] overflow-y-auto overscroll-contain rounded-2xl border border-white/15 bg-[#1b3236] p-5 text-left text-white shadow-2xl backdrop:bg-black/70">
      <div className="flex items-start justify-between gap-3">
        <h2 id="guest-feedback-heading" className="text-xl font-semibold">Your GeoMind feedback</h2>
        <button type="button" aria-label="Close feedback" onClick={() => dialog.current?.close()} className="p-1 text-slate-200"><X size={19} aria-hidden="true" /></button>
      </div>
      {state === "sent" ? <div className="mt-4 space-y-4">
        <p role="status" className="text-teal-200">Thank you. Your feedback was sent.</p>
        <button type="button" className={primary} onClick={() => dialog.current?.close()}>Done</button>
      </div> : <form onSubmit={submit} onChange={() => setState("idle")} className="mt-4 space-y-4">
        <fieldset disabled={waiting} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block">Your role
              <select className={control} value={role} onChange={e => setRole(e.target.value)}>
                {roles.map(r => <option key={r}>{r}</option>)}
              </select>
            </label>
            <label className="block">What did you try?
              <select className={control} value={source} onChange={e => setSource(e.target.value)}>
                {sources.map(s => <option key={s}>{s}</option>)}
              </select>
            </label>
          </div>
          <fieldset>
            <legend>How useful was the evaluation?</legend>
            <div className="mt-2 grid grid-cols-5 gap-2">
              {["1","2","3","4","5"].map(v => <label className="cursor-pointer" key={v}>
                <input type="radio" className="peer sr-only" name="rating" value={v} checked={rating===v} onChange={() => setRating(v)} />
                <span className="block rounded-lg border border-white/20 py-2.5 text-center text-base peer-checked:bg-teal-200 peer-checked:font-bold peer-checked:text-teal-950 peer-focus-visible:outline-2 peer-focus-visible:outline-amber-300">{v}</span>
              </label>)}
            </div>
            <div className="mt-1 flex justify-between text-xs text-slate-300"><span>Not useful</span><span>Very useful</span></div>
          </fieldset>
          <label className="block">What would you question or change?
            <textarea value={message} onChange={e => setMessage(e.target.value)} maxLength={600} rows={3}
              className={control} placeholder="A result you would double-check, or where you got stuck" />
          </label>
          <p className="text-xs leading-5 text-slate-300">
            Give a rating, leave a comment or both. Please omit names, well data and confidential details.
            {formId ? " Send feedback shares these answers with the developer through Formspree. No well file is attached." : " Copy your answers and paste them into a LinkedIn message to the developer. Nothing is sent automatically."}
          </p>
          <div className="flex flex-wrap gap-2">
            {formId && <button type="submit" className={primary}>{waiting ? "Sending…" : "Send feedback"}</button>}
            <button type="button" className={formId ? secondary : primary} onClick={copy}>Copy for LinkedIn</button>
          </div>
        </fieldset>
        {state==="failed" && <p role="alert" className="text-amber-200">Delivery was not confirmed. Your answers are here to retry or copy.</p>}
        {state==="empty" && <p role="alert" className="text-amber-200">Choose a rating or write a comment first.</p>}
        {state==="copied" && <p role="status" className="text-teal-200">Copied. Paste it into a LinkedIn message to the developer.</p>}
        {state==="manual" && <label className="block">Select and copy this text for LinkedIn
          <textarea className={control} readOnly rows={5} value={text} onFocus={e=>e.target.select()} />
        </label>}
      </form>}
    </dialog>
  </>;
}
