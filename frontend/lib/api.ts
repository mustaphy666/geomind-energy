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
  const {account} = await response.json();
  if (token && !account) throw Error("Private mode unavailable");
  key = token;
  return true;
}
export async function apiFetch(url:string, init:RequestInit={}) {
  const headers = new Headers(init.headers);
  if (key) headers.set("Authorization","Bearer "+key);
  return fetch(url,{...init,headers,redirect:"error"});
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

export async function runTrustCheck(wellId: string, rt_curve?: string, nphi_curve?: string | null) {
  const response = await apiFetch(`${API_URL}/petrophysics/trust/${wellId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rt_curve: rt_curve || null, nphi_curve: nphi_curve || null }),
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Trust check failed");
  }
  return body;
}
