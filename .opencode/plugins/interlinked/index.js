// interlinked-managed-hook: OpenCode native lifecycle plugin (zero npm deps; supports v1 & v2).
import { execFileSync } from "node:child_process";

const INTERLINKED_SCRIPT = ".agents/interlinked.py";

function runInterlinkedHook(dir, eventName, payload) {
  for (const py of ["python3", "python"]) {
    try {
      const out = execFileSync(
        py,
        [INTERLINKED_SCRIPT, "hook", "--runtime", "opencode", "--event", eventName, "--target", dir],
        { input: JSON.stringify(payload || {}), encoding: "utf8", timeout: 10000 }
      );
      return out && out.trim() ? JSON.parse(out.trim()) : {};
    } catch (err) {
      if (err && err.code === "ENOENT") continue;
      return {};
    }
  }
  return {};
}

// OpenCode v1 functional plugin export
export const InterlinkedPlugin = async ({ directory } = {}) => {
  const dir = directory || process.cwd();
  runInterlinkedHook(dir, "session-start", {});
  return {
    "tool.execute.before": async (input, output) => {
      const res = runInterlinkedHook(dir, "pre-tool", { tool: input?.tool, args: output?.args || input?.args || {} });
      if (res && res.decision === "deny") {
        throw new Error(res.reason || "Blocked by interlinked autonomy/guard policy.");
      }
    },
    "tool.execute.after": async (input, output) => {
      runInterlinkedHook(dir, "post-tool", { tool: input?.tool, args: output?.args || input?.args || {}, error: output?.error || "" });
    },
    event: async ({ event }) => {
      if (event?.type === "session.idle") {
        runInterlinkedHook(dir, "stop", { terminationReason: "NO_TOOL_CALL" });
      }
    },
  };
};

// OpenCode v2 Plugin.define-compatible default export
export default {
  id: "interlinked",
  async setup(ctx) {
    const dir = ctx?.directory || process.cwd();
    runInterlinkedHook(dir, "session-start", {});
    if (ctx?.tool?.hook) {
      await ctx.tool.hook("execute.before", async (ev) => {
        const res = runInterlinkedHook(dir, "pre-tool", { tool: ev?.tool, args: ev?.input || ev?.args || {} });
        if (res && res.decision === "deny") {
          throw new Error(res.reason || "Blocked by interlinked autonomy/guard policy.");
        }
      });
      await ctx.tool.hook("execute.after", async (ev) => {
        runInterlinkedHook(dir, "post-tool", { tool: ev?.tool, args: ev?.input || ev?.args || {}, error: ev?.error || "" });
      });
    }
    if (ctx?.event?.subscribe) {
      await ctx.event.subscribe(async (ev) => {
        if (ev?.type === "session.idle") {
          runInterlinkedHook(dir, "stop", { terminationReason: "NO_TOOL_CALL" });
        }
      });
    }
  },
};
