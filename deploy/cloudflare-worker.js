// A second web address for GeoMind, for networks that cannot reach Render.
// Paste into a Cloudflare Worker. It only ever forwards to the app below.
const APP = "https://geomind-energy.onrender.com";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const target = APP + url.pathname + url.search;
    let response;
    try {
      response = await fetch(new Request(target, request), { redirect: "manual" });
    } catch {
      return new Response("GeoMind is not answering. Wait a minute, then reload.", { status: 502 });
    }
    // Keep visitors on this address when the app sends them to another page.
    const next = response.headers.get("location");
    if (!next) return response;
    const to = new URL(next, target);
    if (to.hostname !== new URL(APP).hostname) return response;
    const moved = new Response(response.body, response);
    moved.headers.set("location", to.pathname + to.search + to.hash);
    return moved;
  },
};
