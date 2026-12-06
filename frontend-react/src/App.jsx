import React from "react";
import { AppShell } from "./components/app/AppShell";
import { DashboardPage } from "./pages/DashboardPage";
import { RegistryPage } from "./pages/RegistryPage";
import { IngestPage } from "./pages/IngestPage";
import { VerifyPage } from "./pages/VerifyPage";
import { CustodiansPage } from "./pages/CustodiansPage";
import { DetailDrawer } from "./pages/DetailPage";
import { LoginPage } from "./pages/LoginPage";
import { AuditPage } from "./pages/AuditPage";
import { CommandPalette } from "./components/ui/CommandPalette";
import { ShortcutsDialog } from "./components/ui/ShortcutsDialog";
import { ToastContainer } from "./components/ui/Toast";
import { Toaster, toast } from "./components/ui/Sonner";
import { DevStateSwitcher } from "./components/app/DevStateSwitcher";
import { Dialog } from "./components/ui/Dialog";
import { API_BASE, authFetch, getAuthToken, clearAuthTokens } from "./utils";
import { MOCK_CUSTODIANS, MOCK_EVIDENCE_FILES } from "./lib/mockData";

export default function App() {
  // Parse initial URL query params
  const initialParams = new URLSearchParams(window.location.search);
  const initialScreenParam = initialParams.get("screen");
  const initialRecordParam = initialParams.get("record");
  const initialDrawerParam = initialParams.get("drawer");

  const [currentScreen, setCurrentScreen] = React.useState(
    initialScreenParam || "dashboard"
  );
  const [selectedVerifyRecordId, setSelectedVerifyRecordId] = React.useState(
    initialRecordParam || "ev-891-cctv-frame-1042"
  );
  const [custodiansDrawerOpen, setCustodiansDrawerOpen] = React.useState(
    initialScreenParam === "custodians" && initialDrawerParam === "add"
  );

  const [theme, setTheme] = React.useState("light");
  const [timeZonePreference, setTimeZonePreference] = React.useState(() => {
    return localStorage.getItem("darca_tz") || "UTC";
  });
  const [devState, setDevState] = React.useState("live"); // live | empty | loading | error | tampered

  // Data State
  const [stats, setStats] = React.useState({
    total_files: 0,
    total_records: 0,
    total_custodians: 0,
  });
  const [files, setFiles] = React.useState([]);
  const [users, setUsers] = React.useState([]);
  const [activeSigner, setActiveSigner] = React.useState(null);
  const [authUser, setAuthUser] = React.useState(null);
  const [authChecked, setAuthChecked] = React.useState(false);

  // Modals & Overlays
  const [selectedFileId, setSelectedFileId] = React.useState(
    initialDrawerParam === "detail" ? initialRecordParam : null
  );
  const [isDrawerOpen, setIsDrawerOpen] = React.useState(
    initialDrawerParam === "detail" && Boolean(initialRecordParam)
  );
  const [isCommandOpen, setIsCommandOpen] = React.useState(false);
  const [isShortcutsOpen, setIsShortcutsOpen] = React.useState(false);
  const [isResetDialogOpen, setIsResetDialogOpen] = React.useState(false);
  const [toasts, setToasts] = React.useState([]);

  // URL state synchronization
  const syncUrl = React.useCallback((screen, recordId = null, drawer = null, replace = false) => {
    try {
      const url = new URL(window.location.href);
      if (screen && screen !== "dashboard") {
        url.searchParams.set("screen", screen);
      } else {
        url.searchParams.delete("screen");
      }

      if (recordId) {
        url.searchParams.set("record", recordId);
      } else {
        url.searchParams.delete("record");
      }

      if (drawer) {
        url.searchParams.set("drawer", drawer);
      } else {
        url.searchParams.delete("drawer");
      }

      if (replace) {
        window.history.replaceState({ screen, recordId, drawer }, "", url.toString());
      } else {
        window.history.pushState({ screen, recordId, drawer }, "", url.toString());
      }
    } catch {}
  }, []);

  // Browser back / forward listener
  React.useEffect(() => {
    const handlePopState = () => {
      const params = new URLSearchParams(window.location.search);
      const scr = params.get("screen") || "dashboard";
      const rec = params.get("record");
      const drw = params.get("drawer");

      setCurrentScreen(scr);
      if (rec) setSelectedVerifyRecordId(rec);

      if (drw === "detail" && rec) {
        setSelectedFileId(rec);
        setIsDrawerOpen(true);
      } else {
        setIsDrawerOpen(false);
        setSelectedFileId(null);
      }

      setCustodiansDrawerOpen(scr === "custodians" && drw === "add");
      setIsShortcutsOpen(false);
      setIsCommandOpen(false);
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  // Theme Initializer — default is light
  React.useEffect(() => {
    const savedTheme = localStorage.getItem("darca_theme") || "light";
    setTheme(savedTheme);
    document.documentElement.setAttribute("data-theme", savedTheme);
  }, []);

  const handleToggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    localStorage.setItem("darca_theme", next);
    document.documentElement.setAttribute("data-theme", next);
  };

  const handleToggleTimeZone = () => {
    const next = timeZonePreference === "UTC" ? "Local" : "UTC";
    setTimeZonePreference(next);
    localStorage.setItem("darca_tz", next);
    addToast(`Timestamps set to ${next}`, "info");
  };

  // Toast Notifier
  const addToast = React.useCallback((message, type = "info", undoable = false) => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type, undoable }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3800);

    try {
      if (type === "success") toast.success(message);
      else if (type === "error") toast.error(message);
      else if (type === "warning") toast.warning(message);
      else toast(message);
    } catch {}
  }, []);

  const handleDismissToast = (id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  // Screen Navigation handler
  const handleNavigate = (screen, options = {}) => {
    setCurrentScreen(screen);
    setIsDrawerOpen(false);

    if (screen === "verify" && options.record) {
      setSelectedVerifyRecordId(options.record);
      syncUrl(screen, options.record);
    } else if (screen === "custodians" && options.drawer === "add") {
      setCustodiansDrawerOpen(true);
      syncUrl(screen, null, "add");
    } else {
      setCustodiansDrawerOpen(false);
      syncUrl(screen);
    }
  };

  // Global Keyboard listener: "?" shortcuts, "g o / g r / g t / g c", "/" search
  React.useEffect(() => {
    let lastKey = "";
    let keyTimeout = null;

    const handleGlobalKeyDown = (e) => {
      const activeEl = document.activeElement;
      const isInput =
        activeEl?.tagName === "INPUT" ||
        activeEl?.tagName === "TEXTAREA" ||
        activeEl?.tagName === "SELECT" ||
        activeEl?.isContentEditable;

      if (isInput) return;

      // Question mark opens shortcuts
      if (e.key === "?") {
        e.preventDefault();
        setIsShortcutsOpen((prev) => !prev);
        return;
      }

      // Slash focuses filter
      if (e.key === "/") {
        e.preventDefault();
        const searchInput = document.querySelector(
          'input[placeholder*="Filter"], input[placeholder*="Search"]'
        );
        searchInput?.focus();
        return;
      }

      // Two-key navigation chords: g o, g r, g t, g c
      if (lastKey === "g") {
        if (e.key === "o") {
          e.preventDefault();
          handleNavigate("dashboard");
        } else if (e.key === "r") {
          e.preventDefault();
          handleNavigate("registry");
        } else if (e.key === "t") {
          e.preventDefault();
          handleNavigate("verify");
        } else if (e.key === "c") {
          e.preventDefault();
          handleNavigate("custodians");
        }
        lastKey = "";
        clearTimeout(keyTimeout);
        return;
      }

      if (e.key === "g") {
        lastKey = "g";
        keyTimeout = setTimeout(() => {
          lastKey = "";
        }, 800);
      }
    };

    window.addEventListener("keydown", handleGlobalKeyDown);
    return () => {
      window.removeEventListener("keydown", handleGlobalKeyDown);
      if (keyTimeout) clearTimeout(keyTimeout);
    };
  }, [handleNavigate]);

  // Data Loading from authenticated backend
  const loadData = React.useCallback(async () => {
    if (!getAuthToken()) return;
    try {
      const [statsRes, usersRes, filesRes] = await Promise.all([
        authFetch(`${API_BASE}/stats`).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        authFetch(`${API_BASE}/users`).then((r) => (r.ok ? r.json() : [])).catch(() => []),
        authFetch(`${API_BASE}/files`).then((r) => (r.ok ? r.json() : [])).catch(() => []),
      ]);

      if (statsRes) setStats(statsRes);

      const normUsers = Array.isArray(usersRes) && usersRes.length > 0
        ? usersRes.map((u) => ({ ...u, user_id: u.user_id || u.id }))
        : [];
      if (normUsers.length > 0) {
        setUsers(normUsers);
      }

      const normFiles = Array.isArray(filesRes)
        ? filesRes.map((f) => ({ ...f, file_id: f.file_id || f.id }))
        : [];
      setFiles(normFiles);
    } catch {
      // Keep current state on transient failure
    }
  }, []);

  React.useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setAuthChecked(true);
      return;
    }
    authFetch(`${API_BASE}/auth/me`)
      .then((r) => (r.ok ? r.json() : null))
      .then((user) => {
        if (user && user.id) {
          setAuthUser(user);
          setActiveSigner({ ...user, user_id: user.id });
          loadData();
        } else {
          clearAuthTokens();
        }
      })
      .catch(() => clearAuthTokens())
      .finally(() => setAuthChecked(true));
  }, [loadData]);

  const handleAuthSuccess = (user) => {
    setAuthUser(user);
    setActiveSigner({ ...user, user_id: user.id || user.user_id });
    setAuthChecked(true);
    loadData();
  };

  const handleLogout = async () => {
    try {
      await authFetch(`${API_BASE}/auth/logout`, { method: "POST" });
    } catch {}
    clearAuthTokens();
    setAuthUser(null);
    setFiles([]);
    setUsers([]);
    addToast("Signed out of DARCA (session token revoked)", "info");
  };

  const handleSelectFile = (fileId) => {
    setSelectedFileId(fileId);
    setIsDrawerOpen(true);
    syncUrl(currentScreen, fileId, "detail");
  };

  const handleCloseDrawer = () => {
    setIsDrawerOpen(false);
    setSelectedFileId(null);
    syncUrl(currentScreen);
  };

  const handleResetConfirm = async () => {
    try {
      const res = await authFetch(`${API_BASE}/reset`, { method: "POST" }).then((r) => r.json());
      if (res.success) {
        addToast("Database purged. System reset complete.", "success");
        loadData();
      } else if (res.error) {
        addToast(res.error, "error");
      }
    } catch {
      addToast("System reset failed", "error");
    }
  };

  if (!authChecked) {
    return <div className="min-h-screen bg-canvas flex items-center justify-center text-ink-3 text-[13px]">Checking session...</div>;
  }

  if (!authUser) {
    return (
      <>
        <LoginPage onAuthSuccess={handleAuthSuccess} onAddToast={addToast} />
        <ToastContainer toasts={toasts} onDismiss={handleDismissToast} />
        <Toaster position="bottom-right" richColors />
      </>
    );
  }

  return (
    <div className="app-root">
      <AppShell
        currentScreen={currentScreen}
        onNavigate={handleNavigate}
        activeSigner={activeSigner}
        currentUser={authUser}
        onLogout={handleLogout}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onOpenCommand={() => setIsCommandOpen(true)}
        onOpenShortcuts={() => setIsShortcutsOpen(true)}
        onReset={() => setIsResetDialogOpen(true)}
        devState={devState}
        custodiansCount={users.length}
        filesCount={files.length}
        flaggedCount={files.filter((f) => f.chain_status === "TAMPERED").length}
      >
        {currentScreen === "dashboard" && (
          <DashboardPage
            stats={stats}
            files={files}
            users={users}
            currentUser={authUser}
            onNavigate={handleNavigate}
            onSelectFile={handleSelectFile}
            devState={devState}
            onRefresh={loadData}
          />
        )}

        {currentScreen === "registry" && (
          <RegistryPage
            files={files}
            onSelectFile={handleSelectFile}
            onNavigate={handleNavigate}
            devState={devState}
            onAddToast={addToast}
          />
        )}

        {currentScreen === "ingest" && (
          <IngestPage
            users={users}
            activeSigner={activeSigner}
            onAddToast={addToast}
            onNavigate={handleNavigate}
            onFileIngested={loadData}
          />
        )}

        {currentScreen === "verify" && (
          <VerifyPage
            files={files}
            onAddToast={addToast}
            devState={devState}
            selectedRecordId={selectedVerifyRecordId}
            onSelectRecordId={(id) => {
              setSelectedVerifyRecordId(id);
              syncUrl("verify", id);
            }}
          />
        )}

        {currentScreen === "custodians" && (
          <CustodiansPage
            users={users}
            activeSigner={activeSigner}
            onSetActiveSigner={(u) => {
              setActiveSigner(u);
              addToast(`Active signer changed to ${u.name}`, "info");
            }}
            onRefresh={loadData}
            onAddToast={addToast}
            isAdmin={authUser?.role === "ADMIN"}
            initialDrawerOpen={custodiansDrawerOpen}
          />
        )}

        {(currentScreen === "audit" || currentScreen === "settings") && (
          <AuditPage
            currentUser={authUser}
            users={users}
            onAddToast={addToast}
          />
        )}
      </AppShell>

      {/* Floating Dev State Switcher — Visible only on ?dev=1 or Shift+D */}
      <DevStateSwitcher
        currentState={devState}
        onStateChange={(st) => {
          setDevState(st);
          addToast(`Dev state: ${st}`, "info");
        }}
      />

      {/* Detail Drawer */}
      <DetailDrawer
        isOpen={isDrawerOpen}
        onClose={handleCloseDrawer}
        fileId={selectedFileId}
        files={files}
        users={users}
        activeSigner={activeSigner}
        onAddToast={addToast}
        onHopCommitted={loadData}
        timeZonePreference={timeZonePreference}
        onToggleTimeZone={handleToggleTimeZone}
      />

      {/* Command Palette */}
      <CommandPalette
        isOpen={isCommandOpen}
        onClose={() => setIsCommandOpen(false)}
        onNavigate={handleNavigate}
        onSelectFile={handleSelectFile}
        onAction={(act) => {
          if (act === "reset") setIsResetDialogOpen(true);
          if (act === "export-report") {
            addToast("Exporting certified court dossier...", "info");
            setTimeout(() => {
              addToast("Court dossier exported (court-report-CR-2026-891.pdf)", "success");
            }, 600);
          }
        }}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        files={files}
        timeZonePreference={timeZonePreference}
        onToggleTimeZone={handleToggleTimeZone}
      />

      {/* Keyboard Shortcuts Reference Dialog */}
      <ShortcutsDialog
        isOpen={isShortcutsOpen}
        onClose={() => setIsShortcutsOpen(false)}
      />

      {/* Confirmation Dialog */}
      <Dialog
        isOpen={isResetDialogOpen}
        onClose={() => setIsResetDialogOpen(false)}
        title="Reset system database?"
        description="This action permanently removes all custody records, certified files, and custodian identities from the SQLite database."
        confirmLabel="Purge database"
        confirmVariant="danger"
        onConfirm={handleResetConfirm}
      />

      {/* Quiet Toasts & Modern Sonner Notifications */}
      <ToastContainer
        toasts={toasts}
        onDismiss={handleDismissToast}
        onUndo={() => addToast("Action undone", "info")}
      />
      <Toaster position="bottom-right" richColors />
    </div>
  );
}
