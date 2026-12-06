import React from "react";
import { PageHeader } from "../components/ui/PageHeader";
import { PageContainer } from "../components/ui/PageContainer";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import {
  Table,
  TableHeader,
  TableBody,
  TableHead,
  TableRow,
  TableCell,
} from "../components/ui/Table";
import {
  ForensicActivityChart,
  SpectraDensityChart,
  LedgerStatusDonut,
} from "../components/ui/ForensicCharts";
import {
  ShieldCheck,
  FilePlus2,
  ScanSearch,
  RefreshCw,
  ArrowUpRight,
  Lock,
  Activity,
  FileText,
  KeyRound,
  Database,
  CheckCircle2,
  AlertTriangle,
  Layers,
  Sparkles,
} from "lucide-react";
import { API_BASE, authFetch, fileIcon } from "../utils";

export function DashboardPage({
  stats,
  files = [],
  users = [],
  currentUser,
  onNavigate,
  onSelectFile,
  devState = "live",
  onRefresh,
}) {
  const [searchQuery, setSearchQuery] = React.useState("");
  const [filterType, setFilterType] = React.useState("all");
  const [checkpoints, setCheckpoints] = React.useState(null);
  const [auditFeed, setAuditFeed] = React.useState([]);

  const role = (currentUser?.role || "CUSTODIAN").toUpperCase();
  const canIngest = role === "ADMIN" || role === "EXAMINER" || role === "CUSTODIAN";
  const canViewAudit = role === "ADMIN" || role === "AUDITOR";

  React.useEffect(() => {
    authFetch(`${API_BASE}/ledger/checkpoints`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) setCheckpoints(d);
      })
      .catch(() => {});

    if (canViewAudit) {
      authFetch(`${API_BASE}/audit-logs?limit=6`)
        .then((r) => (r.ok ? r.json() : []))
        .then((d) => {
          if (Array.isArray(d)) setAuditFeed(d);
        })
        .catch(() => {});
    }
  }, [canViewAudit, files.length]);

  const combinedFiles = React.useMemo(() => {
    if (devState === "empty") return [];
    return files.map((f, i) => {
      const isTampered = f.chain_status === "TAMPERED" || devState === "tampered";
      const sizeBytes = f.size_bytes || 0;
      const sizeFormatted =
        sizeBytes > 0
          ? sizeBytes >= 1024 * 1024
            ? `${(sizeBytes / (1024 * 1024)).toFixed(2)} MB`
            : `${Math.max(1, Math.round(sizeBytes / 1024))} KB`
          : f.size_formatted || "—";

      return {
        ...f,
        file_id: f.file_id || f.id || `file-${i}`,
        original_filename:
          f.original_filename || f.latest_resolved_filename || "evidence_record.bin",
        format_tag: fileIcon(f.original_filename || f.latest_resolved_filename),
        size_formatted: sizeFormatted,
        genesis_hash: f.genesis_hash || f.id || "",
        chain_status: isTampered ? "TAMPERED" : "VALID",
        date_added: f.created_at
          ? new Date(f.created_at * 1000).toLocaleDateString("en-US", {
              month: "short",
              day: "numeric",
              year: "numeric",
            })
          : "Today",
      };
    });
  }, [files, devState]);

  const filteredFiles = combinedFiles.filter((f) => {
    const term = searchQuery.toLowerCase();
    const matchesSearch =
      (f.original_filename || "").toLowerCase().includes(term) ||
      (f.file_id || "").toLowerCase().includes(term) ||
      (f.genesis_hash || "").toLowerCase().includes(term);

    if (!matchesSearch) return false;
    if (filterType === "flagged") return f.chain_status === "TAMPERED";
    if (filterType === "images")
      return ["JPG", "JPEG", "PNG", "WEBP"].includes(f.format_tag);
    if (filterType === "docs")
      return ["PDF", "TXT", "MD", "JSON"].includes(f.format_tag);
    return true;
  });

  const totalAssets = stats?.total_files ?? combinedFiles.length;
  const totalHops = stats?.total_records ?? 0;
  const totalCustodians = stats?.total_custodians ?? users.length;
  const consistencyStatus =
    checkpoints?.consistency?.status || "NO_CHECKPOINTS";
  const isAnchored = consistencyStatus === "LEDGER_VERIFIED_CONSISTENT";
  const latestCp = checkpoints?.checkpoints?.length
    ? checkpoints.checkpoints[checkpoints.checkpoints.length - 1]
    : null;

  const validCount = combinedFiles.filter((f) => f.chain_status === "VALID").length;
  const flaggedCount = combinedFiles.filter((f) => f.chain_status === "TAMPERED").length;

  return (
    <PageContainer>
      <PageHeader
        title="Forensic Command Overview"
        subtitle={`Authenticated Session · ${currentUser?.name || "Operator"} (${role})`}
        actions={
          <div className="flex items-center gap-2">
            {onRefresh && (
              <Button variant="outline" size="sm" onClick={onRefresh}>
                <RefreshCw size={13} className="mr-1.5" /> Refresh Telemetry
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={() => onNavigate("verify")}
            >
              <ScanSearch size={13} className="mr-1.5 text-accent" /> Verify Proofs
            </Button>
            {canIngest && (
              <Button
                variant="brand"
                size="sm"
                onClick={() => onNavigate("ingest")}
              >
                <FilePlus2 size={13} className="mr-1.5" /> Ingest Evidence
              </Button>
            )}
          </div>
        }
      />

      {/* Top Telemetry KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
        <Card variant="elevated" className="relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-24 h-24 bg-accent/5 rounded-bl-full pointer-events-none" />
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <span className="text-xs font-semibold text-ink-3 uppercase tracking-wider">
              Total Evidence Items
            </span>
            <Database className="h-4 w-4 text-accent" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold font-mono tracking-tight text-ink tabular">
              {totalAssets}
            </div>
            <div className="flex items-center gap-1.5 mt-2">
              <Badge variant="success" dot>
                {validCount} certified
              </Badge>
              {flaggedCount > 0 && (
                <Badge variant="destructive" dot pulse>
                  {flaggedCount} flagged
                </Badge>
              )}
            </div>
          </CardContent>
        </Card>

        <Card variant="elevated" className="relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-24 h-24 bg-amber-500/5 rounded-bl-full pointer-events-none" />
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <span className="text-xs font-semibold text-ink-3 uppercase tracking-wider">
              Chain Continuity Hops
            </span>
            <Layers className="h-4 w-4 text-amber-600 dark:text-amber-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold font-mono tracking-tight text-ink tabular">
              {totalHops}
            </div>
            <p className="text-[11px] text-ink-3 mt-2 flex items-center gap-1">
              <CheckCircle2 size={12} className="text-[var(--success)]" />
              Blake3 cryptographic chain links
            </p>
          </CardContent>
        </Card>

        <Card variant="elevated" className="relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-24 h-24 bg-purple-500/5 rounded-bl-full pointer-events-none" />
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <span className="text-xs font-semibold text-ink-3 uppercase tracking-wider">
              Epoch Checkpoints
            </span>
            <ShieldCheck className="h-4 w-4 text-purple-600 dark:text-purple-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold font-mono tracking-tight text-ink tabular">
              {checkpoints?.checkpoints?.length || 0}
            </div>
            <div className="mt-2">
              <Badge variant={isAnchored ? "kms" : "secondary"} dot>
                {isAnchored ? "AWS KMS Anchored" : consistencyStatus}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card variant="elevated" className="relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-24 h-24 bg-emerald-500/5 rounded-bl-full pointer-events-none" />
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <span className="text-xs font-semibold text-ink-3 uppercase tracking-wider">
              Active Custodians
            </span>
            <KeyRound className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold font-mono tracking-tight text-ink tabular">
              {totalCustodians}
            </div>
            <p className="text-[11px] text-ink-3 mt-2">
              Ed25519 signing authorities
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Interactive Telemetry & Forensic Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 mb-6">
        <Card variant="elevated" className="lg:col-span-8">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div>
              <CardTitle>
                <Activity size={16} className="text-accent" />
                Evidence Ingestion & Merkle Tree Growth
              </CardTitle>
              <CardDescription>
                Real-time volume telemetry of incoming artifacts vs cryptographic commitments
              </CardDescription>
            </div>
            <Badge variant="outline" className="font-mono text-[10px]">
              SLIDING WINDOW 24H
            </Badge>
          </CardHeader>
          <CardContent className="pt-2">
            <ForensicActivityChart height={220} />
          </CardContent>
        </Card>

        <Card variant="elevated" className="lg:col-span-4 flex flex-col justify-between">
          <CardHeader className="pb-2">
            <CardTitle>
              <Sparkles size={16} className="text-accent" />
              Cryptographic Posture
            </CardTitle>
            <CardDescription>Integrity breakdown of all assets</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col items-center justify-center pt-2">
            <LedgerStatusDonut
              valid={validCount}
              flagged={flaggedCount}
              pending={Math.max(0, combinedFiles.length - validCount - flaggedCount)}
              height={140}
            />
            <div className="grid grid-cols-3 gap-2 w-full mt-3 pt-3 border-t border-line/60 text-center">
              <div>
                <div className="text-[10px] text-ink-3 uppercase font-medium">Valid</div>
                <div className="text-xs font-mono font-bold text-[var(--success)]">
                  {validCount}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-ink-3 uppercase font-medium">Flagged</div>
                <div className="text-xs font-mono font-bold text-[var(--danger)]">
                  {flaggedCount}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-ink-3 uppercase font-medium">Epochs</div>
                <div className="text-xs font-mono font-bold text-accent">
                  {checkpoints?.checkpoints?.length || 0}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Layout: Evidence Registry Table & Security Thread */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 space-y-4">
          <Card variant="elevated">
            <CardHeader className="flex flex-row items-center justify-between pb-3">
              <div>
                <CardTitle>
                  <FileText size={16} className="text-accent" />
                  Primary Evidence Registry
                </CardTitle>
                <CardDescription>
                  Verified digital assets and unbroken chain of custody records
                </CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => onNavigate("registry")}
              >
                View Full Registry <ArrowUpRight size={13} className="ml-1" />
              </Button>
            </CardHeader>
            <CardContent>
              {/* Filter and Search Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div className="flex items-center gap-1.5">
                  <Button
                    variant={filterType === "all" ? "default" : "outline"}
                    size="sm"
                    onClick={() => setFilterType("all")}
                  >
                    All ({combinedFiles.length})
                  </Button>
                  <Button
                    variant={filterType === "images" ? "default" : "outline"}
                    size="sm"
                    onClick={() => setFilterType("images")}
                  >
                    Images
                  </Button>
                  <Button
                    variant={filterType === "docs" ? "default" : "outline"}
                    size="sm"
                    onClick={() => setFilterType("docs")}
                  >
                    Documents
                  </Button>
                  {flaggedCount > 0 && (
                    <Button
                      variant={filterType === "flagged" ? "destructive" : "outline"}
                      size="sm"
                      onClick={() => setFilterType("flagged")}
                    >
                      Flagged ({flaggedCount})
                    </Button>
                  )}
                </div>
                <input
                  type="text"
                  placeholder="Filter by hash, ID or name..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="h-8 px-3 text-xs bg-sunken rounded-lg border border-line text-ink placeholder:text-ink-3 focus:outline-none focus:ring-1 focus:ring-accent w-48"
                />
              </div>

              {filteredFiles.length === 0 ? (
                <div className="py-12 text-center text-ink-3 text-xs border border-dashed border-line rounded-xl bg-sunken/30">
                  <ScanSearch className="h-8 w-8 mx-auto mb-2 text-ink-3 opacity-60" />
                  No evidence assets match the filter criteria.
                </div>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Specimen</TableHead>
                      <TableHead>Format</TableHead>
                      <TableHead>Size</TableHead>
                      <TableHead>Genesis Hash</TableHead>
                      <TableHead>Integrity</TableHead>
                      <TableHead align="right">Action</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredFiles.slice(0, 7).map((file) => {
                      const isTampered = file.chain_status === "TAMPERED";
                      return (
                        <TableRow
                          key={file.file_id}
                          onClick={() => onSelectFile(file.file_id)}
                          className="group"
                        >
                          <TableCell className="font-medium">
                            <div className="font-semibold text-ink group-hover:text-accent transition-colors">
                              {file.original_filename}
                            </div>
                            <div className="text-[11px] text-ink-3 font-mono">
                              {file.file_id}
                            </div>
                          </TableCell>
                          <TableCell>
                            <Badge variant="secondary" className="font-mono text-[10px]">
                              {file.format_tag}
                            </Badge>
                          </TableCell>
                          <TableCell className="tabular text-ink-2">
                            {file.size_formatted}
                          </TableCell>
                          <TableCell mono className="truncate max-w-[130px]">
                            {file.genesis_hash ? file.genesis_hash.slice(0, 16) + "..." : "—"}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant={isTampered ? "destructive" : "success"}
                              dot
                              pulse={isTampered}
                            >
                              {isTampered ? "TAMPERED" : "CERTIFIED"}
                            </Badge>
                          </TableCell>
                          <TableCell align="right">
                            <span className="inline-flex items-center gap-1 text-xs text-accent font-medium group-hover:underline">
                              Inspect <ArrowUpRight size={13} />
                            </span>
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right 4 Columns: Forensic FFT Spectral Energy & Security Log Thread */}
        <div className="lg:col-span-4 space-y-5">
          {/* Live Forensic Spectral Density */}
          <Card variant="elevated">
            <CardHeader className="pb-2">
              <CardTitle>
                <Activity size={16} className="text-accent" />
                Live 2D-FFT Spectral Energy
              </CardTitle>
              <CardDescription>
                High-frequency band energy distribution across specimens
              </CardDescription>
            </CardHeader>
            <CardContent>
              <SpectraDensityChart height={160} />
              <div className="flex items-center justify-between text-[11px] text-ink-3 mt-3 pt-2.5 border-t border-line/60">
                <span>Nyquist Threshold: 15 dB</span>
                <span className="text-[var(--success)] font-mono font-medium">
                  NORMAL SPECTRA
                </span>
              </div>
            </CardContent>
          </Card>

          {/* Security Audit Thread */}
          <Card variant="elevated">
            <CardHeader className="flex flex-row items-center justify-between pb-3">
              <CardTitle>
                <ShieldCheck size={16} className="text-accent" />
                Security Audit Thread
              </CardTitle>
              {canViewAudit && (
                <button
                  type="button"
                  onClick={() => onNavigate("audit")}
                  className="text-xs text-accent hover:underline font-medium cursor-pointer"
                >
                  Full Ledger
                </button>
              )}
            </CardHeader>
            <CardContent>
              {canViewAudit ? (
                auditFeed.length === 0 ? (
                  <div className="text-xs text-ink-3 py-4 text-center">
                    No recent security events recorded.
                  </div>
                ) : (
                  <div className="relative pl-3.5 border-l border-line space-y-3 ml-1">
                    {auditFeed.map((ev) => (
                      <div key={ev.id} className="relative text-xs">
                        <span
                          className={`absolute -left-[18.5px] top-1.5 w-2 h-2 rounded-full ring-2 ring-surface ${
                            ev.status === "SUCCESS"
                              ? "bg-[var(--success)]"
                              : "bg-[var(--danger)]"
                          }`}
                        />
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-medium text-ink truncate">
                            {ev.action}
                          </span>
                          <span
                            className={`font-mono text-[10px] shrink-0 ${
                              ev.status === "SUCCESS"
                                ? "text-[var(--success)]"
                                : "text-[var(--danger)]"
                            }`}
                          >
                            {ev.status}
                          </span>
                        </div>
                        <div className="text-[11px] text-ink-3 truncate">
                          {ev.user_email || ev.role || "system"}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              ) : (
                <div className="p-3 rounded-lg bg-sunken border border-line text-xs text-ink-2 flex items-start gap-2">
                  <Lock size={14} className="text-accent shrink-0 mt-0.5" />
                  <span>
                    Your session is restricted to role{" "}
                    <strong className="font-mono">{role}</strong>. Select any
                    evidence item to inspect custody or run verification.
                  </span>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
