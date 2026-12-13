// Frame-exact capture of each wallpaper (headless Chrome, CDP) -> frames/<key>/0000.jpg
// usage: node capture.mjs key1,key2  [seconds=7] [fps=20]
import { spawn } from "node:child_process";
import { writeFileSync, mkdirSync, rmSync } from "node:fs";
import path from "node:path";

const CH = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const keys = (process.argv[2] || "inferno").split(",");
const SECS = +(process.argv[3] || 7), FPS = +(process.argv[4] || 20);
const T0 = 3.0; // capture window start (after fade-in, particles settled)
const W = 1920, H = 1080;
const root = path.resolve(import.meta.dirname, "..");
const port = 9400 + Math.floor(Math.random() * 400);
const prof = path.join(process.env.TEMP, "nde-cap-" + port);
const chrome = spawn(CH, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--use-angle=swiftshader",
  "--enable-unsafe-swiftshader", "--hide-scrollbars", `--window-size=${W},${H}`, "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let ws;
for (let i = 0; i < 60 && !ws; i++) {
  try {
    const pg = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page");
    if (pg) ws = new WebSocket(pg.webSocketDebuggerUrl);
  } catch {}
  await sleep(200);
}
if (ws.readyState !== 1) await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pend = new Map();
ws.addEventListener("message", (m) => {
  const d = JSON.parse(m.data);
  if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); }
  if (d.method === "Runtime.exceptionThrown") console.log("  EXCEPTION:", d.params.exceptionDetails.exception?.description);
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });

for (const k of keys) {
  const out = path.join(import.meta.dirname, "frames", k);
  rmSync(out, { recursive: true, force: true }); mkdirSync(out, { recursive: true });
  await send("Page.navigate", { url: "file:///" + path.join(root, k, "index.html").replace(/\\/g, "/") + "?capture=1" + (process.env.NDE_Q ? "&" + process.env.NDE_Q : "") });
  for (let i = 0; i < 100 && !(await ev("!!window.__ndeRender")); i++) await sleep(100);
  await sleep(800); // marquee tile loads async
  // warm up particle sim
  for (let t = 1.0; t < T0; t += 1 / FPS) await ev(`__ndeRender(${t}, ${1 / FPS})`);
  console.log(k, "warm");
  const N = Math.round(SECS * FPS);
  const t1 = Date.now();
  for (let i = 0; i < N; i++) {
    await ev(`__ndeRender(${T0 + i / FPS}, ${1 / FPS})`);
    const r = await send("Page.captureScreenshot", { format: "jpeg", quality: 95 });
    writeFileSync(path.join(out, String(i).padStart(4, "0") + ".jpg"), Buffer.from(r.result.data, "base64"));
  }
  console.log(k, N, "frames in", ((Date.now() - t1) / 1000).toFixed(1) + "s");
}
ws.close(); chrome.kill();
process.exit(0);
