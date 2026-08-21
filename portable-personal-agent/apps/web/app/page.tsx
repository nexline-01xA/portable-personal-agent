import { Sidebar } from "@/components/nav/Sidebar";
import { getHealth } from "@/lib/api";

export default async function DashboardPage() {
  const health = await getHealth();

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 px-10 py-8">
        <header className="mb-10 flex items-center justify-between">
          <div>
            <p className="font-mono text-xs uppercase tracking-widest text-ink-muted">
              Phase 1 — Foundation
            </p>
            <h1 className="mt-1 text-2xl font-semibold">Good to see you.</h1>
          </div>
          <HubMark online={health?.status === "ok"} />
        </header>

        <section className="mb-8 rounded-lg border border-base-border bg-base-panel p-5">
          <label className="mb-2 block font-mono text-xs uppercase tracking-wide text-ink-muted">
            Ask your agent
          </label>
          <input
            disabled
            placeholder="Agent orchestration arrives in Phase 4 — not wired up yet"
            className="w-full rounded-md border border-base-border bg-base-bg px-3 py-2 text-sm text-ink-muted placeholder:text-ink-muted/70 disabled:cursor-not-allowed"
          />
        </section>

        <section className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <StatusTile
            label="Backend"
            value={health ? health.status : "unreachable"}
            tone={health?.status === "ok" ? "live" : "error"}
          />
          <StatusTile label="Devices connected" value="0" tone="muted" />
          <StatusTile label="Apps connected" value="0" tone="muted" />
          <StatusTile label="Pending approvals" value="0" tone="muted" />
        </section>

        <p className="mt-10 max-w-xl text-sm text-ink-muted">
          This is the Phase 1 foundation: accounts, the database, and the shell of the
          control centre. Devices, connectors, the agent, and approvals switch on in the
          phases that follow — see docs/ARCHITECTURE.md for the full plan.
        </p>
      </main>
    </div>
  );
}

function StatusTile({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone: "live" | "error" | "muted";
}) {
  const dotColor =
    tone === "live" ? "bg-signal-live" : tone === "error" ? "bg-signal-error" : "bg-ink-muted";
  return (
    <div className="rounded-lg border border-base-border bg-base-panel p-4">
      <div className="mb-2 flex items-center gap-2">
        <span className={`h-1.5 w-1.5 rounded-full ${dotColor}`} />
        <span className="font-mono text-[11px] uppercase tracking-wide text-ink-muted">
          {label}
        </span>
      </div>
      <div className="text-xl font-semibold capitalize">{value}</div>
    </div>
  );
}

function HubMark({ online }: { online: boolean }) {
  const color = online ? "#5EEAD4" : "#8B92A3";
  return (
    <svg width="72" height="40" viewBox="0 0 72 40" fill="none" xmlns="http://www.w3.org/2000/svg">
      <line x1="36" y1="20" x2="8" y2="8" stroke={color} strokeWidth="1" opacity="0.5" />
      <line x1="36" y1="20" x2="8" y2="32" stroke={color} strokeWidth="1" opacity="0.5" />
      <line x1="36" y1="20" x2="64" y2="8" stroke={color} strokeWidth="1" opacity="0.5" />
      <line x1="36" y1="20" x2="64" y2="32" stroke={color} strokeWidth="1" opacity="0.5" />
      <circle cx="8" cy="8" r="2.5" fill={color} opacity="0.5" />
      <circle cx="8" cy="32" r="2.5" fill={color} opacity="0.5" />
      <circle cx="64" cy="8" r="2.5" fill={color} opacity="0.5" />
      <circle cx="64" cy="32" r="2.5" fill={color} opacity="0.5" />
      <circle cx="36" cy="20" r="5" fill={color} />
    </svg>
  );
}
