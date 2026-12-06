import React from "react";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Badge } from "../components/ui/Badge";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "../components/ui/Card";
import { Logo } from "../components/ui/Logo";
import {
  Mail,
  Lock,
  User,
  KeyRound,
  ShieldCheck,
  Sparkles,
  Server,
  Layers,
  ArrowRight,
} from "lucide-react";
import { API_BASE, setAuthTokens } from "../utils";

export function LoginPage({ onAuthSuccess, onAddToast }) {
  const [mode, setMode] = React.useState("login"); // login | register
  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [role, setRole] = React.useState("ADMIN");
  const [passphrase, setPassphrase] = React.useState("");
  const [totpCode, setTotpCode] = React.useState("");
  const [mfaRequired, setMfaRequired] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState("");
  const [nodeHealth, setNodeHealth] = React.useState(null);

  React.useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) setNodeHealth(d);
      })
      .catch(() => {});
  }, []);

  const fillQuickLogin = (demoEmail, demoPass) => {
    setEmail(demoEmail);
    setPassword(demoPass);
    setMode("login");
    setErrorMsg("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setLoading(true);

    try {
      const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
      const payload =
        mode === "login"
          ? {
              email: email.trim(),
              password,
              totp_code: totpCode.trim() || undefined,
            }
          : {
              name: name.trim(),
              email: email.trim(),
              password,
              role,
              passphrase: passphrase || undefined,
              algo: "hybrid",
            };

      const resp = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const text = await resp.text();
      let data = {};
      try {
        data = text ? JSON.parse(text) : {};
      } catch {
        data = { error: text || `HTTP ${resp.status}` };
      }
      if (!resp.ok) {
        if (data.mfa_required) setMfaRequired(true);
        throw new Error(
          data.error || `Authentication failed (HTTP ${resp.status})`
        );
      }

      setAuthTokens(data.access_token, data.refresh_token);
      if (onAddToast) {
        onAddToast(
          `Signed in as ${data.user.name} (${data.user.role})`,
          "success"
        );
      }
      onAuthSuccess(data.user);
    } catch (err) {
      setErrorMsg(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const specs = [
    {
      num: "01",
      title: "Hybrid Post-Quantum Custody",
      detail:
        "FIPS 204 ML-DSA-65 + RFC 8032 Ed25519 signatures over canonical hash-linked blocks.",
    },
    {
      num: "02",
      title: "Zero-Knowledge Key Envelopes",
      detail:
        "Argon2id (64 MiB) passphrase key wrapping with AES-256-GCM and row-level HMAC.",
    },
    {
      num: "03",
      title: "Detached Witness & Dossiers",
      detail:
        "Signed epoch checkpoints, RFC 3161 TSA tokens, and PDF/A-1b offline bundles.",
    },
    {
      num: "04",
      title: "Format-Aware Forensics",
      detail:
        "Native PNG CRC-32, PDF incremental xref, MP4 atom audit, and calibrated P(Tampered | x).",
    },
  ];

  return (
    <div className="min-h-screen bg-canvas text-ink grid grid-cols-1 lg:grid-cols-12">
      {/* Left Column: Tactile Archival & Forensic Instrument Panel */}
      <div className="lg:col-span-7 bg-sunken bg-drafting-grid border-b lg:border-b-0 lg:border-r border-line p-8 lg:p-14 flex flex-col justify-between relative overflow-hidden">
        {/* Subtle Precision Seal Motif */}
        <svg
          viewBox="0 0 260 260"
          className="hidden xl:block absolute -right-14 top-16 w-[280px] h-[280px] text-ink opacity-[0.06] pointer-events-none"
          fill="none"
          stroke="currentColor"
        >
          <circle cx="130" cy="130" r="118" strokeWidth="1" strokeDasharray="4 4" />
          <circle cx="130" cy="130" r="92" strokeWidth="1.2" />
          <circle cx="130" cy="130" r="64" strokeWidth="0.8" strokeDasharray="2 6" />
          <path d="M130 4V28M130 232V256M4 130H28M232 130H256" strokeWidth="1.2" />
          <polygon points="130,52 197,91 197,169 130,208 63,169 63,91" strokeWidth="1" />
        </svg>

        <div className="relative z-10">
          <div className="flex items-center justify-between gap-4 mb-10">
            <div className="flex items-center gap-3">
              <Logo className="h-6 text-ink" />
              <span className="hidden sm:inline-block h-4 w-[1px] bg-line" />
              <Badge variant="outline" className="font-mono text-[10px]">
                DEPOSITORY v2.5
              </Badge>
            </div>
            <div className="inline-flex items-center gap-2">
              <Badge
                variant={nodeHealth?.status === "healthy" ? "success" : "warning"}
                dot
              >
                {nodeHealth?.status === "healthy"
                  ? `NODE ONLINE · ${nodeHealth.ledger_consistency || "VERIFIED"}`
                  : "CONNECTING..."}
              </Badge>
            </div>
          </div>

          <div className="max-w-[560px] space-y-4">
            <div className="inline-flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.14em] text-accent font-medium">
              <span className="w-4 h-[1px] bg-accent" />
              <span>ISO/IEC 27037 · FRE 902(13)/(14) · FIPS 204</span>
            </div>
            <h1 className="font-serif text-[38px] lg:text-[46px] leading-[1.08] font-medium tracking-[-0.025em] text-ink">
              Cryptographic provenance,{" "}
              <span className="italic text-accent">verified to the byte.</span>
            </h1>
            <p className="text-[14px] leading-[22px] text-ink-2 max-w-[500px]">
              Role-scoped digital evidence depository for post-quantum custody
              chains, format-native media forensics, and court-admissible
              verification dossiers.
            </p>
          </div>

          {/* Editorial Specification Ledger Cards */}
          <div className="mt-8 max-w-[580px] bg-surface/85 backdrop-blur-xs rounded-xl border border-line divide-y divide-line card-elevated">
            {specs.map((s) => (
              <div key={s.num} className="px-4 py-3 flex items-baseline gap-4">
                <span className="font-mono text-[11px] text-accent font-semibold shrink-0">
                  {s.num} //
                </span>
                <div className="min-w-0">
                  <span className="text-[13px] font-medium text-ink">{s.title}</span>
                  <span className="text-[12px] text-ink-3 ml-2">{s.detail}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 pt-6 mt-8 border-t border-line flex flex-wrap items-center justify-between gap-4 text-[11px] font-mono text-ink-3">
          <span>DARCA FORENSIC SUITE</span>
          <span>MULTI-TENANT RBAC · TOTP MFA · AWS S3 OBJECT-LOCK WORM</span>
        </div>
      </div>

      {/* Right Column: Crisp Elevated Authentication Card */}
      <div className="lg:col-span-5 flex items-center justify-center p-6 lg:p-12 bg-canvas">
        <Card variant="elevated" className="w-full max-w-[420px] border-t-4 border-t-accent p-2">
          <CardHeader className="pb-3">
            <div className="font-mono text-[10px] uppercase tracking-[0.14em] text-ink-3">
              Operator Access Control
            </div>
            <CardTitle className="text-xl font-serif">
              {mode === "login" ? "Depository Sign In" : "Register Custodian"}
            </CardTitle>
            <CardDescription>
              {mode === "login"
                ? "Enter your cryptographic credentials to begin an authenticated custody session."
                : "Initialize an operator identity and generate hybrid post-quantum keypairs."}
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4">
            {/* Quick-Fill Demo Account Badges */}
            <div className="p-2.5 rounded-lg bg-sunken border border-line space-y-1.5">
              <div className="text-[10px] font-semibold text-ink-3 uppercase tracking-wider">
                Quick Role Sign-In:
              </div>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => fillQuickLogin("admin@darca.local", "AdminPass123!")}
                  className="px-2 py-0.5 rounded text-[11px] font-mono bg-surface hover:bg-accent-tint hover:text-accent border border-line cursor-pointer transition-colors"
                >
                  Admin
                </button>
                <button
                  type="button"
                  onClick={() => fillQuickLogin("examiner@darca.local", "ExaminerPass123!")}
                  className="px-2 py-0.5 rounded text-[11px] font-mono bg-surface hover:bg-accent-tint hover:text-accent border border-line cursor-pointer transition-colors"
                >
                  Examiner
                </button>
                <button
                  type="button"
                  onClick={() => fillQuickLogin("auditor@darca.local", "AuditorPass123!")}
                  className="px-2 py-0.5 rounded text-[11px] font-mono bg-surface hover:bg-accent-tint hover:text-accent border border-line cursor-pointer transition-colors"
                >
                  Auditor
                </button>
                <button
                  type="button"
                  onClick={() => fillQuickLogin("custodian@darca.local", "CustodianPass123!")}
                  className="px-2 py-0.5 rounded text-[11px] font-mono bg-surface hover:bg-accent-tint hover:text-accent border border-line cursor-pointer transition-colors"
                >
                  Custodian
                </button>
              </div>
            </div>

            {/* Mode Switcher Tabs */}
            <div className="flex gap-1 bg-sunken p-1 rounded-lg border border-line">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setErrorMsg("");
                }}
                className={`flex-1 py-1 text-xs font-medium rounded-md transition-all cursor-pointer ${
                  mode === "login"
                    ? "bg-surface text-ink font-semibold shadow-xs"
                    : "text-ink-3 hover:text-ink"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setErrorMsg("");
                }}
                className={`flex-1 py-1 text-xs font-medium rounded-md transition-all cursor-pointer ${
                  mode === "register"
                    ? "bg-surface text-ink font-semibold shadow-xs"
                    : "text-ink-3 hover:text-ink"
                }`}
              >
                Register Identity
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {mode === "register" && (
                <Input
                  label="Full Operator Name"
                  placeholder="e.g. Dr. Jane Sterling"
                  icon={User}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  required
                />
              )}

              <Input
                label="Email Address"
                type="email"
                placeholder="operator@darca.local"
                icon={Mail}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />

              <Input
                label="Passphrase / Password"
                type="password"
                placeholder="••••••••••••"
                icon={Lock}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />

              {mode === "login" && mfaRequired && (
                <Input
                  label="MFA Authenticator Code (TOTP)"
                  placeholder="6-digit TOTP code"
                  icon={KeyRound}
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  required
                />
              )}

              {mode === "register" && (
                <div className="flex flex-col gap-1.5">
                  <label className="text-xs font-medium text-ink">
                    Requested Depository Role
                  </label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                    className="h-8.5 px-3 bg-surface border border-line rounded-lg text-xs text-ink focus:outline-none focus:ring-2 focus:ring-accent"
                  >
                    <option value="ADMIN">Lead Administrator (ADMIN)</option>
                    <option value="EXAMINER">Chief Forensic Examiner (EXAMINER)</option>
                    <option value="AUDITOR">Compliance Auditor (AUDITOR)</option>
                    <option value="CUSTODIAN">Evidence Custodian (CUSTODIAN)</option>
                    <option value="VIEWER">Read-Only Viewer (VIEWER)</option>
                  </select>
                </div>
              )}

              {errorMsg && (
                <div className="p-2.5 rounded-lg bg-[var(--danger)]/10 border border-[var(--danger)]/30 text-[11px] text-[var(--danger)] font-medium">
                  {errorMsg}
                </div>
              )}

              <Button
                type="submit"
                variant="brand"
                size="lg"
                loading={loading}
                className="w-full mt-2"
              >
                {mode === "login" ? "Enter Depository" : "Provision & Issue Keypair"}
                <ArrowRight size={14} className="ml-1" />
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
