import React from "react";
import {
  Search,
  ArrowRight,
  ShieldCheck,
  Upload,
  Layers,
  Users,
  Moon,
  Sun,
  RotateCcw,
  Clock,
  FileText,
  FileImage,
  FileVideo,
  FileAudio,
  UserPlus,
  Download,
} from "lucide-react";
import { MOCK_EVIDENCE_FILES } from "../../lib/mockData";

export function CommandPalette({
  isOpen,
  onClose,
  onNavigate,
  onSelectFile,
  onAction,
  theme,
  onToggleTheme,
  files = [],
  timeZonePreference = "UTC",
  onToggleTimeZone,
}) {
  const [query, setQuery] = React.useState("");

  React.useEffect(() => {
    function handleKeyDown(e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (isOpen) onClose();
        else onClose(true);
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  // Evidence files to search (must be called before early return)
  const evidenceList = React.useMemo(() => {
    const combined = [...MOCK_EVIDENCE_FILES];
    files.forEach((f) => {
      if (!combined.some((m) => (m.file_id || m.id) === (f.file_id || f.id))) {
        combined.push(f);
      }
    });
    return combined;
  }, [files]);

  if (!isOpen) return null;

  const navigationItems = [
    {
      id: "nav-dash",
      category: "Navigation",
      label: "Overview",
      hint: "Items under custody & live audit thread",
      action: () => onNavigate("dashboard"),
    },
    {
      id: "nav-reg",
      category: "Navigation",
      label: "Evidence registry",
      hint: "Search and filter certified custody records",
      action: () => onNavigate("registry"),
    },
    {
      id: "nav-ingest",
      category: "Navigation",
      label: "Intake & notarization",
      hint: "Ingest evidence and notarize genesis block",
      action: () => onNavigate("ingest"),
    },
    {
      id: "nav-verify",
      category: "Navigation",
      label: "Tamper analysis",
      hint: "Block-DCT spatial tamper examination",
      action: () => onNavigate("verify"),
    },
    {
      id: "nav-cust",
      category: "Navigation",
      label: "Custodians",
      hint: "Post-quantum keypairs and authorized signers",
      action: () => onNavigate("custodians"),
    },
  ];

  const actionItems = [
    {
      id: "act-add-cust",
      category: "Actions",
      label: "Add custodian",
      hint: "Generate post-quantum ML-DSA-65 keypair",
      icon: UserPlus,
      action: () => onNavigate("custodians", { drawer: "add" }),
    },
    {
      id: "act-export-report",
      category: "Actions",
      label: "Export court report",
      hint: "Download certified forensic custody dossier",
      icon: Download,
      action: () => onAction("export-report"),
    },
    {
      id: "act-tz",
      category: "Actions",
      label: `Switch timestamps to ${timeZonePreference === "UTC" ? "Local" : "UTC"}`,
      hint: `Current format: ${timeZonePreference}`,
      icon: Clock,
      action: onToggleTimeZone,
    },
    {
      id: "act-theme",
      category: "Actions",
      label: `Switch to ${theme === "dark" ? "light" : "dark"} theme`,
      hint: "Toggle UI appearance",
      icon: theme === "dark" ? Sun : Moon,
      action: onToggleTheme,
    },
    {
      id: "act-reset",
      category: "Actions",
      label: "Reset system database",
      hint: "Purge ledger records and local keys",
      icon: RotateCcw,
      action: () => onAction("reset"),
    },
  ];

  // Evidence records matching query
  const matchingRecords = evidenceList
    .filter((f) => {
      const q = query.trim().toLowerCase();
      if (!q) return false;
      const name = (f.original_filename || "").toLowerCase();
      const hash = (f.genesis_hash || "").toLowerCase();
      const id = (f.file_id || "").toLowerCase();
      return name.includes(q) || hash.startsWith(q) || id.includes(q);
    })
    .slice(0, 4)
    .map((f) => ({
      id: `record-${f.file_id}`,
      category: "Evidence record",
      label: f.original_filename,
      hint: `${f.file_id} · ${(f.genesis_hash || "").slice(0, 8)}…`,
      action: () => {
        if (f.chain_status === "TAMPERED" || f.original_filename?.includes("traffic_cctv")) {
          onNavigate("verify", { record: f.file_id });
        } else if (onSelectFile) {
          onSelectFile(f.file_id);
        } else {
          onNavigate("registry");
        }
      },
    }));

  const allItems = [...matchingRecords, ...navigationItems, ...actionItems];

  const filtered = allItems.filter(
    (i) =>
      i.label.toLowerCase().includes(query.toLowerCase()) ||
      i.category.toLowerCase().includes(query.toLowerCase()) ||
      i.hint.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="fixed inset-0 bg-ink/20 transition-opacity" onClick={onClose} />
      <div className="relative bg-surface border border-line rounded-lg shadow-elevated max-w-[540px] w-full overflow-hidden transition-ui">
        {/* Search Input */}
        <div className="flex items-center px-4 py-3 border-b border-line gap-3">
          <Search size={16} strokeWidth={1.5} className="text-ink-3 shrink-0" />
          <input
            type="text"
            className="w-full bg-transparent text-[14px] text-ink placeholder:text-ink-3 outline-none"
            placeholder="Type a command, filename, or hash prefix..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            autoFocus
          />
          <kbd className="text-[11px] font-mono text-ink-3 border border-line px-1.5 py-0.5 rounded bg-sunken">
            ESC
          </kbd>
        </div>

        {/* Command List */}
        <div className="max-h-[340px] overflow-y-auto py-2">
          {filtered.length === 0 ? (
            <div className="px-4 py-8 text-center text-ink-3 text-[13px]">
              No matching commands or records.
            </div>
          ) : (
            filtered.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  item.action();
                  onClose();
                }}
                className="w-full px-4 py-2.5 text-left flex items-center justify-between text-[13px] hover:bg-sunken text-ink transition-ui cursor-pointer group"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span className="text-[11px] font-mono text-ink-3 border border-line px-1 rounded shrink-0">
                    {item.category}
                  </span>
                  <span className="font-medium truncate">{item.label}</span>
                </div>
                <span className="text-[12px] text-ink-3 shrink-0 ml-3 font-mono">
                  {item.hint}
                </span>
              </button>
            ))
          )}
        </div>

        {/* Footer info */}
        <div className="px-4 py-2 bg-sunken border-t border-line flex items-center justify-between text-[11px] text-ink-3">
          <span>Navigate with &uarr; &darr; &bull; Enter to execute</span>
          <span className="font-mono">DARCA Quick Command</span>
        </div>
      </div>
    </div>
  );
}
