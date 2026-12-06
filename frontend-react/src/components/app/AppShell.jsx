import React from "react";
import { Search, Moon, Sun } from "lucide-react";
import { Drawer } from "../ui/Drawer";
import { TermTooltip } from "../ui/TermTooltip";
import { AppSidebar } from "./AppSidebar";
import { MOCK_CUSTODIANS } from "../../lib/mockData";

export function AppShell({
  children,
  currentScreen,
  onNavigate,
  activeSigner,
  currentUser,
  onLogout,
  theme,
  onToggleTheme,
  onOpenCommand,
  onOpenShortcuts,
  devState = "live",
  hasTamper = true,
  custodiansCount = MOCK_CUSTODIANS.length,
  filesCount = 0,
  flaggedCount = 0,
}) {
  const [isChainDrawerOpen, setIsChainDrawerOpen] = React.useState(false);

  const isBroken = devState === "tampered" || flaggedCount > 0;

  return (
    <div className="h-screen flex bg-canvas text-ink antialiased overflow-hidden select-none">
      {/* ── Single AppSidebar Component (Rebuilt: 248px / 56px rail, sunken, no border) ── */}
      <AppSidebar
        currentScreen={currentScreen}
        onNavigate={onNavigate}
        activeSigner={activeSigner}
        currentUser={currentUser}
        onLogout={onLogout}
        onOpenShortcuts={onOpenShortcuts}
        custodiansCount={custodiansCount}
        filesCount={filesCount}
        flaggedCount={flaggedCount}
      />

      {/* ── Main Content Canvas ── */}
      <div className="flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {/* Top Header — strictly 56px height, logo vertical center and breadcrumb vertical center share y=28px */}
        <header className="h-14 bg-canvas border-b border-line shrink-0 z-20 flex items-center">
          <div className="max-w-[1280px] mx-auto w-full px-10 flex items-center justify-between">
            {/* Breadcrumb Path */}
            <div className="flex items-center gap-2 text-[13px]">
              <span className="text-ink-2 font-medium">DARCA Forensic Depository</span>
              <span className="text-line">/</span>
              <span className="text-ink font-medium">
                {currentScreen === "dashboard"
                  ? "Overview"
                  : currentScreen === "verify"
                  ? "Tamper analysis"
                  : currentScreen === "ingest"
                  ? "Intake"
                  : currentScreen === "registry"
                  ? "Evidence"
                  : currentScreen === "custodians"
                  ? "Custodians"
                  : currentScreen === "audit"
                  ? "Audit & Cases"
                  : currentScreen === "settings"
                  ? "Settings"
                  : currentScreen}
              </span>
              {currentUser?.role && (
                <span className="ml-2 px-2 py-0.5 rounded bg-accent-tint text-accent font-mono text-[11px] font-medium border border-accent/20">
                  {currentUser.role}
                </span>
              )}
            </div>

            {/* Top Utilities */}
            <div className="flex items-center gap-3">
              {/* Search Trigger */}
              <button
                type="button"
                onClick={() => onOpenCommand(true)}
                className="h-8 px-3 bg-sunken border border-line text-ink-3 hover:text-ink text-[12px] rounded flex items-center gap-2.5 cursor-pointer transition-ui"
              >
                <Search size={14} strokeWidth={1.5} className="shrink-0" />
                <span className="hidden sm:inline">Search evidence, hashes</span>
                <kbd className="font-mono text-[11px] text-ink-3">
                  ⌘K
                </kbd>
              </button>

              {/* Color Theme Toggle */}
              <button
                type="button"
                onClick={onToggleTheme}
                className="w-8 h-8 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-sunken rounded cursor-pointer transition-ui"
                title="Toggle theme"
                aria-label="Toggle light / dark theme"
              >
                {theme === "dark" ? (
                  <Sun size={15} strokeWidth={1.5} />
                ) : (
                  <Moon size={15} strokeWidth={1.5} />
                )}
              </button>

              {/* Help "?" Button — 14px ink-2, 32px hit target, opens keyboard shortcuts drawer */}
              <button
                type="button"
                onClick={onOpenShortcuts}
                className="w-8 h-8 flex items-center justify-center text-ink-2 hover:text-ink hover:bg-sunken rounded cursor-pointer transition-ui font-mono text-[14px]"
                title="Keyboard shortcuts (?)"
                aria-label="Keyboard shortcuts"
              >
                ?
              </button>
            </div>
          </div>
        </header>

        {/* Scrollable Main Viewport — 32px vertical, 40px horizontal padding, max-w-[1280px] */}
        <main className="flex-1 overflow-y-auto px-10 py-8 pb-20 md:pb-8 max-w-[1280px] mx-auto min-w-0 w-full box-border">
          {children}
        </main>

        {/* ── Persistent 36px Status Bar: Chain status only ── */}
        <footer className="h-9 bg-sunken border-t border-line shrink-0 z-20 flex items-center mb-14 md:mb-0">
          <div className="max-w-[1280px] mx-auto w-full px-10 flex items-center justify-between text-[13px]">
            <div className="flex items-center gap-2">
              <span
                className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                  isBroken ? "bg-[var(--danger)]" : "bg-[var(--success)]"
                }`}
              />
              {isBroken ? (
                <span className="text-[var(--danger)] font-medium">
                  {flaggedCount} flagged evidence asset{flaggedCount === 1 ? "" : "s"} detected
                </span>
              ) : (
                <div className="flex items-center gap-1.5 text-ink">
                  <span>Chain integrity verified</span>
                  <span>&bull;</span>
                  <span className="font-mono text-ink-2">{filesCount} asset{filesCount === 1 ? "" : "s"} tracked</span>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => setIsChainDrawerOpen(true)}
              className="text-accent hover:underline font-medium cursor-pointer"
            >
              {isBroken ? "Investigate" : "Details"}
            </button>
          </div>
        </footer>
      </div>

      {/* ── Persistent Chain Integrity Telemetry Drawer ── */}
      <Drawer
        isOpen={isChainDrawerOpen}
        onClose={() => setIsChainDrawerOpen(false)}
        title="Chain integrity telemetry"
        subtitle="Cryptographic audit trail & witness proofs"
        footer={
          <div className="flex items-center justify-between w-full">
            <span className="text-[12px] font-mono text-ink-3">
              Epoch #42 &bull; Merkle depth 14
            </span>
            <button
              type="button"
              onClick={() => setIsChainDrawerOpen(false)}
              className="h-8 px-3 rounded text-[13px] font-medium bg-canvas border border-line text-ink hover:text-ink-2 cursor-pointer"
            >
              Close
            </button>
          </div>
        }
      >
        <div className="space-y-6">
          <div className="space-y-3">
            <h4 className="text-[12px] font-medium text-ink-3 select-none">
              Detached checkpoint
            </h4>
            <div className="p-3 bg-sunken rounded border border-line space-y-1.5 text-[12px]">
              <div className="flex items-center justify-between">
                <span className="text-ink-3">State hash</span>
                <span className="font-mono text-ink">7f3a8b29...c9e1</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-ink-3">Status</span>
                <span className="font-mono text-[var(--success)] font-medium">Synchronized</span>
              </div>
            </div>
          </div>

          <div className="space-y-3">
            <h4 className="text-[12px] font-medium text-ink-3 select-none">
              Witness authorities
            </h4>
            <div className="p-3 bg-sunken rounded border border-line space-y-2 text-[12px]">
              <div className="flex items-center justify-between">
                <span className="text-ink-3">RFC 3161 TSA</span>
                <span className="font-mono text-ink font-medium">DigiCert Global Root CA</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-ink-3">PQC coverage</span>
                <span className="font-mono text-ink">78.4% ML-DSA-65 (FIPS 204)</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-ink-3">Classical fallback</span>
                <span className="font-mono text-ink">21.6% Ed25519 (RFC 8032)</span>
              </div>
            </div>
          </div>
        </div>
      </Drawer>
    </div>
  );
}
