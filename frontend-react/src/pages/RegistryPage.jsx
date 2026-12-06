import React from "react";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
} from "../components/ui/Table";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";
import { PageContainer } from "../components/ui/PageContainer";
import { TermTooltip } from "../components/ui/TermTooltip";
import {
  Search,
  Download,
  Plus,
  FileText,
  FileImage,
  FileVideo,
  FileAudio,
  Check,
  Copy,
  ArrowUpDown,
  Filter,
  ShieldCheck,
  AlertTriangle,
} from "lucide-react";

export function RegistryPage({
  files = [],
  onSelectFile,
  onNavigate,
  devState = "live",
  onAddToast,
}) {
  const [searchTerm, setSearchTerm] = React.useState("");
  const [selectedIds, setSelectedIds] = React.useState([]);
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [typeFilter, setTypeFilter] = React.useState("all");
  const [copiedId, setCopiedId] = React.useState("");

  const [sortKey, setSortKey] = React.useState(() => {
    return localStorage.getItem("darca_reg_sort") || "date_added";
  });
  const [sortAsc, setSortAsc] = React.useState(() => {
    return localStorage.getItem("darca_reg_asc") === "true";
  });

  const handleToggleSort = (key) => {
    const nextAsc = sortKey === key ? !sortAsc : true;
    setSortKey(key);
    setSortAsc(nextAsc);
    localStorage.setItem("darca_reg_sort", key);
    localStorage.setItem("darca_reg_asc", String(nextAsc));
  };

  const allFiles = React.useMemo(() => {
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
        case_ref: f.case_id ? f.case_id.slice(0, 8) : "UNASSIGNED",
        file_type: f.original_filename?.endsWith(".pdf")
          ? "application/pdf"
          : f.original_filename?.endsWith(".mp4")
          ? "video/mp4"
          : f.original_filename?.endsWith(".png")
          ? "image/png"
          : "image/jpeg",
        size_formatted: sizeFormatted,
        genesis_hash: f.genesis_hash || f.id || "",
        total_hops: f.total_hops || f.hop_count || 1,
        suite: f.suite || "ML-DSA-65 / Ed25519",
        tsa_status: isTampered ? "FLAGGED_MISMATCH" : "NOTARIZED",
        tsa_authority: "RFC 3161 TSA",
        chain_status: isTampered ? "TAMPERED" : "VALID",
        date_added: f.created_at
          ? new Date(f.created_at * 1000).toLocaleDateString("en-IN", {
              day: "2-digit",
              month: "short",
              year: "numeric",
            })
          : "Recent",
        trail: f.trail || [
          { custodian: "Primary Intake", role: "EXAMINER", time: "Intake" },
        ],
      };
    });
  }, [files, devState]);

  const filtered = React.useMemo(() => {
    return allFiles
      .filter((f) => {
        const matchesSearch =
          f.original_filename.toLowerCase().includes(searchTerm.toLowerCase()) ||
          f.file_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
          f.genesis_hash.toLowerCase().includes(searchTerm.toLowerCase());

        const matchesStatus =
          statusFilter === "all" ||
          (statusFilter === "valid" && f.chain_status === "VALID") ||
          (statusFilter === "tampered" && f.chain_status === "TAMPERED");

        const matchesType =
          typeFilter === "all" ||
          (typeFilter === "image" && f.file_type.startsWith("image/")) ||
          (typeFilter === "video" && f.file_type.startsWith("video/")) ||
          (typeFilter === "doc" && f.file_type === "application/pdf");

        return matchesSearch && matchesStatus && matchesType;
      })
      .sort((a, b) => {
        let valA = a[sortKey] || "";
        let valB = b[sortKey] || "";
        if (typeof valA === "string") valA = valA.toLowerCase();
        if (typeof valB === "string") valB = valB.toLowerCase();
        if (valA < valB) return sortAsc ? -1 : 1;
        if (valA > valB) return sortAsc ? 1 : -1;
        return 0;
      });
  }, [allFiles, searchTerm, statusFilter, typeFilter, sortKey, sortAsc]);

  const toggleSelectAll = () => {
    if (selectedIds.length === filtered.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(filtered.map((f) => f.file_id));
    }
  };

  const toggleSelectRow = (id, e) => {
    e.stopPropagation();
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const copyHash = (hash, id, e) => {
    e.stopPropagation();
    navigator.clipboard.writeText(hash);
    setCopiedId(id);
    if (onAddToast) onAddToast("Fingerprint SHA-256 copied to clipboard");
    setTimeout(() => setCopiedId(""), 2000);
  };

  const exportSelectedMetadata = () => {
    const selected = allFiles.filter((f) => selectedIds.includes(f.file_id));
    const jsonStr = JSON.stringify(selected, null, 2);
    const blob = new Blob([jsonStr], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `darca_evidence_export_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    if (onAddToast) onAddToast(`Exported ${selected.length} records`);
  };

  const getFileIcon = (fileType) => {
    if (fileType?.startsWith("image/")) return FileImage;
    if (fileType?.startsWith("video/")) return FileVideo;
    if (fileType?.startsWith("audio/")) return FileAudio;
    return FileText;
  };

  return (
    <PageContainer>
      <PageHeader
        title="Evidence Registry"
        subtitle={`WORM Cryptographic Depository · ${allFiles.length} registered specimens`}
        actions={
          <div className="flex items-center gap-2">
            {selectedIds.length > 0 && (
              <Button variant="outline" size="sm" onClick={exportSelectedMetadata}>
                <Download size={13} className="mr-1.5" />
                Export Selected ({selectedIds.length})
              </Button>
            )}
            <Button
              variant="brand"
              size="sm"
              onClick={() => onNavigate("ingest")}
            >
              <Plus size={14} className="mr-1.5" />
              Ingest Evidence
            </Button>
          </div>
        }
      />

      <Card variant="elevated">
        <CardHeader className="pb-3">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-xs font-semibold text-ink-3 uppercase mr-1 flex items-center gap-1">
                <Filter size={12} /> Filter:
              </span>
              <Button
                variant={statusFilter === "all" ? "default" : "outline"}
                size="sm"
                onClick={() => setStatusFilter("all")}
              >
                All ({allFiles.length})
              </Button>
              <Button
                variant={statusFilter === "valid" ? "default" : "outline"}
                size="sm"
                onClick={() => setStatusFilter("valid")}
              >
                Certified Intact
              </Button>
              <Button
                variant={statusFilter === "tampered" ? "destructive" : "outline"}
                size="sm"
                onClick={() => setStatusFilter("tampered")}
              >
                Flagged Mismatch
              </Button>
            </div>

            <div className="relative flex items-center">
              <Search className="absolute left-3 h-3.5 w-3.5 text-ink-3 pointer-events-none" />
              <input
                type="text"
                placeholder="Search by hash, ID, or filename..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="h-8 pl-8 pr-3 text-xs bg-sunken rounded-lg border border-line text-ink placeholder:text-ink-3 focus:outline-none focus:ring-1 focus:ring-accent w-64"
              />
            </div>
          </div>
        </CardHeader>

        <CardContent>
          {filtered.length === 0 ? (
            <div className="py-16 text-center text-xs text-ink-3 border border-dashed border-line rounded-xl bg-sunken/30">
              <ShieldCheck className="h-10 w-10 mx-auto mb-2 text-ink-3 opacity-50" />
              <div className="font-semibold text-ink text-sm">No evidence assets match criteria</div>
              <p className="mt-1 text-ink-3">Try adjusting your search terms or filter selection.</p>
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">
                    <input
                      type="checkbox"
                      checked={selectedIds.length === filtered.length && filtered.length > 0}
                      onChange={toggleSelectAll}
                      className="rounded border-line text-accent cursor-pointer"
                    />
                  </TableHead>
                  <TableHead
                    onClick={() => handleToggleSort("original_filename")}
                    className="cursor-pointer select-none"
                  >
                    <div className="flex items-center gap-1.5">
                      Specimen Details
                      <ArrowUpDown size={12} />
                    </div>
                  </TableHead>
                  <TableHead>Format</TableHead>
                  <TableHead
                    onClick={() => handleToggleSort("genesis_hash")}
                    className="cursor-pointer select-none"
                  >
                    <div className="flex items-center gap-1.5">
                      Genesis Fingerprint
                      <ArrowUpDown size={12} />
                    </div>
                  </TableHead>
                  <TableHead>Custody Hops</TableHead>
                  <TableHead align="right">Integrity Posture</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((file) => {
                  const isSelected = selectedIds.includes(file.file_id);
                  const isTampered = file.chain_status === "TAMPERED";
                  const Icon = getFileIcon(file.file_type);

                  const hashHead = file.genesis_hash ? file.genesis_hash.slice(0, 10) : "";
                  const hashRest = file.genesis_hash ? file.genesis_hash.slice(10, 22) + "..." : "—";

                  return (
                    <TableRow
                      key={file.file_id}
                      onClick={() => onSelectFile(file.file_id)}
                      isSelected={isSelected}
                      className="group cursor-pointer"
                    >
                      <TableCell onClick={(e) => toggleSelectRow(file.file_id, e)}>
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => {}}
                          className="rounded border-line text-accent cursor-pointer"
                        />
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-lg bg-sunken text-accent group-hover:bg-accent group-hover:text-white transition-colors">
                            <Icon size={16} />
                          </div>
                          <div className="min-w-0">
                            <div className="font-semibold text-ink group-hover:text-accent transition-colors">
                              {file.original_filename}
                            </div>
                            <div className="text-[11px] text-ink-3 font-mono flex items-center gap-2">
                              <span>{file.file_id}</span>
                              <span>•</span>
                              <span>{file.size_formatted}</span>
                              <span>•</span>
                              <span>{file.date_added}</span>
                            </div>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="secondary" className="font-mono text-[10px]">
                          {file.file_type?.split("/")[1]?.toUpperCase() || "RAW"}
                        </Badge>
                      </TableCell>
                      <TableCell mono>
                        <div className="flex items-center gap-2">
                          <span>
                            <span className="text-ink font-semibold">{hashHead}</span>
                            <span className="text-ink-3">{hashRest}</span>
                          </span>
                          <button
                            type="button"
                            onClick={(e) => copyHash(file.genesis_hash, file.file_id, e)}
                            className="text-ink-3 hover:text-ink opacity-0 group-hover:opacity-100 transition-opacity p-0.5"
                            title="Copy full SHA-256 hash"
                          >
                            {copiedId === file.file_id ? (
                              <Check size={13} className="text-[var(--success)]" />
                            ) : (
                              <Copy size={13} />
                            )}
                          </button>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline" className="font-mono text-[10px]">
                          {file.total_hops} hop{file.total_hops > 1 ? "s" : ""}
                        </Badge>
                      </TableCell>
                      <TableCell align="right">
                        <Badge
                          variant={isTampered ? "destructive" : "success"}
                          dot
                          pulse={isTampered}
                        >
                          {isTampered ? "FLAGGED" : "CERTIFIED INTACT"}
                        </Badge>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}

          <div className="mt-4 pt-3 border-t border-line/60 flex items-center justify-between text-xs text-ink-3">
            <span>
              Displaying {filtered.length} of {allFiles.length} registered evidence records
            </span>
            <span className="font-mono text-[11px]">Strict Tenant Boundary Isolation</span>
          </div>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
