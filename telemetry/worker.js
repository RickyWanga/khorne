// Counts how often khorne was installed. What it takes in is in README.md; anything else is refused.
const ID = /^[0-9a-f]{32}$/, VERSION = /^\d{1,3}\.\d{1,3}(\.\d{1,3})?$/;

export default {
    async fetch(request, env, ctx) {
        if (new URL(request.url).pathname !== "/ping") return new Response("Not found\n", { status: 404 });
        if (request.method !== "POST") return new Response("Only POST\n", { status: 405, headers: { allow: "POST" } });
        const from = request.headers.get("cf-connecting-ip") ?? "unknown";
        if (env.LIMIT && !(await env.LIMIT.limit({ key: from })).success) return new Response("Slowly\n", { status: 429 });
        const text = await request.text();
        let ping = null;
        try { if (text.length <= 300) ping = JSON.parse(text); } catch {}
        if (!ping || !ID.test(ping.id) || !VERSION.test(ping.version) || ping.os !== "linux") return new Response("Not a ping\n", { status: 400 });
        const { meta } = await env.DB.prepare(
            "INSERT OR IGNORE INTO pings (id, version, os, day, new) SELECT ?1, ?2, ?3, date('now'), NOT EXISTS (SELECT 1 FROM pings WHERE id = ?1)",
        ).bind(ping.id, ping.version, ping.os).run();
        if (meta.changes > 0 && env.UMAMI_URL && env.UMAMI_WEBSITE) ctx.waitUntil(tell(env, ping));
        return new Response(null, { status: 204 });
    },

    // After a year the number goes and only the count stays.
    async scheduled(_event, env) {
        await env.DB.prepare("UPDATE pings SET id = 'old-' || rowid WHERE id NOT LIKE 'old-%' AND id NOT IN (SELECT id FROM pings WHERE day >= date('now', '-1 year'))").run();
    },
};

// Umami only gets to know that it happened, with which version: neither the number nor an address.
async function tell(env, ping) {
    await fetch(`${env.UMAMI_URL}/api/send`, {
        method: "POST",
        headers: { "content-type": "application/json", "user-agent": "Mozilla/5.0 (X11; Linux x86_64) khorne-ping" },
        body: JSON.stringify({ type: "event", payload: { website: env.UMAMI_WEBSITE, hostname: "khorne", url: `/ping/${ping.version}`, name: "ping", data: { version: ping.version } } }),
    }).catch(() => {});
}
