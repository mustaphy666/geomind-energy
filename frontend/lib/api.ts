export const API_URL = (process.env.NEXT_PUBLIC_API_URL?.trim() || "http://localhost:8000").replace(/\/+$/, "");


export async function uploadDocument(
  file: File
) {

  const formData = new FormData();

  formData.append("file", file);


  const response = await apiFetch(
    `${API_URL}/documents/upload`,
    {
      method: "POST",
      body: formData,
    }
  );


  if (!response.ok) {

    const error = await response.json();

    throw new Error(
      error.detail || "Upload failed"
    );

  }


  return response.json();
}
export async function chatWithDocument(
  question: string,
  documentId?: string
) {
  const response = await apiFetch(
    `${API_URL}/chat`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        question,
        document_id: documentId,
      }),
    }
  );

  if (!response.ok) {
    const error = await response.json();

    throw new Error(
      error.detail || "Chat request failed"
    );
  }

  return response.json();
}
export async function analyzeWell(
  wellId: string,
  settings: any
) {
  const response = await apiFetch(
    `${API_URL}/petrophysics/analyze/${wellId}`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify(settings),
    }
  );

  if (!response.ok) {

    const error =
      await response.json();

    if (Array.isArray(error.detail)) {
      const messages = error.detail.map((item: { loc: string[]; msg: string }) =>
        `${item.loc.slice(1).join(".")} — ${item.msg}`
      );
      throw new Error(messages.join("\n"));
    }
    throw new Error(error.detail || "Well analysis failed");
  }

  return response.json();
}
let key = "";
export function isPrivate() { return Boolean(key); }
export async function session(token = "") {
  const response = await fetch(API_URL+"/session", {
    headers: token ? {Authorization: "Bearer "+token} : {},
    cache:"no-store", redirect:"error"
  });
  if (response.status===401) return false;
  if (!response.ok) throw Error("Connection failed");
  const {account, feedback_form_id} = await response.json();
  if (token && !account) throw Error("Private mode unavailable");
  key = token;
  guest = account === "guest";
  feedbackId = guest && typeof feedback_form_id === "string" && /^[a-zA-Z0-9]{6,16}$/.test(feedback_form_id)
    ? feedback_form_id : "";
  return true;
}
export async function guestOpen() {
  const response = await fetch(API_URL + "/", { cache: "no-store" }).catch(() => null);
  return Boolean(response?.ok && (await response.json()).guest);
}
let guest = false;
let feedbackId = "";
export function feedbackFormId() { return feedbackId; }
export function isGuest() { return guest; }
async function send(url: string, init: RequestInit) {
  const headers = new Headers(init.headers);
  if (key) headers.set("Authorization","Bearer "+key);
  return fetch(url,{...init,headers,redirect:"error"});
}

// Small servers can restart and lose uploads. The page keeps this session's
// files, so it can send one again instead of failing with "not found".
const files = new Map<string, FormData>();
const replaced = new Map<string, Promise<string>>();
const problem = (status: number, detail: string) => Response.json({ detail }, { status });

async function upload(body: FormData) {
  const response = await send(API_URL + "/welllogs/upload", { method: "POST", body });
  if (!response.ok) throw new Error("Upload failed");
  return (await response.json()).well_id as string;
}

async function serverBack() {
  for (let i = 0; i < 15; i++) {
    await new Promise((done) => setTimeout(done, 5000));
    if ((await fetch(API_URL + "/", { cache: "no-store" }).catch(() => null))?.ok) return true;
  }
  return false;
}

export async function apiFetch(url: string, init: RequestInit = {}) {
  if (url === API_URL + "/welllogs/upload" && init.body instanceof FormData) {
    const response = await send(url, init);
    if (response.ok) files.set((await response.clone().json()).well_id, init.body);
    return response;
  }
  const well = url.match(/\/petrophysics\/(?:analyze|uncertainty|trust)\/([\w-]+)$/)?.[1];
  if (!well) return send(url, init);

  const current = async () => url.replace(well, (await replaced.get(well)) ?? well);
  let used = await current();
  let response = await send(used, init);
  if ([502, 503, 504].includes(response.status)) {
    if (!await serverBack()) return problem(503, "The server is not responding. Wait a minute, then try again.");
    used = await current();
    response = await send(used, init);
    if (!response.ok && response.status >= 500) return problem(503, "The server stopped during this step. Try again.");
  }
  if (response.status !== 404) return response;

  const file = files.get(well);
  if (!file) return problem(404, "The server no longer has this file. Upload the well again.");
  // Several requests may notice at once. Only the first one uploads.
  if (used === await current()) replaced.set(well, upload(file));
  try {
    return await send(await current(), init);
  } catch {
    replaced.delete(well);
    return problem(503, "The server lost this file and it could not be sent again. Upload the well again.");
  }
}

export async function runUncertainty(
  wellId: string,
  settings: Record<string, unknown>,
  draws = 300,
  seed = 42
) {
  const response = await apiFetch(
    `${API_URL}/petrophysics/uncertainty/${wellId}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...settings, include_ai: false, draws, seed }),
    }
  );

  if (!response.ok) {
    const error = await response.json();
    if (Array.isArray(error.detail)) {
      throw new Error(
        error.detail
          .map((item: { loc: string[]; msg: string }) => `${item.loc.slice(1).join(".")} — ${item.msg}`)
          .join("\n")
      );
    }
    throw new Error(error.detail || "Uncertainty analysis failed");
  }

  return response.json();
}

export async function runTrustCheck(wellId: string, settings: {
  rt_curve?: string | null; nphi_curve?: string | null; gr_curve?: string | null; rhob_curve?: string | null;
}) {
  const { rt_curve, nphi_curve, gr_curve, rhob_curve } = settings;
  const response = await apiFetch(`${API_URL}/petrophysics/trust/${wellId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rt_curve: rt_curve || null, nphi_curve: nphi_curve || null, gr_curve: gr_curve || null, rhob_curve: rhob_curve || null }),
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Trust check failed");
  }
  return body;
}
