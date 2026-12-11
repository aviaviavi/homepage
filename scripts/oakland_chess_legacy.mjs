// Cloudflare route: artifacts.celorga.io/p/-tgH-igwvwSHibK6kdH_iSewIYGNt2Et/*
// This compatibility Worker is separate from the Pages build. No bindings required.
const prefix = "/p/-tgH-igwvwSHibK6kdH_iSewIYGNt2Et/";
const calendar = "https://avi.press/oakland-chess";

export default {
  async fetch(request) {
    const { pathname, hostname } = new URL(request.url);
    if (hostname !== "artifacts.celorga.io" || !pathname.startsWith(prefix)) {
      return new Response(null, { status: 404 });
    }
    if (!["GET", "HEAD"].includes(request.method)) {
      return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    const name = pathname.slice(prefix.length);
    if (name === "" || name === "index.html") {
      return Response.redirect(calendar, 301);
    }
    if (name !== "oakland-chess.ics") return new Response(null, { status: 404 });

    // Calendar clients may not follow redirects. Return the public feed directly.
    const feed = await fetch(calendar + ".ics", { method: request.method, redirect: "manual" });
    if (!feed.ok || !feed.headers.get("content-type")?.startsWith("text/calendar")) {
      return new Response(null, { status: 502 });
    }
    return new Response(feed.body, {
      headers: {
        "Content-Type": "text/calendar; charset=utf-8",
        "Cache-Control": "public, max-age=300",
        "X-Content-Type-Options": "nosniff",
      },
    });
  },
};
