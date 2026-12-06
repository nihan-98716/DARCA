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
import { Select } from "../components/ui/Select";
import {
  ShieldCheck,
  AlertTriangle,
  Upload,
  ScanSearch,
  Activity,
  CheckCircle2,
  Lock,
  Layers,
  Sparkles,
  FileSearch,
  FileText,
} from "lucide-react";
import { API_BASE, authFetch } from "../utils";

export function VerifyPage({
  files = [],
  onAddToast,
  selectedRecordId,
  onSelectRecordId,
}) {
  const [currentId, setCurrentId] = React.useState(
    selectedRecordId && files.some((f) => (f.file_id || f.id) === selectedRecordId)
      ? selectedRecordId
      : files[0]?.file_id || files[0]?.id || ""
  );
  const [candidateFile, setCandidateFile] = React.useState(null);
  const [loading, setLoading] = React.useState(false);
  const [verifyRes, setVerifyRes] = React.useState(null);
  const [forensicsRes, setForensicsRes] = React.useState(null);
  const [activeVisual, setActiveVisual] = React.useState("ela"); // ela | fft | dct
  const fileInputRef = React.useRef(null);
  const lastAnalyzedRef = React.useRef("");
  const onAddToastRef = React.useRef(onAddToast);

  React.useEffect(() => {
    onAddToastRef.current = onAddToast;
  }, [onAddToast]);

  React.useEffect(() => {
    if (
      selectedRecordId &&
      files.some((f) => (f.file_id || f.id) === selectedRecordId)
    ) {
      setCurrentId(selectedRecordId);
    } else if (!currentId && files.length > 0) {
      setCurrentId(files[0].file_id || files[0].id);
    }
  }, [selectedRecordId, files, currentId]);

  const runAnalysis = React.useCallback(
    async (targetId, candFile = null) => {
      if (!targetId) return;
      setLoading(true);
      try {
        const formData = new FormData();
        if (candFile) formData.append("file", candFile);

        const vResp = await authFetch(
          `${API_BASE}/files/${encodeURIComponent(targetId)}/verify`,
          {
            method: "POST",
            body: candFile ? formData : undefined,
          }
        );

        let vData = null;
        const vContentType = vResp.headers.get("content-type") || "";
        if (vContentType.includes("application/json")) {
          vData = await vResp.json();
        } else {
          const txt = await vResp.text().catch(() => "");
          if (!vResp.ok) {
            throw new Error(`Verification service error (HTTP ${vResp.status})`);
          }
          vData = { verified: false, error: txt };
        }
        setVerifyRes(vData);

        let fResp;
        if (candFile) {
          const fForm = new FormData();
          fForm.append("file", candFile);
          fResp = await authFetch(
            `${API_BASE}/files/${encodeURIComponent(targetId)}/forensics?visual=true`,
            {
              method: "POST",
              body: fForm,
            }
          );
        } else {
          fResp = await authFetch(
            `${API_BASE}/files/${encodeURIComponent(targetId)}/forensics?visual=true`
          );
        }

        if (fResp && fResp.ok) {
          const fContentType = fResp.headers.get("content-type") || "";
          if (fContentType.includes("application/json")) {
            const fData = await fResp.json();
            setForensicsRes(fData);
          } else {
            setForensicsRes(null);
          }
        } else {
          setForensicsRes(null);
        }
      } catch (err) {
        if (onAddToastRef.current) {
          onAddToastRef.current(err.message || "Verification request failed", "error");
        }
      } finally {
        setLoading(false);
      }
    },
    []
  );

  React.useEffect(() => {
    if (!currentId) return;
    const key = `${currentId}_${candidateFile ? candidateFile.name + "_" + candidateFile.size : "primary"}`;
    if (lastAnalyzedRef.current === key) return;
    lastAnalyzedRef.current = key;
    runAnalysis(currentId, candidateFile);
  }, [currentId, candidateFile, runAnalysis]);

  const selectedFileObj = files.find(
    (f) => (f.file_id || f.id) === currentId
  );

  const cal = forensicsRes?.calibrated_score || null;
  const isMatch = verifyRes?.valid === true || verifyRes?.verified === true || verifyRes?.status === "VERIFIED";
  const isTampered = Boolean(verifyRes && !isMatch);

  return (
    <PageContainer>
      <PageHeader
        title="Forensic Verification & Proof Validator"
        subtitle="Independent Zero-Knowledge & Merkle Root Hash Audit Engine"
        actions={
          <div className="flex items-center gap-2">
            <input
              type="file"
              ref={fileInputRef}
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  setCandidateFile(e.target.files[0]);
                }
              }}
            />
            <Button
              variant="outline"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={13} className="mr-1.5" />
              {candidateFile ? "Change Candidate File" : "Test External Candidate"}
            </Button>
            {candidateFile && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setCandidateFile(null)}
              >
                Clear File
              </Button>
            )}
            <Button
              variant="brand"
              size="sm"
              loading={loading}
              onClick={() => runAnalysis(currentId, candidateFile)}
            >
              <ScanSearch size={14} className="mr-1.5" />
              Re-Verify
            </Button>
          </div>
        }
      />

      {/* Target Specimen Selection Bar */}
      <Card variant="elevated" className="mb-6">
        <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex-1 max-w-md">
            <Select
              label="Selected Evidence Specimen"
              value={currentId}
              onChange={(e) => {
                const next = e.target.value;
                setCurrentId(next);
                if (onSelectRecordId) onSelectRecordId(next);
              }}
              options={files.map((f) => ({
                value: f.file_id || f.id,
                label: `${f.original_filename || "Specimen"} (${(f.file_id || f.id).slice(0, 10)}...)`,
              }))}
            />
          </div>

          <div className="flex items-center gap-3">
            {candidateFile ? (
              <Badge variant="accent" dot pulse>
                External: {candidateFile.name} ({(candidateFile.size / 1024).toFixed(1)} KB)
              </Badge>
            ) : (
              <Badge variant="secondary">
                Auditing Depository Primary Replica
              </Badge>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Primary Verification Result Banner */}
      {verifyRes && (
        <Card
          variant={isMatch ? "accent" : "elevated"}
          className={`mb-6 border-l-4 ${
            isMatch ? "border-l-[var(--success)]" : "border-l-[var(--danger)]"
          }`}
        >
          <CardContent className="p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <div
                className={`p-3 rounded-xl ${
                  isMatch
                    ? "bg-[var(--success)]/15 text-[var(--success)]"
                    : "bg-[var(--danger)]/15 text-[var(--danger)]"
                }`}
              >
                {isMatch ? <ShieldCheck className="h-7 w-7" /> : <AlertTriangle className="h-7 w-7" />}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-bold text-ink">
                    {isMatch
                      ? "Cryptographic Integrity Verified Intact"
                      : "Cryptographic Mismatch Detected"}
                  </h3>
                  <Badge variant={isMatch ? "success" : "destructive"} dot pulse={!isMatch}>
                    {isMatch ? "MATCHED LEDGER" : "TAMPERED / MISMATCH"}
                  </Badge>
                </div>
                <p className="text-xs text-ink-3 mt-1">
                  {isMatch
                    ? "The computed bitstream SHA-256 matches the genesis block commitment with 0 bit drift."
                    : "The computed candidate hash deviates from the genesis record registered in the immutable chain."}
                </p>
              </div>
            </div>

            <div className="text-right font-mono text-xs">
              <div className="text-ink-3 text-[10px] uppercase">Merkle Proof Depth</div>
              <div className="font-bold text-ink">{verifyRes.merkle_proof?.length || verifyRes.hops || 1} Hops</div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* NLP Semantic Fault Finding & Merkle Segment Diff */}
      {verifyRes && (verifyRes.semantic_assessment || (verifyRes.tampered_segments && verifyRes.tampered_segments.length > 0)) && (
        <Card variant="elevated" className="mb-6 border-l-4 border-l-[var(--danger)]">
          <CardHeader className="pb-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle>
                <FileText className="h-4 w-4 text-[var(--danger)]" />
                NLP Semantic Fault Finding & Merkle Segment Diff
              </CardTitle>
              {verifyRes.semantic_assessment?.overall_risk && (
                <Badge variant="destructive" dot pulse>
                  RISK: {verifyRes.semantic_assessment.overall_risk}
                </Badge>
              )}
            </div>
            <CardDescription>
              {verifyRes.semantic_assessment?.summary || verifyRes.reason}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {verifyRes.tampered_segments && verifyRes.tampered_segments.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold text-ink-3">Altered Merkle Segments:</span>
                {verifyRes.tampered_segments.map((seg, i) => (
                  <Badge key={i} variant="destructive" className="font-mono text-[10px]">
                    {seg}
                  </Badge>
                ))}
              </div>
            )}

            {(verifyRes.semantic_assessment?.assessments || []).map((a, idx) => (
              <div key={idx} className="p-4 rounded-xl bg-sunken border border-line space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-ink">{a.segment_name || `Segment ${idx + 1}`}</span>
                    <Badge variant={a.risk_level === "CRITICAL" ? "destructive" : "secondary"} className="text-[10px]">
                      {a.risk_level}
                    </Badge>
                  </div>
                  <span className="font-mono text-xs text-ink-3">
                    Semantic Drift: <strong className="text-ink">{typeof a.semantic_drift === "number" ? a.semantic_drift.toFixed(3) : a.semantic_drift}</strong>
                  </span>
                </div>

                {a.risk_reasons && a.risk_reasons.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {a.risk_reasons.map((r, ri) => (
                      <Badge key={ri} variant="outline" className="text-[10px] border-[var(--danger)]/40 text-[var(--danger)]">
                        {r}
                      </Badge>
                    ))}
                  </div>
                )}

                {a.replaced_words && a.replaced_words.length > 0 && (
                  <div className="text-xs">
                    <span className="text-ink-3 font-medium">Token Substitutions: </span>
                    <span className="font-mono text-[11px] text-ink">
                      {a.replaced_words.join(" · ")}
                    </span>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                  <div className="p-2.5 rounded-lg bg-surface border border-line">
                    <div className="text-[10px] font-mono uppercase text-[var(--success)] mb-1">Genesis Original</div>
                    <p className="text-xs text-ink-2 font-mono break-words">{a.original_text}</p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-surface border border-[var(--danger)]/40">
                    <div className="text-[10px] font-mono uppercase text-[var(--danger)] mb-1">Tampered Candidate</div>
                    <p className="text-xs text-ink-2 font-mono break-words">{a.tampered_text}</p>
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Forensic Inspection & Heatmaps */}
      {forensicsRes && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left: Forensic Scores & Calibrated Bayes Risk */}
          <div className="lg:col-span-5 space-y-5">
            <Card variant="elevated">
              <CardHeader className="pb-3">
                <CardTitle>
                  <Activity className="h-4 w-4 text-accent" />
                  Forensic Integrity Assessment
                </CardTitle>
                <CardDescription>
                  Multi-signal heuristics & Bayes risk calibration
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="p-3 rounded-lg bg-sunken border border-line space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-ink-3">Inspection Engine:</span>
                    <Badge variant="outline" className="font-mono text-[10px]">
                      {forensicsRes.inspection_type || "Format-Aware Dispatcher"}
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-ink-3">Format Protocol:</span>
                    <Badge variant="secondary" className="font-mono text-[10px]">
                      {forensicsRes.format || "NATIVE"}
                    </Badge>
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-ink-3">Composite Risk Score:</span>
                    <span className="font-mono font-bold text-ink">
                      {(forensicsRes.composite_score ?? cal?.posterior_tamper_probability ?? forensicsRes.anomaly_score ?? 0).toFixed(3)}
                    </span>
                  </div>
                </div>

                {cal && (
                  <div className="space-y-3 pt-2 border-t border-line/60">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-ink">Calibrated Risk Level:</span>
                      <Badge
                        variant={
                          cal.risk_level === "CLEAN"
                            ? "success"
                            : cal.risk_level === "SUSPICIOUS"
                            ? "warning"
                            : "destructive"
                        }
                        dot
                      >
                        {cal.risk_level}
                      </Badge>
                    </div>

                    <div className="space-y-1">
                      <div className="flex justify-between text-[11px] text-ink-3">
                        <span>Posterior Tamper Probability</span>
                        <span className="font-mono font-bold text-ink">
                          {((cal.posterior_probability || 0) * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="w-full bg-sunken h-2 rounded-full overflow-hidden border border-line">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${
                            cal.risk_level === "CLEAN"
                              ? "bg-[var(--success)]"
                              : cal.risk_level === "SUSPICIOUS"
                              ? "bg-[var(--warning)]"
                              : "bg-[var(--danger)]"
                          }`}
                          style={{
                            width: `${Math.min(100, (cal.posterior_probability || 0) * 100)}%`,
                          }}
                        />
                      </div>
                    </div>

                    <p className="text-[11px] text-ink-3 leading-relaxed">
                      {cal.interpretation}
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Right: Visual Forensic Heatmaps (ELA, FFT, DCT) */}
          <div className="lg:col-span-7">
            <Card variant="elevated" className="h-full flex flex-col">
              <CardHeader className="flex flex-row items-center justify-between pb-3">
                <div>
                  <CardTitle>
                    <FileSearch className="h-4 w-4 text-accent" />
                    Visual Forensic Analysis
                  </CardTitle>
                  <CardDescription>
                    High-frequency noise & compression residual visualization
                  </CardDescription>
                </div>

                {(forensicsRes.format === "JPEG" || forensicsRes.format === "PNG") && (
                  <div className="flex items-center gap-1 bg-sunken p-1 rounded-lg border border-line text-xs">
                    {forensicsRes.format === "JPEG" && (
                      <>
                        <button
                          type="button"
                          onClick={() => setActiveVisual("ela")}
                          className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                            activeVisual === "ela"
                              ? "bg-surface text-ink font-semibold shadow-xs"
                              : "text-ink-3 hover:text-ink"
                          }`}
                        >
                          ELA Matrix
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveVisual("fft")}
                          className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                            activeVisual === "fft"
                              ? "bg-surface text-ink font-semibold shadow-xs"
                              : "text-ink-3 hover:text-ink"
                          }`}
                        >
                          2D-FFT
                        </button>
                        <button
                          type="button"
                          onClick={() => setActiveVisual("dct")}
                          className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                            activeVisual === "dct"
                              ? "bg-surface text-ink font-semibold shadow-xs"
                              : "text-ink-3 hover:text-ink"
                          }`}
                        >
                          8×8 DCT
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => setActiveVisual("lsb")}
                      className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                        activeVisual === "lsb"
                          ? "bg-surface text-ink font-semibold shadow-xs"
                          : "text-ink-3 hover:text-ink"
                      }`}
                    >
                      LSB Steg
                    </button>
                  </div>
                )}
              </CardHeader>

              <CardContent className="flex-1 flex flex-col items-center justify-center min-h-[300px] gap-3">
                {(forensicsRes.format === "JPEG" || forensicsRes.format === "PNG") ? (
                  <>
                    <div className="w-full h-full bg-sunken bg-drafting-grid specimen-frame border border-line rounded-xl flex items-center justify-center p-4">
                      {activeVisual === "ela" && forensicsRes.ela_image_data ? (
                        <img
                          src={forensicsRes.ela_image_data}
                          alt="ELA Matrix"
                          className="max-h-[340px] rounded-lg shadow-sm"
                        />
                      ) : activeVisual === "fft" && forensicsRes.fft_image_data ? (
                        <img
                          src={forensicsRes.fft_image_data}
                          alt="2D-FFT Spectrum"
                          className="max-h-[340px] rounded-lg shadow-sm"
                        />
                      ) : activeVisual === "dct" && forensicsRes.dct_image_data ? (
                        <img
                          src={forensicsRes.dct_image_data}
                          alt="8x8 Block-DCT Map"
                          className="max-h-[340px] rounded-lg shadow-sm"
                        />
                      ) : (activeVisual === "lsb" || forensicsRes.format === "PNG") && forensicsRes.lsb_image_data ? (
                        <img
                          src={forensicsRes.lsb_image_data}
                          alt="LSB Steganography Bit-Plane"
                          className="max-h-[340px] rounded-lg shadow-sm"
                        />
                      ) : (
                        <span className="text-xs text-ink-3">Visual heatmap rendering unavailable.</span>
                      )}
                    </div>
                    {forensicsRes.lsb_summary && (
                      <div className="w-full p-2.5 rounded-lg bg-sunken border border-line text-[11px] font-mono text-ink-2 flex items-center justify-between gap-2">
                        <span>{forensicsRes.lsb_summary}</span>
                        <Badge variant={forensicsRes.stego_suspect ? "destructive" : "success"} className="text-[10px] shrink-0">
                          {forensicsRes.stego_suspect ? "STEGO SUSPECT" : "LSB CLEAN"}
                        </Badge>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="w-full py-12 px-6 bg-sunken/40 border border-line rounded-xl text-center space-y-2">
                    <p className="text-xs font-semibold text-ink">
                      Format-Aware Dispatch Active ({forensicsRes.format})
                    </p>
                    <p className="text-[11px] text-ink-3 max-w-sm mx-auto leading-relaxed">
                      JPEG DCT & ELA quantization passes are safely bypassed for {forensicsRes.format} assets
                      to preserve native container semantics.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
