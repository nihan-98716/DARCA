import React from "react";
import {
  ShieldCheck,
  FileCheck,
  FolderPlus,
  UserPlus,
  RefreshCw,
  Lock,
  Key,
  Globe,
  CheckCircle2,
  AlertTriangle,
  Layers,
} from "lucide-react";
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
  TableRow,
  TableHead,
  TableCell,
} from "../components/ui/Table";
import { Input } from "../components/ui/Input";
import { Select } from "../components/ui/Select";
import { API_BASE, authFetch } from "../utils";

export function AuditPage({ currentUser, users = [], onAddToast }) {
  const role = (currentUser?.role || "").toUpperCase();
  const canCheckpoint = role === "ADMIN" || role === "AUDITOR";
  const canViewAudit = role === "ADMIN" || role === "AUDITOR";
  const canManageCases = role === "ADMIN" || role === "EXAMINER";

  const [checkpointsData, setCheckpointsData] = React.useState(null);
  const [auditLogs, setAuditLogs] = React.useState([]);
  const [cases, setCases] = React.useState([]);
  const [caseTitle, setCaseTitle] = React.useState("");
  const [caseDesc, setCaseDesc] = React.useState("");
  const [assignCaseId, setAssignCaseId] = React.useState("");
  const [assignUserId, setAssignUserId] = React.useState("");
  const [webhookUrl, setWebhookUrl] = React.useState("");
  const [mfaSecret, setMfaSecret] = React.useState("");
  const [mfaCode, setMfaCode] = React.useState("");
  const [busy, setBusy] = React.useState(false);

  const loadAll = React.useCallback(async () => {
    try {
      const cpRes = await authFetch(`${API_BASE}/ledger/checkpoints`).then((r) =>
        r.json()
      );
      setCheckpointsData(cpRes);

      const casesRes = await authFetch(`${API_BASE}/cases`).then((r) =>
        r.json()
      );
      if (Array.isArray(casesRes)) {
        setCases(casesRes);
        if (casesRes.length > 0 && !assignCaseId) setAssignCaseId(casesRes[0].id);
      }

      if (canViewAudit) {
        const logsRes = await authFetch(`${API_BASE}/audit-logs?limit=50`).then(
          (r) => r.json()
        );
        if (Array.isArray(logsRes)) setAuditLogs(logsRes);
      }
    } catch {}
  }, [canViewAudit, assignCaseId]);

  React.useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateCheckpoint = async () => {
    setBusy(true);
    try {
      const resp = await authFetch(`${API_BASE}/ledger/checkpoint`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request_tsa: false }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Failed to create checkpoint");
      if (onAddToast)
        onAddToast(`Created Epoch ${data.checkpoint.epoch} checkpoint`, "success");
      loadAll();
    } catch (err) {
      if (onAddToast) onAddToast(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateCase = async (e) => {
    e.preventDefault();
    if (!caseTitle.trim()) return;
    try {
      const resp = await authFetch(`${API_BASE}/cases`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: caseTitle.trim(),
          description: caseDesc.trim(),
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Failed to create case");
      setCaseTitle("");
      setCaseDesc("");
      if (onAddToast) onAddToast(`Case "${data.case.title}" created`, "success");
      loadAll();
    } catch (err) {
      if (onAddToast) onAddToast(err.message, "error");
    }
  };

  const handleAssignCase = async (e) => {
    e.preventDefault();
    if (!assignCaseId || !assignUserId) return;
    try {
      const resp = await authFetch(
        `${API_BASE}/cases/${assignCaseId}/assign`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: assignUserId }),
        }
      );
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Assignment failed");
      if (onAddToast) onAddToast("User assigned to case", "success");
      loadAll();
    } catch (err) {
      if (onAddToast) onAddToast(err.message, "error");
    }
  };

  const handleSetupMFA = async () => {
    try {
      const resp = await authFetch(`${API_BASE}/auth/mfa/setup`, {
        method: "POST",
      });
      const data = await resp.json();
      if (resp.ok) {
        setMfaSecret(data.secret);
        if (onAddToast) onAddToast("MFA Secret generated", "info");
      }
    } catch (err) {
      if (onAddToast) onAddToast("Failed to initiate MFA setup", "error");
    }
  };

  const consistency = checkpointsData?.consistency || {};
  const isConsistent = consistency.status === "LEDGER_VERIFIED_CONSISTENT";

  return (
    <PageContainer>
      <PageHeader
        title="Ledger Integrity & Security Audit"
        subtitle={`Epoch Merkle Witnessing · Compliance Certification · Role: ${role}`}
        actions={
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={loadAll}>
              <RefreshCw size={13} className="mr-1.5" /> Refresh
            </Button>
            {canCheckpoint && (
              <Button
                variant="brand"
                size="sm"
                loading={busy}
                onClick={handleCreateCheckpoint}
              >
                <ShieldCheck size={14} className="mr-1.5" />
                Seal Epoch Checkpoint
              </Button>
            )}
          </div>
        }
      />

      {/* Cryptographic Ledger Status Banner */}
      <Card
        variant={isConsistent ? "accent" : "elevated"}
        className="mb-6 border-l-4 border-l-accent"
      >
        <CardContent className="p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-accent-tint text-accent">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-semibold text-ink">
                  Blake3 Ledger Continuity Engine
                </h3>
                <Badge variant={isConsistent ? "success" : "warning"} dot pulse={!isConsistent}>
                  {consistency.status || "NO_CHECKPOINTS"}
                </Badge>
              </div>
              <p className="text-xs text-ink-3 mt-0.5">
                {consistency.uncommitted_records !== undefined
                  ? `${consistency.uncommitted_records} uncommitted records in buffer across ${checkpointsData?.checkpoints?.length || 0} sealed epochs.`
                  : "Ledger status pending checkpoint evaluation."}
              </p>
            </div>
          </div>
          {canCheckpoint && (
            <Button
              variant="outline"
              size="sm"
              loading={busy}
              onClick={handleCreateCheckpoint}
            >
              Commit Buffer to Merkle Root
            </Button>
          )}
        </CardContent>
      </Card>

      {/* Grid: Checkpoints, Cases & Security */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mb-6">
        {/* Epoch Checkpoints Timeline */}
        <Card variant="elevated">
          <CardHeader className="pb-3">
            <CardTitle>
              <Layers className="h-4 w-4 text-accent" />
              Epoch Checkpoints & Signatures
            </CardTitle>
            <CardDescription>
              Detached cryptographic root anchors signed by Ed25519 or AWS KMS
            </CardDescription>
          </CardHeader>
          <CardContent>
            {checkpointsData?.checkpoints?.length === 0 ? (
              <div className="py-8 text-center text-xs text-ink-3 border border-dashed border-line rounded-lg">
                No checkpoints sealed yet. Use "Seal Epoch Checkpoint" to commit unsealed blocks.
              </div>
            ) : (
              <div className="space-y-3 max-h-[300px] overflow-y-auto pr-1">
                {checkpointsData?.checkpoints?.map((cp) => (
                  <div
                    key={cp.epoch}
                    className="p-3 rounded-lg border border-line bg-sunken/40 space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-xs text-ink">
                          Epoch #{cp.epoch}
                        </span>
                        <Badge variant="outline" className="text-[10px] font-mono">
                          {cp.record_count} Records
                        </Badge>
                      </div>
                      <Badge
                        variant={cp.signature?.startsWith("kms:") ? "kms" : "secondary"}
                        dot
                      >
                        {cp.signature?.startsWith("kms:") ? "AWS KMS" : "Ed25519"}
                      </Badge>
                    </div>
                    <div className="text-[11px] font-mono text-ink-2 truncate">
                      Root: {cp.merkle_root}
                    </div>
                    <div className="text-[10px] text-ink-3">
                      Sealed: {cp.timestamp_utc ? new Date(cp.timestamp_utc).toLocaleString("en-IN") : (cp.sealed_at ? new Date(cp.sealed_at * 1000).toLocaleString("en-IN") : "—")}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Security Controls: TOTP & SIEM Webhooks */}
        <div className="space-y-5">
          <Card variant="elevated">
            <CardHeader className="pb-3">
              <CardTitle>
                <Key className="h-4 w-4 text-accent" />
                Two-Factor TOTP Authenticator
              </CardTitle>
              <CardDescription>
                RFC 6238 time-based one-time password security for operator accounts
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!mfaSecret ? (
                <div className="flex items-center justify-between">
                  <span className="text-xs text-ink-3">
                    Enhance your custody signing identity with TOTP MFA.
                  </span>
                  <Button variant="outline" size="sm" onClick={handleSetupMFA}>
                    Setup MFA Key
                  </Button>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="p-2.5 rounded bg-sunken border border-line font-mono text-xs text-ink break-all">
                    Secret: {mfaSecret}
                  </div>
                  <div className="flex gap-2">
                    <Input
                      placeholder="Enter 6-digit TOTP code"
                      value={mfaCode}
                      onChange={(e) => setMfaCode(e.target.value)}
                    />
                    <Button
                      variant="brand"
                      size="sm"
                      onClick={async () => {
                        const r = await authFetch(`${API_BASE}/auth/mfa/verify`, {
                          method: "POST",
                          headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({ token: mfaCode }),
                        });
                        const d = await r.json();
                        if (r.ok) {
                          if (onAddToast) onAddToast("MFA successfully enabled", "success");
                          setMfaSecret("");
                          setMfaCode("");
                        } else if (onAddToast) {
                          onAddToast(d.error || "Invalid TOTP code", "error");
                        }
                      }}
                    >
                      Verify
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {role === "ADMIN" && (
            <Card variant="elevated">
              <CardHeader className="pb-3">
                <CardTitle>
                  <Globe className="h-4 w-4 text-accent" />
                  SIEM Security Webhooks
                </CardTitle>
                <CardDescription>
                  Real-time webhook dispatch on TAMPERED, KEY_REVOKED, or ROLLBACK events
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form
                  className="flex gap-2"
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!webhookUrl.trim()) return;
                    const r = await authFetch(`${API_BASE}/webhooks`, {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ url: webhookUrl.trim() }),
                    });
                    const d = await r.json();
                    if (r.ok) {
                      setWebhookUrl("");
                      if (onAddToast) onAddToast("SIEM webhook registered", "success");
                    } else if (onAddToast) {
                      onAddToast(d.error || "Webhook registration failed", "error");
                    }
                  }}
                >
                  <Input
                    placeholder="https://siem.enterprise.corp/events"
                    value={webhookUrl}
                    onChange={(e) => setWebhookUrl(e.target.value)}
                  />
                  <Button type="submit" size="sm" variant="outline">
                    Register
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      {/* Case Management (Examiner & Admin) */}
      {canManageCases && (
        <Card variant="elevated" className="mb-6">
          <CardHeader className="pb-3">
            <CardTitle>
              <FolderPlus className="h-4 w-4 text-accent" />
              Forensic Case Containers
            </CardTitle>
            <CardDescription>
              Tenant-scoped investigation boundaries and custodian assignment
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <form onSubmit={handleCreateCase} className="space-y-3">
                <Input
                  label="New Case Reference Title"
                  placeholder="e.g. Investigation Case CR-2026-904"
                  value={caseTitle}
                  onChange={(e) => setCaseTitle(e.target.value)}
                />
                <Input
                  label="Case Description & Parameters"
                  placeholder="Brief summary of the forensic investigation..."
                  value={caseDesc}
                  onChange={(e) => setCaseDesc(e.target.value)}
                />
                <Button type="submit" size="sm" variant="brand">
                  Create Case
                </Button>
              </form>

              <form onSubmit={handleAssignCase} className="space-y-3">
                <Select
                  label="Select Active Case"
                  value={assignCaseId}
                  onChange={(e) => setAssignCaseId(e.target.value)}
                  options={cases.map((c) => ({
                    value: c.id,
                    label: `${c.title} (${c.id.slice(0, 8)})`,
                  }))}
                />
                <Select
                  label="Assign Forensic Custodian"
                  value={assignUserId}
                  onChange={(e) => setAssignUserId(e.target.value)}
                  options={[
                    { value: "", label: "Select Custodian...", disabled: true },
                    ...users.map((u) => ({
                      value: u.id,
                      label: `${u.name} (${u.role})`,
                    })),
                  ]}
                />
                <Button type="submit" size="sm" variant="outline">
                  Assign Custodian
                </Button>
              </form>
            </div>
          </CardContent>
        </Card>
      )}

      {/* RBAC & Security Audit Log Table */}
      {canViewAudit && (
        <Card variant="elevated">
          <CardHeader className="pb-3">
            <CardTitle>
              <FileCheck className="h-4 w-4 text-accent" />
              RBAC & Cryptographic Security Audit Log
            </CardTitle>
            <CardDescription>
              Chronological log of all identity transitions, verifications, and signing actions
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="max-h-[360px] overflow-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Action</TableHead>
                    <TableHead>Actor / Email</TableHead>
                    <TableHead>Role</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Details / Resource</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {auditLogs.map((log) => {
                    const isSuccess = log.status === "SUCCESS";
                    return (
                      <TableRow key={log.id}>
                        <TableCell mono className="font-semibold">
                          {log.action}
                        </TableCell>
                        <TableCell>{log.user_email || log.user_id || "system"}</TableCell>
                        <TableCell>
                          <Badge variant="outline" className="font-mono text-[10px]">
                            {log.role || "SYSTEM"}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={isSuccess ? "success" : "destructive"}
                            dot
                            pulse={!isSuccess}
                          >
                            {log.status}
                          </Badge>
                        </TableCell>
                        <TableCell mono className="truncate max-w-[280px]">
                          {log.details || log.resource_id || "—"}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      )}
    </PageContainer>
  );
}
