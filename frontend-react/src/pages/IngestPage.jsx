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
import { Input } from "../components/ui/Input";
import { Select } from "../components/ui/Select";
import { computeSHA256, API_BASE, authFetch } from "../utils";
import {
  Upload,
  Check,
  ShieldCheck,
  Lock,
  FileCheck2,
  Copy,
  FileText,
  FileImage,
  FileVideo,
  ArrowRight,
  Database,
  KeyRound,
} from "lucide-react";

export function IngestPage({
  users = [],
  activeSigner,
  onAddToast,
  onNavigate,
  onFileIngested,
}) {
  const [selectedFile, setSelectedFile] = React.useState(null);
  const [fileSha, setFileSha] = React.useState("");
  const [certifierId, setCertifierId] = React.useState(
    activeSigner?.user_id || (users[0]?.id || "admin")
  );
  const [caseRef, setCaseRef] = React.useState("CR-2026-891");
  const [declaredRationale, setDeclaredRationale] = React.useState(
    "Original digital evidence intake from certified forensic capture."
  );
  const [investigatorBadge, setInvestigatorBadge] = React.useState("");
  const [custodyLocation, setCustodyLocation] = React.useState("");
  const [acquisitionTool, setAcquisitionTool] = React.useState("");
  const [usePresigned, setUsePresigned] = React.useState(false);
  const [signingPassphrase, setSigningPassphrase] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [receipt, setReceipt] = React.useState(null);
  const [copied, setCopied] = React.useState(false);

  const fileInputRef = React.useRef(null);

  const handleFileChange = async (file) => {
    if (!file) return;
    setSelectedFile(file);
    const hash = await computeSHA256(file);
    setFileSha(hash);
  };

  const copyFingerprint = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
    if (onAddToast) onAddToast("Copied fingerprint to clipboard", "info");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      if (onAddToast) onAddToast("Select an evidence file to ingest", "error");
      return;
    }
    const signerId = certifierId || activeSigner?.user_id || (users[0]?.id || "admin");

    setLoading(true);
    try {
      let resp;
      let res;
      const shouldPresign = usePresigned || selectedFile.size > 50 * 1024 * 1024;

      if (shouldPresign) {
        const preResp = await authFetch(`${API_BASE}/files/presign`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            filename: selectedFile.name,
            content_type: selectedFile.type || "application/octet-stream",
          }),
        });
        const preData = await preResp.json();
        if (!preResp.ok) throw new Error(preData.error || "Failed to generate presigned URL");

        if (preData.backend === "s3") {
          const putResp = await fetch(preData.upload_url, {
            method: "PUT",
            headers: { "Content-Type": selectedFile.type || "application/octet-stream" },
            body: selectedFile,
          });
          if (!putResp.ok) throw new Error(`Direct S3 upload failed (${putResp.status})`);

          resp = await authFetch(`${API_BASE}/files/presign/complete`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              file_id: preData.file_id,
              storage_key: preData.storage_key,
              filename: selectedFile.name,
              actor_id: signerId,
              passphrase: signingPassphrase || undefined,
              investigator_badge: investigatorBadge || undefined,
              custody_location: custodyLocation || undefined,
              acquisition_tool: acquisitionTool || undefined,
            }),
          });
          res = await resp.json();
        }
      }

      if (!res) {
        const formData = new FormData();
        formData.append("file", selectedFile);
        formData.append("actor_id", signerId);
        if (signingPassphrase) formData.append("passphrase", signingPassphrase);
        if (investigatorBadge) formData.append("investigator_badge", investigatorBadge);
        if (custodyLocation) formData.append("custody_location", custodyLocation);
        if (acquisitionTool) formData.append("acquisition_tool", acquisitionTool);

        resp = await authFetch(`${API_BASE}/files/upload`, {
          method: "POST",
          body: formData,
        });
        res = await resp.json();
      }

      if (!resp.ok || res.error) {
        if (onAddToast) onAddToast(res.error || "Upload failed", "error");
      } else {
        setReceipt({ ...res, filename: selectedFile.name, file_hash: fileSha });
        if (onAddToast)
          onAddToast(`Committed genesis block for ${selectedFile.name}`, "success");
        if (onFileIngested) onFileIngested();
      }
    } catch (err) {
      if (onAddToast)
        onAddToast(err.message || "Network error during upload", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <PageContainer>
      <PageHeader
        title="Evidence Intake & Genesis Notarization"
        subtitle="Immutable WORM Depository Intake Protocol · ISO/IEC 27037 Standard"
        actions={
          <Button
            variant="outline"
            size="sm"
            onClick={() => onNavigate("registry")}
          >
            Open Evidence Registry
          </Button>
        }
      />

      {receipt ? (
        <Card variant="accent" className="max-w-2xl border-l-4 border-l-[var(--success)]">
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2 text-[var(--success)] font-semibold text-base">
              <Check size={18} strokeWidth={2.5} />
              <span>Genesis Block Committed & Notarized</span>
            </div>
            <CardDescription>
              Bitstream registered into cryptographic custody chain
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="p-4 rounded-xl bg-sunken border border-line space-y-2.5 text-xs">
              <div className="flex justify-between items-center">
                <span className="text-ink-3">Asset Identifier:</span>
                <span className="font-mono text-ink font-semibold">{receipt.file_id}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-ink-3">Filename:</span>
                <span className="font-medium text-ink">{receipt.filename}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-ink-3">Signing Suite:</span>
                <Badge variant="outline" className="font-mono text-[10px]">
                  ML-DSA-65 (FIPS 204) + Ed25519
                </Badge>
              </div>
              <div className="flex justify-between items-start gap-4 pt-1">
                <span className="text-ink-3 shrink-0">Genesis SHA-256:</span>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-ink text-[11px] break-all text-right">
                    {receipt.file_hash}
                  </span>
                  <button
                    type="button"
                    onClick={() => copyFingerprint(receipt.file_hash)}
                    className="p-1 text-ink-3 hover:text-ink cursor-pointer shrink-0"
                    title="Copy fingerprint"
                  >
                    {copied ? (
                      <Check size={13} className="text-[var(--success)]" />
                    ) : (
                      <Copy size={13} />
                    )}
                  </button>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setReceipt(null);
                  setSelectedFile(null);
                  setFileSha("");
                }}
              >
                Ingest Another File
              </Button>
              <Button
                variant="brand"
                size="sm"
                onClick={() => onNavigate("registry")}
              >
                View in Registry <ArrowRight size={13} className="ml-1" />
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Form: Ingest Controls */}
          <div className="lg:col-span-7">
            <Card variant="elevated">
              <CardHeader className="pb-3">
                <CardTitle>
                  <Upload className="h-4 w-4 text-accent" />
                  Specimen Intake Parameters
                </CardTitle>
                <CardDescription>
                  Configure metadata and digital signature credentials for genesis recording
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleSubmit} className="space-y-4">
                  {/* Dropzone Container */}
                  <div
                    onClick={() => fileInputRef.current?.click()}
                    className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors ${
                      selectedFile
                        ? "border-accent bg-accent-tint/20"
                        : "border-line bg-sunken/40 hover:bg-sunken hover:border-ink-3"
                    }`}
                  >
                    <input
                      type="file"
                      ref={fileInputRef}
                      className="hidden"
                      onChange={(e) => {
                        if (e.target.files && e.target.files[0]) {
                          handleFileChange(e.target.files[0]);
                        }
                      }}
                    />
                    <Upload className="h-8 w-8 mx-auto text-accent mb-2" />
                    {selectedFile ? (
                      <div>
                        <div className="text-sm font-semibold text-ink">
                          {selectedFile.name}
                        </div>
                        <div className="text-xs text-ink-3 mt-0.5">
                          {(selectedFile.size / 1024).toFixed(1)} KB · Ready for intake
                        </div>
                      </div>
                    ) : (
                      <div>
                        <div className="text-sm font-semibold text-ink">
                          Click to select or drag evidence file here
                        </div>
                        <div className="text-xs text-ink-3 mt-1">
                          Images (JPG, PNG), Documents (PDF, TXT), Audio/Video (MP4, WAV)
                        </div>
                      </div>
                    )}
                  </div>

                  {fileSha && (
                    <div className="p-3 rounded-lg bg-sunken border border-line space-y-1">
                      <div className="text-[10px] uppercase font-semibold text-ink-3">
                        Computed Genesis Fingerprint:
                      </div>
                      <div className="font-mono text-xs text-ink break-all">
                        {fileSha}
                      </div>
                    </div>
                  )}

                  <Select
                    label="Certifying Authority / Custodian"
                    value={certifierId}
                    onChange={(e) => setCertifierId(e.target.value)}
                    options={users.map((u) => ({
                      value: u.id,
                      label: `${u.name} (${u.role})`,
                    }))}
                  />

                  <Input
                    label="Associated Case Reference"
                    placeholder="e.g. CR-2026-891"
                    value={caseRef}
                    onChange={(e) => setCaseRef(e.target.value)}
                  />

                  <Input
                    label="Declared Intake Rationale"
                    placeholder="Brief rationale for custody acceptance..."
                    value={declaredRationale}
                    onChange={(e) => setDeclaredRationale(e.target.value)}
                  />

                  <div className="p-3 rounded-lg bg-sunken/50 border border-line space-y-3">
                    <div className="text-[11px] font-semibold text-ink uppercase tracking-wider">
                      ISO/IEC 27037 Chain-of-Custody Metadata (Optional)
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                      <Input
                        label="Investigator Badge / ID"
                        placeholder="e.g. INV-4092"
                        value={investigatorBadge}
                        onChange={(e) => setInvestigatorBadge(e.target.value)}
                      />
                      <Input
                        label="Custody Vault / Location"
                        placeholder="e.g. Vault-B / Rack-3"
                        value={custodyLocation}
                        onChange={(e) => setCustodyLocation(e.target.value)}
                      />
                      <Input
                        label="Write-Blocker / Tool"
                        placeholder="e.g. Tableau T8u v2.4"
                        value={acquisitionTool}
                        onChange={(e) => setAcquisitionTool(e.target.value)}
                      />
                    </div>
                    <label className="flex items-center gap-2 text-xs text-ink-2 cursor-pointer pt-1">
                      <input
                        type="checkbox"
                        checked={usePresigned}
                        onChange={(e) => setUsePresigned(e.target.checked)}
                        className="rounded border-line"
                      />
                      <span>Use Direct-to-S3 Presigned Upload (auto-enabled &gt;50 MB)</span>
                    </label>
                  </div>

                  <Input
                    label="Custodian Key Passphrase (Optional)"
                    type="password"
                    placeholder="Enter passphrase if key is envelope-encrypted..."
                    value={signingPassphrase}
                    onChange={(e) => setSigningPassphrase(e.target.value)}
                  />

                  <Button
                    type="submit"
                    variant="brand"
                    size="lg"
                    loading={loading}
                    disabled={!selectedFile || loading}
                    className="w-full mt-2"
                  >
                    Commit Genesis Block to Ledger
                  </Button>
                </form>
              </CardContent>
            </Card>
          </div>

          {/* Right Explainer: Standards & Security Guarantees */}
          <div className="lg:col-span-5 space-y-5">
            <Card variant="elevated">
              <CardHeader className="pb-3">
                <CardTitle>
                  <ShieldCheck className="h-4 w-4 text-accent" />
                  Chain of Custody Guarantees
                </CardTitle>
                <CardDescription>
                  Cryptographic standards enforced at ingestion time
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs leading-relaxed text-ink-2">
                <div className="p-3 rounded-lg bg-sunken border border-line space-y-1">
                  <div className="font-semibold text-ink flex items-center gap-1.5">
                    <Database size={14} className="text-accent" />
                    WORM Immutable Storage
                  </div>
                  <p className="text-ink-3 text-[11px]">
                    Files are persisted with AWS S3 Object Lock in Compliance mode or local read-only WORM backend.
                  </p>
                </div>

                <div className="p-3 rounded-lg bg-sunken border border-line space-y-1">
                  <div className="font-semibold text-ink flex items-center gap-1.5">
                    <KeyRound size={14} className="text-accent" />
                    Dual Asymmetric Signing
                  </div>
                  <p className="text-ink-3 text-[11px]">
                    Every genesis block is signed by both NIST FIPS 204 ML-DSA-65 post-quantum and RFC 8032 Ed25519 keys.
                  </p>
                </div>

                <div className="p-3 rounded-lg bg-sunken border border-line space-y-1">
                  <div className="font-semibold text-ink flex items-center gap-1.5">
                    <Lock size={14} className="text-accent" />
                    Continuous Blake3 Merkle Rooting
                  </div>
                  <p className="text-ink-3 text-[11px]">
                    Ingested blocks are chained via incremental hashes and sealed during detached epoch checkpoints.
                  </p>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
