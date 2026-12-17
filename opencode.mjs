import { spawn } from "node:child_process";
import { readFileSync } from "node:fs";
const [python, script] = JSON.parse(readFileSync(new URL("./runtime.json", import.meta.url), "utf8"));
function invoke(data) {
  return new Promise(resolve => {
    const proc = spawn(python, [script, "opencode"], {windowsHide:true, timeout:3500});
    let buf = "";
    proc.stdout.on("data", chunk => buf += chunk);
    proc.stderr.resume();
    proc.stdin.on("error", () => {});
    proc.on("error", () => resolve({}));
    proc.on("close", () => {
      try { resolve(JSON.parse(buf)); } catch { resolve({}); }
    });
    proc.stdin.end(JSON.stringify(data));
  });
}
export default {
  id: "relayvault",
  async setup(ctx) {
    const pending = new Map();
    await ctx.session.hook("context", async event => {
      const sessionID = event.sessionID;
      if (!sessionID || !Array.isArray(event.system)) return;
      const since = Date.now();
      const last = pending.get(sessionID);
      if (last) clearTimeout(last);
      const poll = async () => {
        if (pending.get(sessionID) !== timer) return;
        const result = await invoke({sessionID, since});
        if (pending.get(sessionID) !== timer) return;
        if (result.wait && Date.now()-since < 3600000) schedule(5000);
        else pending.delete(sessionID);
      };
      let timer;
      function schedule(ms) {
        timer = setTimeout(poll, ms);
        timer.unref?.();
        pending.set(sessionID, timer);
      }
      schedule(1800);
      const {text} = await invoke({sessionID,read:true});
      if (text && !event.system.some(p => p.text?.includes("[RelayVault 0.2]")))
        event.system.push({type:"text",text});
    });
  }
};
