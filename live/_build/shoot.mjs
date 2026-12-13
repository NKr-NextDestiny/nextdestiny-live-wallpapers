// Local verification: launch headless Chrome, open each wallpaper, capture console + screenshots at several times.
// usage: node shoot.mjs key1,key2 [times=2500,6000] [w=1600] [h=900]
import { spawn } from "node:child_process";
import { writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";

const CH = "C:/Program Files/Google/Chrome/Application/chrome.exe";
const keys = (process.argv[2] || "inferno").split(",");
const times = (process.argv[3] || "2500,6000").split(",").map(Number);
const W = +(process.argv[4] || 1600), H = +(process.argv[5] || 900);
const root = path.resolve(import.meta.dirname, "..");
const out = path.join(import.meta.dirname, "shots");
mkdirSync(out, { recursive: true });
const port = 9333 + Math.floor(Math.random() * 500);
const prof = path.join(process.env.TEMP, "nde-chrome-" + port);
const chrome = spawn(CH, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--use-angle=swiftshader",
  "--enable-unsafe-swiftshader", "--hide-scrollbars", `--window-size=${W},${H}`, "--allow-file-access-from-files", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let ws;
for (let i = 0; i < 50; i++) {
  try {
    const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
    const pg = list.find((t) => t.type === "page");
    if (pg) { ws = new WebSocket(pg.webSocketDebuggerUrl); break; }
  } catch {}
  await sleep(200);
}
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pend = new Map();
ws.addEventListener("message", (m) => {
  const d = JSON.parse(m.data);
  if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); }
  if (d.method === "Runtime.consoleAPICalled") console.log("  console." + d.params.type + ":", d.params.args.map((a) => a.value ?? a.description).join(" "));
  if (d.method === "Runtime.exceptionThrown") console.log("  EXCEPTION:", d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send("Runtime.enable");
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });

for (const k of keys) {
  console.log(k);
  const [kk, qs] = k.split("?"); const url = "file:///" + path.join(root, kk + "/index.html").replace(/\\/g, "/") + (qs ? "?" + qs : "");
  await send("Page.navigate", { url });
  let t = 0;
  for (const tm of times) {
    await sleep(tm - t); t = tm;
    const r = await send("Page.captureScreenshot", { format: "jpeg", quality: 88 });
    const f = path.join(out, `${k.replace(/[^a-z0-9-]/gi, "_")}_${tm}.jpg`);
    writeFileSync(f, Buffer.from(r.result.data, "base64"));
    console.log("  ->", f);
  }
}
ws.close(); chrome.kill();
process.exit(0);
