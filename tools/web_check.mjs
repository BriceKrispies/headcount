// Opens a built site in Chrome, plays the given steps and photographs them.
//   node tools/web_check.mjs <url> <new folder> [step ...]
// Steps: wait:SECONDS  key:CODE[:SECONDS]  click:X:Y  move:DX:DY  shot:NAME  fps:SECONDS  js:EXPRESSION
// VIEW=1920x1080 sets the size of the page. // CHROME names the browser when it is not in its usual place. Exits with 1 if the page logged an error.
import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [url, folder, ...steps] = process.argv.slice(2);
mkdirSync(folder, { recursive: true });
const [W, H] = (process.env.VIEW || "1600x900").split("x").map(Number);
const usual = { win32: "C:/Program Files/Google/Chrome/Application/chrome.exe", darwin: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" };
const port = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn(process.env.CHROME || usual[process.platform] || "google-chrome", [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "hc-web-"))}`,
  "--no-first-run", `--window-size=${W},${H}`, "--mute-audio", "--autoplay-policy=user-gesture-required",
  ...(process.platform === "linux" ? ["--enable-unsafe-webgpu", "--enable-features=Vulkan"] : []), "about:blank"], { stdio: "ignore" });
const sleep = s => new Promise(r => setTimeout(r, s * 1000));
let page;
for (let i = 0; i < 60 && !page; i++) {
  await sleep(0.25);
  page = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(t => t.type === "page")).catch(() => null);
}
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => (socket.onopen = r));
let id = 0, bad = 0;
const waiting = new Map();
socket.onmessage = m => {
  const d = JSON.parse(m.data);
  if (d.id) { waiting.get(d.id)?.(d); waiting.delete(d.id); }
  const log = d.method === "Runtime.consoleAPICalled" ? [d.params.type, d.params.args.map(a => a.value ?? a.description ?? "").join(" ")]
    : d.method === "Runtime.exceptionThrown" ? ["error", d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text]
    : d.method === "Log.entryAdded" ? [d.params.entry.level, d.params.entry.text] : null;
  if (log) { if (log[0] === "error") bad++; console.log(`[${log[0]}]`, log[1].slice(0, 1500)); }
};
const send = (method, params = {}) => new Promise(r => { waiting.set(++id, r); socket.send(JSON.stringify({ id, method, params })); });
const js = async e => { const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true, userGesture: true }); return r.result?.result?.value ?? r.result?.exceptionDetails?.text; };
await send("Runtime.enable"); await send("Log.enable"); await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url }); await sleep(1);
let at = [800, 450];
const mouse = (type, extra = {}) => send("Input.dispatchMouseEvent", { type, x: at[0], y: at[1], ...extra });
const codes = { Space: [" ", 32], Escape: ["Escape", 27], Enter: ["Enter", 13], Tab: ["Tab", 9], ShiftLeft: ["Shift", 16], ArrowUp: ["ArrowUp", 38], ArrowDown: ["ArrowDown", 40] };
for (const step of steps) {
  const [what, ...a] = step.split(":");
  if (what === "wait") await sleep(+a[0]);
  else if (what === "shot") {
    let d = await send("Page.captureScreenshot", { format: "png" });
    for (let k = 0; k < 5 && !d.result; k++) { console.log("no picture:", d.error?.message); await sleep(1); d = await send("Page.captureScreenshot", { format: "png" }); }
    if (d.result) writeFileSync(join(folder, `${a[0]}.png`), Buffer.from(d.result.data, "base64"));
  }
  else if (what === "js") console.log(step.slice(3, 60), "=>", await js(step.slice(3)));
  else if (what === "key") {
    const [key, vk] = codes[a[0]] ?? [a[0].slice(3).toLowerCase(), a[0].charCodeAt(3)];
    await send("Input.dispatchKeyEvent", { type: "keyDown", code: a[0], key, windowsVirtualKeyCode: vk });
    await sleep(+(a[1] ?? 0.08));
    await send("Input.dispatchKeyEvent", { type: "keyUp", code: a[0], key, windowsVirtualKeyCode: vk });
  } else if (what === "click") {
    at = [+a[0], +a[1]]; await mouse("mouseMoved"); await sleep(0.1);
    await mouse("mousePressed", { button: "left", clickCount: 1 }); await sleep(0.08); await mouse("mouseReleased", { button: "left", clickCount: 1 });
  } else if (what === "move") { at = [at[0] + +a[0], at[1] + +a[1]]; await mouse("mouseMoved"); }
  else if (what === "fps") console.log("frames", await js(`new Promise(done => { const t = []; const f = n => { t.push(n); t[t.length - 1] - t[0] < ${+a[0] * 1000} ? requestAnimationFrame(f) : done((d => { d.sort((a, b) => a - b); return JSON.stringify({ fps: +(d.length * 1000 / (t[t.length - 1] - t[0])).toFixed(1), p50: d[d.length >> 1], p95: d[Math.floor(d.length * .95)], worst: d[d.length - 1] }); })(t.slice(1).map((x, i) => +(x - t[i]).toFixed(1)))); }; requestAnimationFrame(f); })`));
}
await send("Browser.close").catch(() => {});
chrome.kill();
process.exit(bad ? 1 : 0);
