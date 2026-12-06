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
import { Avatar, AvatarFallback } from "../components/ui/Avatar";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "../components/ui/Table";
import { Drawer } from "../components/ui/Drawer";
import { Dialog } from "../components/ui/Dialog";
import { Input } from "../components/ui/Input";
import {
  Copy,
  Check,
  Plus,
  Shield,
  KeyRound,
  RotateCw,
  Lock,
  ChevronDown,
  UserCheck,
  ShieldAlert,
} from "lucide-react";
import { MOCK_CUSTODIANS } from "../lib/mockData";
import { API_BASE, authFetch } from "../utils";

export function CustodiansPage({
  users = [],
  activeSigner,
  onSetActiveSigner,
  onRefresh,
  onAddToast,
  isAdmin = true,
  initialDrawerOpen = false,
}) {
  const [custodians, setCustodians] = React.useState(
    users.length > 0 ? users : MOCK_CUSTODIANS
  );

  React.useEffect(() => {
    if (users && users.length > 0) {
      setCustodians(
        users.map((u) => ({
          ...u,
          user_id: u.user_id || u.id,
          status: u.revoked_at ? "REVOKED" : "CAN_SIGN",
          suite: u.role || "CUSTODIAN",
        }))
      );
    }
  }, [users]);

  const [copiedId, setCopiedId] = React.useState("");
  const [showAddDrawer, setShowAddDrawer] = React.useState(initialDrawerOpen);
  const [showSigningPolicy, setShowSigningPolicy] = React.useState(false);

  // Add Custodian Form State
  const [newName, setNewName] = React.useState("");
  const [newRole, setNewRole] = React.useState("CUSTODIAN");
  const [newMethod, setNewMethod] = React.useState("hybrid");
  const [isSubmitting, setIsSubmitting] = React.useState(false);

  // Revoke Dialog State
  const [revokeTarget, setRevokeTarget] = React.useState(null);
  const [revokeConfirmName, setRevokeConfirmName] = React.useState("");

  const copyKey = (text, id, e) => {
    e.stopPropagation();
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(""), 1800);
    if (onAddToast) onAddToast("Public key copied to clipboard", "info");
  };

  const handleOpenAddDrawer = () => {
    setNewName("");
    setNewRole("CUSTODIAN");
    setNewMethod("hybrid");
    setShowAddDrawer(true);
  };

  const isFormValid = newName.trim().length >= 2;

  const handleIssueKeypair = async (e) => {
    e.preventDefault();
    if (!isFormValid) return;

    setIsSubmitting(true);
    try {
      const resp = await authFetch(`${API_BASE}/users/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newName.trim(),
          role: newRole,
          algo: newMethod === "hybrid" ? "hybrid" : "ed25519",
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        throw new Error(data.error || "Failed to register custodian");
      }

      const created = {
        user_id: data.user_id,
        id: data.user_id,
        name: data.name || newName.trim(),
        role: newRole,
        department: "Digital Evidence Depository",
        method:
          newMethod === "hybrid"
            ? "Hybrid (post-quantum + classical)"
            : "Classical only",
        suite:
          newMethod === "hybrid"
            ? "ML-DSA-65 with Ed25519 fallback"
            : "Ed25519 (RFC 8032)",
        public_key: data.public_key,
        status: "CAN_SIGN",
        issued_date: "Today",
      };

      setCustodians((prev) => [created, ...prev]);
      setShowAddDrawer(false);
      if (onRefresh) onRefresh();
      if (onAddToast) onAddToast(`Keypair issued for ${created.name}`, "success");
    } catch (err) {
      if (onAddToast)
        onAddToast(err.message || "Keypair registration failed", "error");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    const targetId = revokeTarget.user_id || revokeTarget.id;
    const targetName = revokeTarget.name;
    try {
      const resp = await authFetch(
        `${API_BASE}/users/${encodeURIComponent(targetId)}/revoke`,
        {
          method: "POST",
        }
      );
      if (!resp.ok) {
        const data = await resp.json().catch(() => ({}));
        throw new Error(data.error || "Failed to revoke custodian");
      }
      setCustodians((prev) =>
        prev.map((c) =>
          (c.user_id || c.id) === targetId ? { ...c, status: "REVOKED" } : c
        )
      );
      if (onRefresh) onRefresh();
      if (onAddToast) onAddToast(`Revoked access for ${targetName}`, "warning");
    } catch (err) {
      if (onAddToast) onAddToast(err.message || "Revocation failed", "error");
    } finally {
      setRevokeTarget(null);
      setRevokeConfirmName("");
    }
  };

  const handleSetActive = (c) => {
    setCustodians((prev) =>
      prev.map((item) => ({
        ...item,
        status:
          item.user_id === c.user_id
            ? "ACTIVE_SIGNER"
            : item.status === "ACTIVE_SIGNER"
            ? "CAN_SIGN"
            : item.status,
      }))
    );
    if (onSetActiveSigner) onSetActiveSigner(c);
    if (onAddToast) onAddToast(`Active signer changed to ${c.name}`, "info");
  };

  const handleRotateKey = async (c) => {
    const targetId = c.user_id || c.id;
    try {
      const resp = await authFetch(
        `${API_BASE}/users/${encodeURIComponent(targetId)}/rotate`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ algo: "hybrid" }),
        }
      );
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Key rotation failed");
      setCustodians((prev) =>
        prev.map((item) =>
          (item.user_id || item.id) === targetId
            ? { ...item, public_key: data.new_public_key }
            : item
        )
      );
      if (onRefresh) onRefresh();
      if (onAddToast) onAddToast(`Rotated keypair for ${c.name}`, "success");
    } catch (err) {
      if (onAddToast) onAddToast(err.message, "error");
    }
  };

  return (
    <PageContainer>
      <PageHeader
        title="Custodians & Signing Identities"
        subtitle={`Cryptographic Key Authorities · ${custodians.length} registered signing agents`}
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="brand"
              size="sm"
              onClick={handleOpenAddDrawer}
              disabled={!isAdmin}
            >
              <Plus size={14} className="mr-1.5" />
              Issue New Keypair
            </Button>
          </div>
        }
      />

      <Card variant="elevated">
        <CardContent className="pt-4">
          {custodians.length === 0 ? (
            <div className="py-16 text-center text-xs text-ink-3 border border-dashed border-line rounded-xl">
              <KeyRound className="h-10 w-10 mx-auto mb-2 text-ink-3 opacity-50" />
              <div className="font-semibold text-ink text-sm">No signing custodians registered</div>
              <p className="mt-1 text-ink-3">Click "Issue New Keypair" to initialize an authority.</p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Custodian Identity</TableHead>
                  <TableHead>RBAC Role</TableHead>
                  <TableHead>Cryptographic Suite</TableHead>
                  <TableHead>Public Key Fingerprint</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead align="right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {custodians.map((c) => {
                  const id = c.user_id || c.id;
                  const isRevoked = c.status === "REVOKED";
                  const isActiveSigner =
                    c.status === "ACTIVE_SIGNER" ||
                    (activeSigner && (activeSigner.user_id || activeSigner.id) === id);

                  const initials = c.name
                    ? c.name
                        .split(" ")
                        .map((n) => n[0])
                        .slice(0, 2)
                        .join("")
                    : "CU";

                  return (
                    <TableRow key={id} className="group">
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <Avatar>
                            <AvatarFallback>{initials}</AvatarFallback>
                          </Avatar>
                          <div className="min-w-0">
                            <div className="font-semibold text-ink flex items-center gap-1.5">
                              {c.name}
                              {isActiveSigner && (
                                <Badge variant="accent" dot pulse className="text-[10px] py-0">
                                  CURRENT SIGNER
                                </Badge>
                              )}
                            </div>
                            <div className="text-[11px] text-ink-3">
                              {c.email || c.department || "Digital Evidence Depository"}
                            </div>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline" className="font-mono text-[10px]">
                          {c.role || "CUSTODIAN"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <span className="text-xs text-ink-2 font-mono">
                          {c.suite || "ML-DSA-65 / Ed25519"}
                        </span>
                      </TableCell>
                      <TableCell mono>
                        <div className="flex items-center gap-2">
                          <span className="truncate max-w-[140px]">
                            {c.public_key || "pk_pending..."}
                          </span>
                          {c.public_key && (
                            <button
                              type="button"
                              onClick={(e) => copyKey(c.public_key, id, e)}
                              className="text-ink-3 hover:text-ink opacity-0 group-hover:opacity-100 transition-opacity p-0.5"
                              title="Copy public key"
                            >
                              {copiedId === id ? (
                                <Check size={13} className="text-[var(--success)]" />
                              ) : (
                                <Copy size={13} />
                              )}
                            </button>
                          )}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={
                            isRevoked
                              ? "destructive"
                              : isActiveSigner
                              ? "accent"
                              : "success"
                          }
                          dot
                          pulse={isActiveSigner}
                        >
                          {isRevoked
                            ? "REVOKED"
                            : isActiveSigner
                            ? "ACTIVE SIGNER"
                            : "CAN SIGN"}
                        </Badge>
                      </TableCell>
                      <TableCell align="right">
                        <div className="flex items-center justify-end gap-1.5">
                          {!isRevoked && !isActiveSigner && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleSetActive(c)}
                            >
                              Set Active
                            </Button>
                          )}
                          {!isRevoked && isAdmin && (
                            <>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleRotateKey(c)}
                                title="Rotate Cryptographic Keypair"
                              >
                                <RotateCw size={13} />
                              </Button>
                              <Button
                                variant="destructive"
                                size="sm"
                                onClick={() => setRevokeTarget(c)}
                              >
                                Revoke
                              </Button>
                            </>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Add Custodian Drawer */}
      <Drawer
        isOpen={showAddDrawer}
        onClose={() => setShowAddDrawer(false)}
        title="Issue New Signing Keypair"
        description="Generates an asymmetric keypair and publishes the public key to the verification registry."
        footer={
          <div className="flex items-center justify-end gap-2 w-full">
            <Button variant="outline" onClick={() => setShowAddDrawer(false)}>
              Cancel
            </Button>
            <Button
              variant="brand"
              onClick={handleIssueKeypair}
              disabled={!isFormValid || isSubmitting}
              loading={isSubmitting}
            >
              Issue Keypair
            </Button>
          </div>
        }
      >
        <form onSubmit={handleIssueKeypair} className="space-y-4 py-2">
          <Input
            label="Custodian Full Name"
            placeholder="e.g. Dr. Jane Sterling"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            required
          />

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-medium text-ink">Role Assignment</label>
            <select
              value={newRole}
              onChange={(e) => setNewRole(e.target.value)}
              className="h-8.5 px-3 bg-surface border border-line rounded-lg text-xs text-ink focus:outline-none focus:ring-2 focus:ring-accent"
            >
              <option value="ADMIN">Lead Administrator (ADMIN)</option>
              <option value="EXAMINER">Chief Forensic Examiner (EXAMINER)</option>
              <option value="AUDITOR">Compliance Auditor (AUDITOR)</option>
              <option value="CUSTODIAN">Evidence Custodian (CUSTODIAN)</option>
              <option value="VIEWER">Read-Only Viewer (VIEWER)</option>
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-medium text-ink">Signature Scheme</label>
            <div className="grid grid-cols-1 gap-2">
              <label
                className={`p-3 rounded-lg border cursor-pointer transition-all ${
                  newMethod === "hybrid"
                    ? "border-accent bg-accent-tint/30 ring-1 ring-accent"
                    : "border-line bg-surface hover:bg-sunken"
                }`}
              >
                <div className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="method"
                    checked={newMethod === "hybrid"}
                    onChange={() => setNewMethod("hybrid")}
                    className="text-accent"
                  />
                  <div className="text-xs font-semibold text-ink">
                    Hybrid Post-Quantum + Classical
                  </div>
                </div>
                <p className="text-[11px] text-ink-3 mt-1 ml-5">
                  ML-DSA-65 (NIST FIPS 204) with Ed25519 fallback. Recommended for long-term legal custody.
                </p>
              </label>

              <label
                className={`p-3 rounded-lg border cursor-pointer transition-all ${
                  newMethod === "classical"
                    ? "border-accent bg-accent-tint/30 ring-1 ring-accent"
                    : "border-line bg-surface hover:bg-sunken"
                }`}
              >
                <div className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="method"
                    checked={newMethod === "classical"}
                    onChange={() => setNewMethod("classical")}
                    className="text-accent"
                  />
                  <div className="text-xs font-semibold text-ink">Classical Only</div>
                </div>
                <p className="text-[11px] text-ink-3 mt-1 ml-5">
                  Pure Ed25519 (RFC 8032) for legacy hardware security modules.
                </p>
              </label>
            </div>
          </div>
        </form>
      </Drawer>

      {/* Revocation Confirmation Dialog */}
      <Dialog
        isOpen={Boolean(revokeTarget)}
        onClose={() => {
          setRevokeTarget(null);
          setRevokeConfirmName("");
        }}
        title={`Revoke ${revokeTarget?.name || "Custodian"}?`}
        description="Existing signatures stay valid on the immutable ledger. Future signing capability will be blocked immediately."
        confirmLabel={`Revoke Access`}
        confirmVariant="danger"
        onConfirm={handleConfirmRevoke}
      >
        <div className="space-y-3 py-2">
          <p className="text-xs text-ink-2">
            To prevent accidental revocation, type the custodian's full name (
            <span className="font-semibold text-ink">{revokeTarget?.name}</span>):
          </p>
          <Input
            placeholder={revokeTarget?.name}
            value={revokeConfirmName}
            onChange={(e) => setRevokeConfirmName(e.target.value)}
          />
        </div>
      </Dialog>
    </PageContainer>
  );
}
