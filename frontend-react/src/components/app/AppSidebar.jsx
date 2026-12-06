import React from "react";
import {
  LayoutDashboard,
  Archive,
  FilePlus2,
  ScanSearch,
  KeyRound,
  ShieldCheck,
  LogOut,
  SlidersHorizontal,
  CircleHelp,
  ChevronsUpDown,
  Check,
  Search,
  Plus,
} from "lucide-react";
import { Logo } from "../ui/Logo";

const STORAGE_KEY = "darca_sidebar_collapsed";

const MOCK_CASES = [
  {
    id: "cr-2026-891",
    name: "Harbor Street wire fraud",
    ref: "CR-2026-891",
    initials: "HS",
    status: "active",
    statusDot: "bg-[var(--success)]",
    opened: "10 min ago",
  },
  {
    id: "cr-2026-744",
    name: "Pacific Horizon maritime log",
    ref: "CR-2026-744",
    initials: "PH",
    status: "review",
    statusDot: "bg-[var(--warning)]",
    opened: "Yesterday",
  },
  {
    id: "cr-2026-612",
    name: "Northgate Vault audit trail",
    ref: "CR-2026-612",
    initials: "NV",
    status: "archived",
    statusDot: "bg-ink-3",
    opened: "12 Nov",
  },
  {
    id: "cr-2026-580",
    name: "Apex Capital escrow tamper",
    ref: "CR-2026-580",
    initials: "AC",
    status: "flagged",
    statusDot: "bg-[var(--danger)]",
    opened: "3 Nov",
  },
];

export function AppSidebar({
  currentScreen,
  onNavigate,
  activeSigner,
  currentUser,
  onLogout,
  onOpenShortcuts,
  custodiansCount = 0,
  filesCount = 0,
  flaggedCount = 0,
}) {
  // Persisted collapse state for widths > 1100px
  const [persistedCollapsed, setPersistedCollapsed] = React.useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved !== null) return saved === "true";
    } catch {}
    return false;
  });

  const [isAutoCollapsed, setIsAutoCollapsed] = React.useState(false);
  const [hoveredLogoMark, setHoveredLogoMark] = React.useState(false);
  const [casePopoverOpen, setCasePopoverOpen] = React.useState(false);
  const [caseSearch, setCaseSearch] = React.useState("");
  const [selectedCaseId, setSelectedCaseId] = React.useState("cr-2026-891");
  const [focusedCaseIdx, setFocusedCaseIdx] = React.useState(0);

  const caseButtonRef = React.useRef(null);
  const popoverRef = React.useRef(null);
  const searchInputRef = React.useRef(null);

  // Responsive width listener: Auto-collapses between 768px and 1100px
  React.useEffect(() => {
    const handleResize = () => {
      const width = window.innerWidth;
      if (width >= 768 && width <= 1100) {
        setIsAutoCollapsed(true);
      } else {
        setIsAutoCollapsed(false);
      }
    };
    handleResize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  // Final collapse state: if between 768 and 1100, always collapsed rail; else follows persisted state
  const isRail = isAutoCollapsed || persistedCollapsed;

  const toggleSidebar = React.useCallback(() => {
    setPersistedCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, String(next));
      } catch {}
      return next;
    });
  }, []);

  // Keyboard shortcut listener: "[" toggles rail, Cmd/Ctrl+Shift+O opens case switcher
  React.useEffect(() => {
    const handleKeyDown = (e) => {
      const activeEl = document.activeElement;
      const isInput =
        activeEl?.tagName === "INPUT" ||
        activeEl?.tagName === "TEXTAREA" ||
        activeEl?.isContentEditable;

      // Escape closes popover
      if (e.key === "Escape" && casePopoverOpen) {
        e.preventDefault();
        setCasePopoverOpen(false);
        caseButtonRef.current?.focus();
        return;
      }

      if (isInput) return;

      // "[" bracket toggles sidebar
      if (e.key === "[") {
        e.preventDefault();
        toggleSidebar();
        return;
      }

      // Cmd/Ctrl + Shift + O opens case switcher
      if (
        (e.key === "O" || e.key === "o") &&
        (e.metaKey || e.ctrlKey) &&
        e.shiftKey
      ) {
        e.preventDefault();
        setCasePopoverOpen((prev) => !prev);
        return;
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [toggleSidebar, casePopoverOpen]);

  // Click outside to close case popover
  React.useEffect(() => {
    if (!casePopoverOpen) return;
    const handleClickOutside = (e) => {
      if (
        popoverRef.current &&
        !popoverRef.current.contains(e.target) &&
        caseButtonRef.current &&
        !caseButtonRef.current.contains(e.target)
      ) {
        setCasePopoverOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [casePopoverOpen]);

  // Popover keyboard navigation
  const filteredCases = MOCK_CASES.filter((c) => {
    const q = caseSearch.toLowerCase();
    return c.name.toLowerCase().includes(q) || c.ref.toLowerCase().includes(q);
  });

  const handlePopoverKeyDown = (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setFocusedCaseIdx((prev) => Math.min(filteredCases.length - 1, prev + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setFocusedCaseIdx((prev) => Math.max(0, prev - 1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filteredCases[focusedCaseIdx]) {
        setSelectedCaseId(filteredCases[focusedCaseIdx].id);
        setCasePopoverOpen(false);
        caseButtonRef.current?.focus();
      }
    }
  };

  const currentCase =
    MOCK_CASES.find((c) => c.id === selectedCaseId) || MOCK_CASES[0];

  // Nav list (flat list, no group labels)
  const navItems = [
    {
      id: "dashboard",
      label: "Overview",
      shortLabel: "Overview",
      icon: LayoutDashboard,
    },
    {
      id: "registry",
      label: "Evidence",
      shortLabel: "Evidence",
      icon: Archive,
      badge: filesCount > 0 ? String(filesCount) : undefined,
    },
    {
      id: "ingest",
      label: "Add evidence",
      shortLabel: "Add",
      icon: FilePlus2,
    },
    {
      id: "verify",
      label: "Tamper analysis",
      shortLabel: "Tamper",
      icon: ScanSearch,
      badgeAlert: flaggedCount > 0 ? String(flaggedCount) : undefined,
    },
    {
      id: "custodians",
      label: "Custodians",
      shortLabel: "Custodians",
      icon: KeyRound,
      badge: String(custodiansCount),
    },
    {
      id: "audit",
      label: "Audit & Cases",
      shortLabel: "Audit",
      icon: ShieldCheck,
    },
  ].filter((item) => {
    const role = (currentUser?.role || "ADMIN").toUpperCase();
    if (item.id === "ingest" && (role === "AUDITOR" || role === "VIEWER")) return false;
    return true;
  });

  return (
    <>
      {/* ── Desktop & Tablet Sidebar (Hidden below 768px) ── */}
      <aside
        className={`hidden md:flex flex-col justify-between shrink-0 bg-sunken select-none h-full p-2 transition-[width] duration-160 ease-[cubic-bezier(0.2,0,0,1)] motion-reduce:transition-none relative z-30 ${
          isRail ? "w-[56px]" : "w-[248px]"
        }`}
        style={{ border: "none" }}
      >
        {/* Top Block: Zone 1 (Header 56px) + Case Switcher (44px) + Zone 2 (Nav) */}
        <div className="flex flex-col min-h-0 flex-1">
          {/* ── ZONE 1: Header (56px high, vertical center at y=28px) ── */}
          <div className="h-14 flex items-center justify-between shrink-0 px-0">
            {!isRail ? (
              <>
                {/* Outlined DARCA wordmark left-aligned to icon column left edge (x=16px) */}
                <button
                  type="button"
                  onClick={() => onNavigate("dashboard")}
                  className="pl-2 flex items-center cursor-pointer outline-none focus-visible:ring-1 focus-visible:ring-accent rounded transition-opacity hover:opacity-85"
                  title="DARCA Overview"
                  aria-label="DARCA Overview"
                >
                  <Logo className="h-5 text-ink" />
                </button>

                {/* Custom chevron pair toggle button (32px hit area at right edge) */}
                <button
                  type="button"
                  onClick={toggleSidebar}
                  className="w-8 h-8 rounded hover:bg-line/40 flex items-center justify-center text-ink-3 hover:text-ink cursor-pointer transition-colors outline-none focus-visible:ring-1 focus-visible:ring-accent"
                  title="Collapse sidebar  ["
                  aria-label="Collapse sidebar"
                >
                  <svg
                    viewBox="0 0 16 16"
                    width="14"
                    height="14"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M11 4L7 8l4 4" />
                    <path d="M7 4L3 8l4 4" />
                  </svg>
                </button>
              </>
            ) : (
              /* Collapsed Rail Header: Center at x=28px.
                 On hover, chevron-A mark swaps to right chevron pair with tooltip. */
              <div className="w-[40px] h-[40px] mx-auto flex items-center justify-center relative group/railLogo">
                <button
                  type="button"
                  onClick={toggleSidebar}
                  onMouseEnter={() => setHoveredLogoMark(true)}
                  onMouseLeave={() => setHoveredLogoMark(false)}
                  className="w-[40px] h-[40px] rounded hover:bg-line/40 flex items-center justify-center cursor-pointer text-ink transition-colors outline-none focus-visible:ring-1 focus-visible:ring-accent"
                  title="Expand sidebar  ["
                  aria-label="Expand sidebar"
                >
                  {!hoveredLogoMark ? (
                    <Logo className="h-4 text-ink" collapsed />
                  ) : (
                    <svg
                      viewBox="0 0 16 16"
                      width="14"
                      height="14"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="text-ink"
                    >
                      <path d="M5 4l4 4-4 4" />
                      <path d="M9 4l4 4-4 4" />
                    </svg>
                  )}
                </button>

                {/* Rail tooltip */}
                <div className="absolute left-full ml-2 hidden group-hover/railLogo:flex items-center px-2 py-1 rounded bg-ink text-canvas text-[11px] font-sans whitespace-nowrap shadow-md z-50 pointer-events-none">
                  Expand sidebar &nbsp;
                  <kbd className="font-mono text-[10px] text-canvas/70">[</kbd>
                </div>
              </div>
            )}
          </div>

          {/* ── Case Context Switcher (44px row) ── */}
          <div className="mt-1 mb-3 shrink-0 relative">
            <button
              ref={caseButtonRef}
              type="button"
              onClick={() => setCasePopoverOpen(!casePopoverOpen)}
              className={`w-full h-[44px] rounded hover:bg-line/40 flex items-center cursor-pointer transition-colors outline-none focus-visible:ring-1 focus-visible:ring-accent ${
                isRail ? "justify-center p-0" : "px-1.5"
              } ${casePopoverOpen ? "bg-line/40" : ""}`}
              title={isRail ? `${currentCase.name} (${currentCase.ref})` : undefined}
              aria-expanded={casePopoverOpen}
              aria-haspopup="dialog"
            >
              {/* Monogram square (28px, 4px radius, sunken-darker fill) */}
              <div className="w-7 h-7 rounded bg-line/60 flex items-center justify-center shrink-0">
                <span className="font-sans font-semibold text-[12px] text-ink leading-none">
                  {currentCase.initials}
                </span>
              </div>

              {!isRail && (
                <>
                  <div className="flex-1 min-w-0 ml-2.5 flex flex-col justify-center text-left">
                    <span className="text-[14px] font-medium leading-[18px] text-ink truncate">
                      {currentCase.name}
                    </span>
                    <span className="font-mono text-[12px] leading-[16px] text-ink-3 truncate">
                      {currentCase.ref}
                    </span>
                  </div>
                  <ChevronsUpDown
                    size={14}
                    strokeWidth={1.5}
                    className="text-ink-3 shrink-0 ml-1.5"
                  />
                </>
              )}
            </button>

            {/* Case Switcher 280px Popover */}
            {casePopoverOpen && (
              <div
                ref={popoverRef}
                onKeyDown={handlePopoverKeyDown}
                className={`absolute w-[280px] bg-canvas border border-line rounded-lg shadow-xl p-2 z-50 animate-in fade-in-0 duration-120 ${
                  isRail ? "left-[52px] top-0" : "left-0 top-[48px]"
                }`}
              >
                {/* Search input with autofocus */}
                <div className="relative mb-2">
                  <Search
                    size={13}
                    strokeWidth={1.5}
                    className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3 pointer-events-none"
                  />
                  <input
                    ref={searchInputRef}
                    autoFocus
                    type="text"
                    placeholder="Search cases..."
                    value={caseSearch}
                    onChange={(e) => {
                      setCaseSearch(e.target.value);
                      setFocusedCaseIdx(0);
                    }}
                    className="w-full h-8 pl-8 pr-2.5 bg-sunken border border-line rounded text-[12px] text-ink placeholder:text-ink-3 focus:outline-none focus:border-accent transition-colors"
                  />
                </div>

                {/* Recent Cases list */}
                <div className="text-[11px] font-medium text-ink-3 px-2 py-1">
                  Recent cases
                </div>
                <div className="space-y-0.5 max-h-[180px] overflow-y-auto">
                  {filteredCases.map((c, i) => {
                    const isSelected = c.id === selectedCaseId;
                    const isFocused = i === focusedCaseIdx;
                    return (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => {
                          setSelectedCaseId(c.id);
                          setCasePopoverOpen(false);
                          caseButtonRef.current?.focus();
                        }}
                        className={`w-full px-2 py-1.5 rounded flex items-center justify-between text-left cursor-pointer transition-colors ${
                          isFocused || isSelected
                            ? "bg-line/40 text-ink"
                            : "hover:bg-sunken text-ink-2"
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0 flex-1">
                          <span
                            className={`w-1.5 h-1.5 rounded-full shrink-0 ${c.statusDot}`}
                          />
                          <div className="flex flex-col min-w-0">
                            <span className="text-[13px] font-medium text-ink truncate leading-tight">
                              {c.name}
                            </span>
                            <span className="font-mono text-[11px] text-ink-3 leading-tight mt-0.5">
                              {c.ref} &bull; {c.opened}
                            </span>
                          </div>
                        </div>

                        {isSelected && (
                          <Check
                            size={14}
                            strokeWidth={2}
                            className="text-accent shrink-0 ml-2"
                          />
                        )}
                      </button>
                    );
                  })}
                </div>

                {/* Separator hairline */}
                <div className="border-t border-line my-1.5" />

                {/* All cases & New case actions */}
                <button
                  type="button"
                  onClick={() => setCasePopoverOpen(false)}
                  className="w-full px-2 py-1.5 rounded hover:bg-sunken text-[13px] text-ink flex items-center justify-between cursor-pointer"
                >
                  <span>All cases</span>
                  <kbd className="font-mono text-[10px] text-ink-3">⌘O</kbd>
                </button>
                <button
                  type="button"
                  onClick={() => setCasePopoverOpen(false)}
                  className="w-full px-2 py-1.5 rounded hover:bg-sunken text-[13px] text-ink flex items-center justify-between cursor-pointer"
                >
                  <span className="flex items-center gap-1.5">
                    <Plus size={13} strokeWidth={1.5} />
                    New case
                  </span>
                  <kbd className="font-mono text-[10px] text-ink-3">⌥N</kbd>
                </button>
              </div>
            )}
          </div>

          {/* ── ZONE 2: Nav Items (36px high rows, 4px gap, fixed 40px icon col centered on x=28px) ── */}
          <nav className="flex-1 overflow-y-auto space-y-1 pr-0">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = currentScreen === item.id;

              return (
                <div key={item.id} className="relative group/navItem">
                  <button
                    type="button"
                    onClick={() => onNavigate(item.id)}
                    className={`relative w-full h-9 flex items-center rounded transition-colors duration-120 cursor-pointer outline-none focus-visible:ring-1 focus-visible:ring-accent ${
                      isActive
                        ? "bg-surface text-ink shadow-xs border border-line/60"
                        : "hover:bg-line/40 text-ink-2 hover:text-ink"
                    }`}
                    aria-current={isActive ? "page" : undefined}
                  >
                    {isActive && (
                      <span className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-accent" />
                    )}
                    {/* Fixed 40px icon column — center sits at x=28px in both states */}
                    <div className="w-[40px] h-9 shrink-0 flex items-center justify-center">
                      <Icon
                        size={18}
                        strokeWidth={1.5}
                        className={`transition-colors ${
                          isActive
                            ? "text-accent"
                            : "text-ink-3 group-hover/navItem:text-ink-2"
                        }`}
                      />
                    </div>

                    {/* Label and Badge — fade with opacity 0 to 1 over 120ms without icon layout reflow */}
                    {!isRail ? (
                      <div className="flex-1 min-w-0 flex items-center justify-between pr-2 whitespace-nowrap overflow-hidden opacity-100 transition-opacity duration-120">
                        <span
                          className={`text-[13px] truncate ${
                            isActive ? "font-semibold text-ink" : "font-normal"
                          }`}
                        >
                          {item.label}
                        </span>

                        {item.badgeAlert ? (
                          <span className="font-mono text-[12px] font-semibold text-[var(--danger)] shrink-0 ml-2">
                            {item.badgeAlert}
                          </span>
                        ) : item.badge ? (
                          <span className="font-mono text-[12px] text-ink-3 shrink-0 ml-2">
                            {item.badge}
                          </span>
                        ) : null}
                      </div>
                    ) : (
                      <div className="w-0 overflow-hidden whitespace-nowrap opacity-0 pointer-events-none transition-opacity duration-120" />
                    )}
                  </button>

                  {/* Tooltip in collapsed rail state */}
                  {isRail && (
                    <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 hidden group-hover/navItem:flex items-center gap-2 px-2.5 py-1 rounded bg-ink text-canvas text-[11px] font-sans whitespace-nowrap shadow-md z-50 pointer-events-none">
                      <span>{item.label}</span>
                      {item.badgeAlert && (
                        <span className="font-mono text-[10px] text-[var(--danger)] font-bold">
                          {item.badgeAlert}
                        </span>
                      )}
                      {item.badge && (
                        <span className="font-mono text-[10px] text-canvas/70">
                          {item.badge}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>
        </div>

        {/* ── ZONE 3: Footer (Pinned, 36px rows: Settings, Help, User Block) ── */}
        <div className="shrink-0 pt-2 space-y-1">
          {/* Settings row */}
          <div className="relative group/settings">
            <button
              type="button"
              onClick={() => onNavigate("settings")}
              className={`w-full h-9 flex items-center rounded transition-colors duration-120 cursor-pointer outline-none focus-visible:ring-1 focus-visible:ring-accent ${
                currentScreen === "settings"
                  ? "bg-line/60 text-ink"
                  : "hover:bg-line/40 text-ink-2 hover:text-ink"
              }`}
            >
              <div className="w-[40px] h-9 shrink-0 flex items-center justify-center">
                <SlidersHorizontal
                  size={18}
                  strokeWidth={1.5}
                  className="text-ink-3 group-hover/settings:text-ink-2"
                />
              </div>
              {!isRail ? (
                <div className="flex-1 min-w-0 pr-2 whitespace-nowrap overflow-hidden opacity-100 transition-opacity duration-120">
                  <span className="text-[13px] font-normal truncate">Settings</span>
                </div>
              ) : (
                <div className="w-0 overflow-hidden whitespace-nowrap opacity-0 pointer-events-none" />
              )}
            </button>
            {isRail && (
              <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 hidden group-hover/settings:flex items-center px-2.5 py-1 rounded bg-ink text-canvas text-[11px] font-sans whitespace-nowrap shadow-md z-50 pointer-events-none">
                Settings
              </div>
            )}
          </div>

          {/* Help row */}
          <div className="relative group/help">
            <button
              type="button"
              onClick={onOpenShortcuts}
              className="w-full h-9 flex items-center rounded hover:bg-line/40 text-ink-2 hover:text-ink transition-colors duration-120 cursor-pointer outline-none focus-visible:ring-1 focus-visible:ring-accent"
              title={isRail ? "Help (?)" : undefined}
            >
              <div className="w-[40px] h-9 shrink-0 flex items-center justify-center">
                <CircleHelp
                  size={18}
                  strokeWidth={1.5}
                  className="text-ink-3 group-hover/help:text-ink-2"
                />
              </div>
              {!isRail ? (
                <div className="flex-1 min-w-0 pr-2 whitespace-nowrap overflow-hidden opacity-100 transition-opacity duration-120 flex items-center justify-between">
                  <span className="text-[13px] font-normal truncate">Help</span>
                  <kbd className="font-mono text-[11px] text-ink-3">?</kbd>
                </div>
              ) : (
                <div className="w-0 overflow-hidden whitespace-nowrap opacity-0 pointer-events-none" />
              )}
            </button>
            {isRail && (
              <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 hidden group-hover/help:flex items-center px-2.5 py-1 rounded bg-ink text-canvas text-[11px] font-sans whitespace-nowrap shadow-md z-50 pointer-events-none">
                Help &nbsp;<kbd className="font-mono text-[10px] text-canvas/70">?</kbd>
              </div>
            )}
          </div>

          {/* User Block */}
          <div className="relative group/user pt-1">
            <div
              className={`w-full h-10 rounded flex items-center hover:bg-line/40 transition-colors cursor-pointer ${
                isRail ? "justify-center" : "px-1.5"
              }`}
            >
              {/* 24px monogram avatar circle centered on x=28px */}
              <div className="w-6 h-6 rounded-full bg-line/60 flex items-center justify-center shrink-0">
                <span className="font-mono text-[11px] text-ink-2 font-medium">
                  {activeSigner?.name
                    ? activeSigner.name.slice(0, 2).toUpperCase()
                    : "ER"}
                </span>
              </div>

              {!isRail && (
                <div className="flex-1 min-w-0 ml-2.5 flex items-center justify-between gap-1">
                  <div className="min-w-0 flex flex-col justify-center">
                    <span className="text-[13px] font-medium text-ink leading-tight truncate">
                      {currentUser?.name || activeSigner?.name || "Dr. Evelyn Reed"}
                    </span>
                    <span className="text-[11px] font-mono text-ink-3 leading-tight truncate mt-0.5">
                      {currentUser?.role || "CUSTODIAN"}
                    </span>
                  </div>
                  {onLogout && (
                    <button
                      type="button"
                      onClick={onLogout}
                      title="Sign out"
                      className="p-1 rounded hover:bg-line/60 text-ink-3 hover:text-ink cursor-pointer"
                    >
                      <LogOut size={14} />
                    </button>
                  )}
                </div>
              )}
            </div>

            {isRail && (
              <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 hidden group-hover/user:flex flex-col px-2.5 py-1.5 rounded bg-ink text-canvas text-[11px] font-sans whitespace-nowrap shadow-md z-50 pointer-events-none">
                <span className="font-medium">
                  {activeSigner?.name || "Dr. Evelyn Reed"}
                </span>
                <span className="text-canvas/70 text-[10px]">
                  Lead Forensic Examiner
                </span>
              </div>
            )}
          </div>
        </div>
      </aside>

      {/* ── Mobile Bottom Navigation Bar (< 768px) ── */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 h-14 bg-sunken border-t border-line flex items-center justify-around z-30 px-2 select-none">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentScreen === item.id;

          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onNavigate(item.id)}
              className={`relative flex flex-col items-center justify-center py-1 px-3 rounded text-[11px] font-medium transition-colors cursor-pointer ${
                isActive ? "text-accent font-semibold" : "text-ink-3 hover:text-ink"
              }`}
            >
              <Icon size={18} strokeWidth={1.5} className="shrink-0" />
              <span className="mt-0.5 leading-tight">{item.shortLabel || item.label}</span>
              {item.badgeAlert && (
                <span className="absolute top-1 right-2 w-1.5 h-1.5 rounded-full bg-[var(--danger)]" />
              )}
            </button>
          );
        })}
      </nav>
    </>
  );
}
