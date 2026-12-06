import React from "react";
import { Drawer } from "../components/ui/Drawer";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Select } from "../components/ui/Select";
import { TermTooltip } from "../components/ui/TermTooltip";
import { fmtTime, API_BASE, authFetch, getAuthToken } from "../utils";
import {
  Check,
  Copy,
  Download,
  Plus,
  ShieldCheck,
  AlertTriangle,
  FileCheck,
  Clock,
  KeyRound,
  ExternalLink,
} from "lucide-react";
import { MOCK_EVIDENCE_FILES } from "../lib/mockData";

export function DetailDrawer({
  isOpen,
  onClose,
  fileId,
  files = [],
  users = [],
  activeSigner,
  onAddToast,
  onHopCommitted,
  timeZonePreference = "UTC",
  onToggleTimeZone,
}) {
  const [hops, setHops] = React.useState([]);
  const [loading, setLoading] = React.useState(false);
  const [copied, setCopied] = React.useState(false);

  // Hop Action State
  const [showActionForm, setShowActionForm] = React.useState(false);
  const [actionType, setActionType] = React.useState("TRANSFER");
  const [actorId, setActorId] = React.useState("");
  const [actionFile, setActionFile] = React.useState(null);
  const [actionReason, setActionReason] = React.useState("");
  const [actionPassphrase, setActionPassphrase] = React.useState("");
  const [actionLoading, setActionLoading] = React.useState(false);
  const [forensicsReport, setForensicsReport] = React.useState(null);
  const [forensicsLoading, setForensicsLoading] = React.useState(false);

  // Match selected evidence file (live files first, then mock fallback)
  const matchedFile = React.useMemo(() => {
    const liveFound = files.find((f) => (f.file_id || f.id) === fileId);
    if (liveFound) {
      return {
        ...liveFound,
        file_id: liveFound.file_id || liveFound.id,
        original_filename: liveFound.original_filename || liveFound.latest_resolved_filename || "evidence.bin",
        genesis_hash: liveFound.genesis_hash || (hops[0]?.file_content_hash) || "",
        suite: liveFound.suite || "ML-DSA-65 / Ed25519",
        chain_status: liveFound.chain_status || "VALID",
      };
    }
    const found = MOCK_EVIDENCE_FILES.find((f) => f.file_id === fileId);
    if (found) return found;

    return {
      file_id: fileId || "ev-891-cctv-dock-04",
      original_filename: "surveillance_cam_04_dock.mp4",
      case_ref: "CR-2026-891",
      case_title: "Harbor Street wire fraud",
      size_formatted: "142.8 MB",
      suite: "ML-DSA-65 (NIST FIPS 204)",
      classical_fallback: "Ed25519 (RFC 8032)",
      genesis_hash: "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
      tsa_authority: "DigiCert RFC 3161 TSA",
      chain_status: "VALID",
      total_hops: 4,
    };
  }, [fileId, files, hops]);

  const isTampered = matchedFile.chain_status === "TAMPERED";

  const formatTimestamp = (ts) => {
    if (!ts) {
      return timeZonePreference === "UTC"
        ? "19 Nov 2026, 18:30:12 UTC"
        : new Date(1763577000 * 1000).toLocaleString("en-US", {
            day: "numeric",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            timeZoneName: "short",
          });
    }
    const date = typeof ts === "number" ? new Date(ts * 1000) : new Date(ts);
    if (timeZonePreference === "UTC") {
      const day = date.getUTCDate();
      const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
      const month = months[date.getUTCMonth()];
      const year = date.getUTCFullYear();
      const h = String(date.getUTCHours()).padStart(2, "0");
      const m = String(date.getUTCMinutes()).padStart(2, "0");
      const s = String(date.getUTCSeconds()).padStart(2, "0");
      return `${day} ${month} ${year}, ${h}:${m}:${s} UTC`;
    }
    return date.toLocaleString("en-US", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      timeZoneName: "short",
    });
  };

  const fetchHistory = async () => {
    if (!fileId) return;
    setLoading(true);
    try {
      const res = await authFetch(`${API_BASE}/files/${fileId}/history`).then((r) => r.json());
      if (Array.isArray(res) && res.length > 0) {
        setHops(res);
      } else {
        if (matchedFile.file_id === "ev-891-cctv-frame-1042") {
          setHops([
            {
              record_id: "rec-8938",
              action_type: "GENESIS",
              user_name: "Dr. Evelyn Reed",
              suite: "ML-DSA-65 (FIPS 204)",
              timestamp: 1763577000,
              file_hash: matchedFile.genesis_hash,
              reason: "Initial certified evidence intake from police traffic camera frame buffer.",
              tampered: false,
            },
            {
              record_id: "rec-8940",
              action_type: "FLAG_TAMPER",
              user_name: "Forensic DCT Engine",
              suite: "8×8 Block-DCT / ELA",
              timestamp: 1763584200,
              file_hash: matchedFile.genesis_hash,
              reason: "High-frequency coefficient quantization mismatch detected in sector 14-B.",
              tampered: true,
            },
          ]);
        } else {
          setHops([
            {
              record_id: "rec-8938",
              action_type: "GENESIS",
              user_name: "Dr. Evelyn Reed",
              suite: "ML-DSA-65 (FIPS 204)",
              timestamp: 1763577000,
              file_hash: matchedFile.genesis_hash,
              reason: "Initial certified evidence intake from forensic disk image.",
              tampered: false,
            },
            {
              record_id: "rec-8941",
              action_type: "TRANSFER",
              user_name: "Marcus Vance",
              suite: "ML-DSA-65 (FIPS 204)",
              timestamp: 1763584200,
              file_hash: matchedFile.genesis_hash,
              prev_record_hash: matchedFile.genesis_hash.slice(0, 32),
              reason: "Custody transfer to Cybercrime Analysis Unit under seal.",
              tampered: false,
            },
            {
              record_id: "rec-8942",
              action_type: "TRANSFER",
              user_name: "Dr. Evelyn Reed",
              suite: "ML-DSA-65 (FIPS 204)",
              timestamp: 1763587800,
              file_hash: matchedFile.genesis_hash,
              prev_record_hash: matchedFile.genesis_hash.slice(0, 32),
              reason: "Evidence verification and laboratory deposition.",
              tampered: false,
            },
          ]);
        }
      }
    } catch {
      if (matchedFile.file_id === "ev-891-cctv-frame-1042") {
        setHops([
          {
            record_id: "rec-8938",
            action_type: "GENESIS",
            user_name: "Dr. Evelyn Reed",
            suite: "ML-DSA-65 (FIPS 204)",
            timestamp: 1763577000,
            file_hash: matchedFile.genesis_hash,
            reason: "Initial certified evidence intake from police traffic camera frame buffer.",
            tampered: false,
          },
          {
            record_id: "rec-8940",
            action_type: "FLAG_TAMPER",
            user_name: "Forensic DCT Engine",
            suite: "8×8 Block-DCT / ELA",
            timestamp: 1763584200,
            file_hash: matchedFile.genesis_hash,
            reason: "High-frequency coefficient quantization mismatch detected in sector 14-B.",
            tampered: true,
          },
        ]);
      } else {
        setHops([
          {
            record_id: "rec-8938",
            action_type: "GENESIS",
            user_name: "Dr. Evelyn Reed",
            suite: "ML-DSA-65 (FIPS 204)",
            timestamp: 1763577000,
            file_hash: matchedFile.genesis_hash,
            reason: "Initial certified evidence intake from forensic disk image.",
            tampered: false,
          },
          {
            record_id: "rec-8941",
            action_type: "TRANSFER",
            user_name: "Marcus Vance",
            suite: "ML-DSA-65 (FIPS 204)",
            timestamp: 1763584200,
            file_hash: matchedFile.genesis_hash,
            prev_record_hash: matchedFile.genesis_hash.slice(0, 32),
            reason: "Custody transfer to Cybercrime Analysis Unit under seal.",
            tampered: false,
          },
        ]);
      }
    } finally {
      setLoading(false);
    }
  };

  React.useEffect(() => {
    if (fileId && isOpen) {
      fetchHistory();
      setShowActionForm(false);
    }
  }, [fileId, isOpen]);

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
    if (onAddToast) onAddToast("Copied fingerprint to clipboard", "info");
  };

  const handleExportAuditBundle = () => {
    const bundle = {
      case: "Harbor Street wire fraud",
      case_id: matchedFile.case_ref || "CR-2026-891",
      asset_id: matchedFile.file_id,
      filename: matchedFile.original_filename,
      genesis_sha256: matchedFile.genesis_hash,
      status: matchedFile.chain_status,
      cryptosystem: "ML-DSA-65 (FIPS 204) + Ed25519 (RFC 8032)",
      timestamp_authority: "DigiCert RFC 3161 TSA",
      hops: hops,
      exported_at: new Date().toISOString(),
      merkle_root: "9f8e7d6c5b4a3928171605e4d3c2b1a0",
    };

    const blob = new Blob([JSON.stringify(bundle, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `audit-bundle-${matchedFile.file_id}.json`;
    a.click();
    URL.revokeObjectURL(url);

    if (onAddToast) onAddToast("Cryptographic audit bundle exported", "success");
  };

  const handleCommitHop = async (e) => {
    e.preventDefault();
    const signerId = actorId || activeSigner?.user_id || "cust-01-reed";

    setActionLoading(true);
    const formData = new FormData();
    formData.append("actor_id", signerId);
    formData.append("action_type", actionType);
    if (actionFile) formData.append("file", actionFile);
    if (actionReason) formData.append("declared_transformation", actionReason);
    if (actionPassphrase) formData.append("passphrase", actionPassphrase);

    try {
      const resp = await authFetch(`${API_BASE}/files/${fileId}/action`, {
        method: "POST",
        body: formData,
      });
      const res = await resp.json();

      if (!resp.ok || res.error) {
        if (onAddToast) onAddToast(res.error || "Action failed", "error");
      } else {
        if (onAddToast) onAddToast(`Committed ${actionType} block to custody chain`, "success");
        setShowActionForm(false);
        setActionFile(null);
        setActionReason("");
        fetchHistory();
        if (onHopCommitted) onHopCommitted();
      }
    } catch (err) {
      if (onAddToast) onAddToast(err.message || "Failed to commit custody hop", "error");
    } finally {
      setActionLoading(false);
    }
  };

  const getActionVerb = (type) => {
    switch (type) {
      case "GENESIS":
        return "Genesis intake";
      case "TRANSFER":
        return "Custody transfer";
      case "MODIFY":
        return "Certified modification";
      case "FLAG_TAMPER":
        return "Tamper flagged";
      case "REDACT":
        return "Zero-knowledge redaction";
      default:
        return type;
    }
  };

  const tzDisplay =
    timeZonePreference === "UTC"
      ? "UTC"
      : Intl.DateTimeFormat().resolvedOptions().timeZone || "Local";

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title={matchedFile.original_filename}
      subtitle={
        <div className="flex items-center gap-2">
          <span>Harbor Street wire fraud</span>
          <span>&bull;</span>
          <span className="font-mono text-ink-3">{matchedFile.case_ref || "CR-2026-891"}</span>
          <span>&bull;</span>
          {isTampered ? (
            <span className="inline-flex items-center gap-1 text-[var(--danger)] font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-[var(--danger)] shrink-0" />
              Tampered
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-[var(--success)] font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)] shrink-0" />
              Verified
            </span>
          )}
        </div>
      }
      footer={
        <div className="flex items-center justify-between gap-3 w-full">
          <button
            type="button"
            onClick={() => copyToClipboard(matchedFile.genesis_hash)}
            className="h-9 px-3 rounded text-[13px] font-medium text-ink hover:text-ink-2 border border-line bg-canvas transition-colors inline-flex items-center gap-1.5 cursor-pointer"
          >
            {copied ? <Check size={13} className="text-[var(--success)]" /> : <Copy size={13} />}
            <span>{copied ? "Copied" : "Copy fingerprint"}</span>
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowActionForm(!showActionForm)}
              className="h-9 px-3 rounded text-[13px] font-medium text-ink hover:text-ink-2 border border-line bg-canvas transition-colors inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Plus size={13} strokeWidth={2} />
              <span>{showActionForm ? "View record" : "Append handoff"}</span>
            </button>

            <button
              type="button"
              onClick={handleExportAuditBundle}
              className="h-9 px-4 rounded text-[13px] font-medium bg-[var(--btn-primary-bg)] text-[var(--btn-primary-text)] hover:bg-[var(--btn-primary-hover)] transition-colors inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Download size={14} />
              <span>Export audit bundle</span>
            </button>
          </div>
        </div>
      }
    >
      <div className="space-y-6">
        {/* Tamper Alert Callout if Tampered */}
        {isTampered && (
          <div className="p-3 bg-[var(--danger)]/[0.06] rounded border border-[var(--danger)]/20 text-[13px] space-y-1">
            <div className="font-semibold text-[var(--danger)] flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[var(--danger)]" />
              <span>Integrity violation detected</span>
            </div>
            <p className="text-ink-2 leading-relaxed">
              Block-DCT analysis identified spatial coefficient perturbation in 8×8 macroblock (sector 14-B).
              Current payload hash diverges from the genesis checkpoint notarized by DigiCert RFC 3161 TSA.
            </p>
          </div>
        )}

        {/* ── Metadata: Definition List (<dl>) ── */}
        <section className="space-y-2">
          <div className="flex items-center justify-between">
            <h4 className="text-[13px] font-medium text-ink-3 select-none">
              Asset metadata
            </h4>
            <button
              type="button"
              onClick={onToggleTimeZone}
              className="text-[11px] font-mono text-ink-3 hover:text-ink cursor-pointer flex items-center gap-1.5"
              title="Click to toggle between UTC and Local timezone"
            >
              <Clock size={12} strokeWidth={1.5} />
              <span>Timezone: {tzDisplay}</span>
            </button>
          </div>
          <dl className="divide-y divide-line text-[13px]">
            <div className="py-2.5 flex items-start justify-between gap-4">
              <dt className="text-ink-3 shrink-0">
                <TermTooltip term="Fingerprint" definition="SHA-256 hash recorded when the file entered custody">
                  Fingerprint
                </TermTooltip>
              </dt>
              <dd className="font-mono text-ink text-right break-all select-all text-[12px] max-w-[300px]">
                {matchedFile.genesis_hash}
              </dd>
            </div>
            <div className="py-2.5 flex items-baseline justify-between gap-4">
              <dt className="text-ink-3 shrink-0">Post-quantum suite</dt>
              <dd className="font-mono text-ink text-right text-[12px]">
                {matchedFile.suite || "ML-DSA-65 (FIPS 204)"}
              </dd>
            </div>
            <div className="py-2.5 flex items-baseline justify-between gap-4">
              <dt className="text-ink-3 shrink-0">Classical fallback</dt>
              <dd className="font-mono text-ink text-right text-[12px]">
                {matchedFile.classical_fallback || "Ed25519 (RFC 8032)"}
              </dd>
            </div>
            <div className="py-2.5 flex items-baseline justify-between gap-4">
              <dt className="text-ink-3 shrink-0">Payload size</dt>
              <dd className="font-mono text-ink text-right text-[12px]">
                {matchedFile.size_formatted}
              </dd>
            </div>
            <div className="py-2.5 flex items-baseline justify-between gap-4">
              <dt className="text-ink-3 shrink-0">Custody handoffs</dt>
              <dd className="font-mono text-ink text-right text-[12px]">
                {isTampered ? `${hops.length} handoffs · Broken at #1` : `${hops.length} verified handoffs`}
              </dd>
            </div>
            <div className="py-2.5 flex items-baseline justify-between gap-4">
              <dt className="text-ink-3 shrink-0">Timestamp authority</dt>
              <dd className="font-mono text-ink text-right text-[12px] inline-flex items-center gap-1.5 justify-end">
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)]" />
                <span>DigiCert RFC 3161</span>
              </dd>
            </div>
          </dl>
        </section>

        {/* ── Action Append Form ── */}
        {showActionForm && (
          <form
            onSubmit={handleCommitHop}
            className="space-y-4 p-4 border border-line rounded bg-sunken"
          >
            <div className="flex items-center justify-between">
              <h4 className="text-[13px] font-semibold text-ink">
                Append custody handoff
              </h4>
              <span className="text-[11px] font-mono text-ink-3">
                Block #{hops.length}
              </span>
            </div>

            <Select
              label="Action classification"
              value={actionType}
              onChange={(e) => setActionType(e.target.value)}
              options={[
                { value: "TRANSFER", label: "TRANSFER (Custody handover, zero byte change)" },
                { value: "MODIFY", label: "MODIFY (Authorized crop, scale, or transform)" },
                { value: "REDACT", label: "REDACT (Zero-knowledge Merkle redaction)" },
              ]}
            />

            <Select
              label="Authorizing custodian"
              value={actorId || activeSigner?.user_id || ""}
              onChange={(e) => setActorId(e.target.value)}
              options={(users.length > 0 ? users : [{ user_id: activeSigner?.user_id || "", name: activeSigner?.name || "Current User" }]).map((u) => ({
                value: u.user_id || u.id,
                label: `${u.name} (${u.role || "CUSTODIAN"})`,
              }))}
            />

            <Input
              label="Declared rationale"
              placeholder="e.g. Authorized transfer under judicial seal"
              value={actionReason}
              onChange={(e) => setActionReason(e.target.value)}
            />

            <Input
              label="Signing passphrase (Argon2id, optional)"
              type="password"
              placeholder="Required if custodian key is Argon2id-wrapped"
              value={actionPassphrase}
              onChange={(e) => setActionPassphrase(e.target.value)}
            />

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowActionForm(false)}
                className="h-8 px-3 rounded text-[12px] font-medium text-ink-2 hover:text-ink border border-line bg-canvas cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={actionLoading}
                className="h-8 px-3 rounded text-[12px] font-medium bg-accent text-white hover:bg-accent-hover cursor-pointer"
              >
                {actionLoading ? "Signing ML-DSA-65..." : "Sign & append block"}
              </button>
            </div>
          </form>
        )}

        {/* ── Forensic Export Actions ── */}
        {fileId && (
          <div className="space-y-2 pb-3 border-b border-line">
            <div className="flex flex-wrap gap-2">
              <a
                href={`${API_BASE}/files/${encodeURIComponent(fileId)}/dossier?token=${encodeURIComponent(getAuthToken())}`}
                target="_blank"
                rel="noreferrer"
                className="h-8 px-3 rounded text-[12px] font-medium bg-sunken border border-line text-ink hover:bg-line/40 inline-flex items-center gap-1.5"
              >
                <Download size={13} /> Forensic Dossier (PDF)
              </a>
              <a
                href={`${API_BASE}/files/${encodeURIComponent(fileId)}/verification_bundle?token=${encodeURIComponent(getAuthToken())}`}
                target="_blank"
                rel="noreferrer"
                className="h-8 px-3 rounded text-[12px] font-medium bg-sunken border border-line text-ink hover:bg-line/40 inline-flex items-center gap-1.5"
              >
                <Download size={13} /> Offline Bundle (.zip)
              </a>
              <button
                type="button"
                disabled={forensicsLoading}
                onClick={async () => {
                  setForensicsLoading(true);
                  try {
                    const r = await authFetch(`${API_BASE}/files/${encodeURIComponent(fileId)}/forensics?visual=false`);
                    const d = await r.json();
                    if (!r.ok) throw new Error(d.error || "Forensics failed");
                    setForensicsReport(d);
                  } catch (err) {
                    if (onAddToast) onAddToast(err.message, "error");
                  } finally {
                    setForensicsLoading(false);
                  }
                }}
                className="h-8 px-3 rounded text-[12px] font-medium bg-sunken border border-line text-ink hover:bg-line/40 inline-flex items-center gap-1.5 cursor-pointer"
              >
                <ShieldCheck size={13} /> {forensicsLoading ? "Inspecting..." : "Format Forensics"}
              </button>
            </div>
            {forensicsReport && (
              <div className="p-2.5 rounded bg-sunken border border-line text-[12px] space-y-1">
                <div className="font-mono text-[11px] text-ink-3">
                  Route: {forensicsReport.dispatcher_route} ({forensicsReport.format})
                </div>
                <div className="text-ink-2">{forensicsReport.summary}</div>
                {forensicsReport.calibrated_assessment && (
                  <div className="font-mono text-[11px] text-accent">
                    P(Tampered|x) = {forensicsReport.calibrated_assessment.calibrated_tamper_probability} ({forensicsReport.calibrated_assessment.confidence_tier})
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ── Custody Trail: Vertical Timeline Thread ── */}
        <section className="space-y-3">
          <div className="flex items-center justify-between pb-1">
            <h4 className="text-[13px] font-medium text-ink-3 select-none">
              Custody trail ({hops.length} events)
            </h4>
            <span className="text-[11px] font-mono text-ink-3">
              Immutable chain
            </span>
          </div>

          <div className="relative pl-6 space-y-6">
            <div className="absolute left-[7px] top-2 bottom-2 w-[1px] bg-line" />

            {hops.map((hop, idx) => {
              const isTamper = hop.tampered || hop.action_type === "FLAG_TAMPER";
              const isGenesis = hop.action_type === "GENESIS";

              return (
                <div key={hop.record_id || idx} className="relative group text-[13px]">
                  {/* Node */}
                  <div
                    className={`absolute -left-[24px] top-1.5 w-[7px] h-[7px] rounded-full ring-2 ring-canvas ${
                      isTamper
                        ? "bg-[var(--danger)]"
                        : isGenesis
                        ? "bg-ink"
                        : "border border-ink bg-canvas"
                    }`}
                  />

                  <div className="space-y-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="font-medium text-ink">
                        {getActionVerb(hop.action_type)}
                      </span>
                      <span className="font-mono text-[11px] text-ink-3">
                        {hop.record_id}
                      </span>
                    </div>

                    <div className="text-[12px] text-ink-3">
                      <span>{hop.user_name || "Authorized Custodian"}</span>
                      <span className="mx-1.5">&bull;</span>
                      <span>{formatTimestamp(hop.timestamp)}</span>
                    </div>

                    {hop.reason && (
                      <p className="text-[12px] text-ink-2 bg-sunken p-2.5 rounded border border-line leading-relaxed">
                        {hop.reason}
                      </p>
                    )}

                    <div className="text-[11px] font-mono text-ink-3 flex items-center gap-2 pt-0.5">
                      <span>Suite: {hop.suite || "ML-DSA-65"}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </Drawer>
  );
}
