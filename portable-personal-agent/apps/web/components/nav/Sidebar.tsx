import Link from "next/link";

type NavItem = {
  label: string;
  href?: string;
  available: boolean;
};

const NAV_ITEMS: NavItem[] = [
  { label: "Home", href: "/", available: true },
  { label: "Agent", available: false },
  { label: "Devices", available: false },
  { label: "Apps", available: false },
  { label: "Files", available: false },
  { label: "Automations", available: false },
  { label: "Memory", available: false },
  { label: "Approvals", available: false },
  { label: "Activity", available: false },
  { label: "Settings", available: false },
];

export function Sidebar() {
  return (
    <nav className="flex h-full w-56 flex-col gap-1 border-r border-base-border bg-base-panel px-3 py-6">
      <div className="mb-6 px-2 font-mono text-sm font-medium tracking-wide text-ink-primary">
        PORTABLE AGENT
      </div>
      {NAV_ITEMS.map((item) =>
        item.available && item.href ? (
          <Link
            key={item.label}
            href={item.href}
            className="rounded-md px-2 py-1.5 text-sm text-ink-primary hover:bg-base-border"
          >
            {item.label}
          </Link>
        ) : (
          <div
            key={item.label}
            className="flex items-center justify-between rounded-md px-2 py-1.5 text-sm text-ink-muted"
          >
            <span>{item.label}</span>
            <span className="font-mono text-[10px] uppercase tracking-wide text-ink-muted/70">
              soon
            </span>
          </div>
        ),
      )}
    </nav>
  );
}
