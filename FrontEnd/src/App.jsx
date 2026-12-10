

import React, { useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileSpreadsheet,
  GitCompare,
  Loader2,
  Search,
  Upload,
} from "lucide-react";
import {
  compareFourApproaches,
  confirmPartMapping,
  matchSinglePart,
  uploadInvoice,
} from "./api";

const INITIAL_INVOICE = {
  invoice_number: "INV-2026-0042",
  vendor_name: "ABC Mechanical Industries",
  items: [
    {
      line_number: 1,
      quantity: 200,
      query: "SS316 Hex Bolt M10 50mm Full Thread",
      normalized_query: "stainless steel 316 hex bolt m10 50 mm fully threaded",
      mode: "hybrid_llm",
      part_code: "MP-10002",
      matched_description: "Hex head bolt, M10 × 50 mm, stainless steel 316, fully threaded",
      match_status: "EXACT",
      confidence_score: 99,
      reason: "All required specifications match: Hex head bolt, M10 diameter, 50 mm length, SS316, fully threaded.",
      missing_specifications: [],
      conflicting_specifications: [],
      candidates: [
        { part_code: "MP-10002", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, stainless steel 316, fully threaded", score: 0.99 },
        { part_code: "MP-10001", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, stainless steel 304, fully threaded", score: 0.81 },
      ],
    },
    {
      line_number: 2,
      quantity: 150,
      query: "Stainless Hex Bolt M10 50mm",
      normalized_query: "stainless hex bolt m10 50 mm",
      mode: "hybrid_llm",
      part_code: "MP-10001",
      matched_description: "Hex head bolt, M10 × 50 mm, stainless steel 304, fully threaded",
      match_status: "AMBIGUOUS",
      confidence_score: 68,
      reason: "Multiple stainless M10 × 50 mm bolts match (304 vs 316; fully vs partially threaded).",
      missing_specifications: ["Stainless grade (304 or 316)", "Thread type (fully or partially threaded)"],
      conflicting_specifications: [],
      candidates: [
        { part_code: "MP-10001", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, stainless steel 304, fully threaded", score: 0.84 },
        { part_code: "MP-10002", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, stainless steel 316, fully threaded", score: 0.83 },
        { part_code: "MP-10004", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, stainless steel 304, partially threaded", score: 0.79 },
      ],
    },
    {
      line_number: 3,
      quantity: 40,
      query: "6205 Rubber Sealed Bearing C3",
      normalized_query: "6205 rubber sealed bearing c3",
      mode: "hybrid_llm",
      part_code: "MP-10014",
      matched_description: "Deep groove ball bearing, 6205-2RS, 25 × 52 × 15 mm, C3 clearance",
      match_status: "EXACT",
      confidence_score: 98,
      reason: "6205 series with 2RS rubber seals and C3 internal clearance matches MP-10014.",
      missing_specifications: [],
      conflicting_specifications: [],
      candidates: [
        { part_code: "MP-10014", part_type: "bearing", description: "Deep groove ball bearing, 6205-2RS, 25 × 52 × 15 mm, C3 clearance", score: 0.98 },
        { part_code: "MP-10012", part_type: "bearing", description: "Deep groove ball bearing, 6205-2RS, 25 × 52 × 15 mm, rubber sealed", score: 0.85 },
      ],
    },
    {
      line_number: 4,
      quantity: 500,
      query: "Nitrile O-Ring 25 × 3mm",
      normalized_query: "nbr o-ring 25 × 3 mm",
      mode: "hybrid_llm",
      part_code: "MP-10016",
      matched_description: "O-ring seal, 25 mm ID × 3 mm cross-section, NBR, 70 Shore A",
      match_status: "AMBIGUOUS",
      confidence_score: 72,
      reason: "Matches 25 mm ID × 3 mm NBR O-ring, but Shore A hardness (70 vs 90) is not stated.",
      missing_specifications: ["Shore A hardness (70 Shore A vs 90 Shore A)"],
      conflicting_specifications: [],
      candidates: [
        { part_code: "MP-10016", part_type: "o-ring", description: "O-ring seal, 25 mm ID × 3 mm cross-section, NBR, 70 Shore A", score: 0.86 },
        { part_code: "MP-10018", part_type: "o-ring", description: "O-ring seal, 25 mm ID × 3 mm cross-section, NBR, 90 Shore A", score: 0.85 },
      ],
    },
    {
      line_number: 5,
      quantity: 100,
      query: "Hex Bolt M10 75mm SS304",
      normalized_query: "hex bolt m10 75 mm stainless steel 304",
      mode: "hybrid_llm",
      part_code: null,
      matched_description: null,
      match_status: "NO MATCH",
      confidence_score: 22,
      reason: "No 75 mm length M10 SS304 hex bolt exists in master catalog (available lengths: 50, 55, 60 mm).",
      missing_specifications: [],
      conflicting_specifications: ["Length 75 mm not in catalog"],
      candidates: [
        { part_code: "MP-10010", part_type: "bolt", description: "Hex head bolt, M10 × 60 mm, stainless steel 304, fully threaded", score: 0.72 },
      ],
    },
    {
      line_number: 6,
      quantity: 300,
      query: "Carbon Steel Bolt M10 50mm 8.8 Zinc",
      normalized_query: "carbon steel bolt m10 50 mm 8.8 zinc",
      mode: "hybrid_llm",
      part_code: "MP-10008",
      matched_description: "Hex head bolt, M10 × 50 mm, carbon steel, grade 8.8, zinc plated",
      match_status: "EXACT",
      confidence_score: 97,
      reason: "Matches M10 × 50 mm carbon steel grade 8.8 hex bolt with zinc plated finish.",
      missing_specifications: [],
      conflicting_specifications: [],
      candidates: [
        { part_code: "MP-10008", part_type: "bolt", description: "Hex head bolt, M10 × 50 mm, carbon steel, grade 8.8, zinc plated", score: 0.97 },
      ],
    },
  ],
};

function classifyBucket(item, greenMin, yellowMin) {
  const score = Math.round(item.confidence_score ?? 0);
  const hasPart = Boolean(item.part_code);
  if (hasPart && score >= greenMin && item.match_status !== "NO MATCH") {
    return "HIGH";
  }
  if (hasPart && score >= yellowMin && item.match_status !== "NO MATCH") {
    return "REVIEW";
  }
  return "LOW";
}

export default function App() {
  const fileInputRef = useRef(null);

  const [invoice, setInvoice] = useState(INITIAL_INVOICE);
  const [isSampleInvoice, setIsSampleInvoice] = useState(true);
  const [filter, setFilter] = useState("ALL"); // ALL | HIGH | REVIEW | LOW
  const [greenThreshold, setGreenThreshold] = useState(90);
  const [yellowThreshold, setYellowThreshold] = useState(60);
  const [expandedLine, setExpandedLine] = useState(null);

  const [searchMode, setSearchMode] = useState("hybrid_llm");
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  // Review state per line_number
  const [selectedCodes, setSelectedCodes] = useState({});
  const [reviewerNotes, setReviewerNotes] = useState({});
  const [confirmedLines, setConfirmedLines] = useState({});
  const [savingLine, setSavingLine] = useState(null);

  // Quick Single-Query & 4-Approach Compare bar
  const [testQuery, setTestQuery] = useState("");
  const [testingQuery, setTestingQuery] = useState(false);
  const [compareResults, setCompareResults] = useState(null);

  const enrichedItems = useMemo(() => {
    return (invoice.items || []).map((item) => {
      const uiBucket = classifyBucket(item, greenThreshold, yellowThreshold);
      return { ...item, uiBucket };
    });
  }, [invoice.items, greenThreshold, yellowThreshold]);

  const counts = useMemo(() => {
    return {
      HIGH: enrichedItems.filter((i) => i.uiBucket === "HIGH").length,
      REVIEW: enrichedItems.filter((i) => i.uiBucket === "REVIEW").length,
      LOW: enrichedItems.filter((i) => i.uiBucket === "LOW").length,
    };
  }, [enrichedItems]);

  const visibleItems = useMemo(() => {
    if (filter === "ALL") return enrichedItems;
    return enrichedItems.filter((i) => i.uiBucket === filter);
  }, [enrichedItems, filter]);

  async function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setErrorMsg("");
    setExpandedLine(null);
    setConfirmedLines({});
    try {
      const data = await uploadInvoice(file, searchMode, 6);
      setIsSampleInvoice(false);
      setInvoice({
        invoice_number: data.invoice_number || file.name,
        vendor_name: data.vendor_name || "Uploaded Invoice",
        items: data.items || [],
      });
      setFilter("ALL");
    } catch (err) {
      setErrorMsg(err.message || "Failed to process invoice.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleConfirmMapping(item) {
    const chosenCode = selectedCodes[item.line_number] ?? item.part_code;
    if (!chosenCode) {
      setErrorMsg("Select a valid candidate part code before confirming.");
      return;
    }

    setSavingLine(item.line_number);
    setErrorMsg("");
    try {
      await confirmPartMapping({
        invoice_id: invoice.invoice_number,
        raw_query: item.query,
        normalized_query: item.normalized_query || item.query.toLowerCase(),
        part_code: chosenCode,
        reviewer_note: reviewerNotes[item.line_number] || "Confirmed via Invoice Intelligence UI",
      });
      setConfirmedLines((prev) => ({ ...prev, [item.line_number]: chosenCode }));
    } catch (err) {
      setErrorMsg(err.message || "Failed to save confirmation.");
    } finally {
      setSavingLine(null);
    }
  }

  async function handleQuickMatch(e) {
    e.preventDefault();
    if (!testQuery.trim()) return;
    setTestingQuery(true);
    setErrorMsg("");
    setCompareResults(null);
    try {
      const single = await matchSinglePart(testQuery.trim(), searchMode, 6);
      setIsSampleInvoice(false);
      setInvoice({
        invoice_number: "AD-HOC-QUERY",
        vendor_name: "Single Part Lookup",
        items: [{ ...single, line_number: 1 }],
      });
      setFilter("ALL");
      setExpandedLine(1);
    } catch (err) {
      setErrorMsg(err.message || "Query failed.");
    } finally {
      setTestingQuery(false);
    }
  }

  async function handleCompareAll() {
    if (!testQuery.trim()) return;
    setTestingQuery(true);
    setErrorMsg("");
    try {
      const results = await compareFourApproaches(testQuery.trim(), 5);
      setCompareResults(results);
    } catch (err) {
      setErrorMsg(err.message || "Comparison failed.");
    } finally {
      setTestingQuery(false);
    }
  }

  function exportJsonSummary() {
    const blob = new Blob([JSON.stringify(invoice, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${invoice.invoice_number || "invoice"}-matched.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="min-h-screen bg-[#121212] text-zinc-100 py-8 px-4 sm:px-6">
      <div className="max-w-3xl mx-auto space-y-6">
        {/* Top Upload & Query Controls */}
        <div className="bg-[#1b1b1c] border border-zinc-800 rounded-2xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h1 className="text-lg font-semibold text-white">SpecMatch AI</h1>
              <p className="text-xs text-zinc-400">
                Upload PDF / Excel / Image invoice or test individual part specifications
              </p>
            </div>

            <div className="flex items-center gap-2">
              <select
                value={searchMode}
                onChange={(e) => setSearchMode(e.target.value)}
                className="bg-[#252526] border border-zinc-700 text-xs text-zinc-200 rounded-lg px-2.5 py-2 focus:outline-none focus:border-zinc-500"
              >
                <option value="hybrid_llm">Hybrid + LLM</option>
                <option value="hybrid">Hybrid Search</option>
                <option value="vector">Vector Search</option>
                <option value="keyword">Keyword Search</option>
              </select>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.xlsx,.xls,.csv,.png,.jpg,.jpeg"
                onChange={handleFileChange}
                className="hidden"
              />
              <button
                type="button"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-medium px-3.5 py-2 rounded-lg transition"
              >
                {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                {uploading ? "Processing..." : "Upload Invoice"}
              </button>
            </div>
          </div>

          {/* Single Query + 4-Approach Compare Bar */}
          <form onSubmit={handleQuickMatch} className="flex flex-col sm:flex-row gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={testQuery}
                onChange={(e) => setTestQuery(e.target.value)}
                placeholder="Test part query (e.g., SS316 hex bolt, 10 mm diameter, 50 mm long, full thread)"
                className="w-full bg-[#252526] border border-zinc-700 rounded-lg pl-9 pr-3 py-2 text-xs text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-zinc-500"
              />
            </div>
            <button
              type="submit"
              disabled={testingQuery}
              className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-xs font-medium px-3 py-2 rounded-lg transition"
            >
              Match
            </button>
            <button
              type="button"
              disabled={testingQuery}
              onClick={handleCompareAll}
              className="inline-flex items-center justify-center gap-1.5 bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-xs font-medium px-3 py-2 rounded-lg transition"
            >
              <GitCompare className="w-3.5 h-3.5" />
              Compare 4 Modes
            </button>
          </form>

          {errorMsg && (
            <div className="bg-red-950/50 border border-red-800 text-red-300 text-xs rounded-lg px-3 py-2">
              {errorMsg}
            </div>
          )}

          {/* Optional 4-Approach Comparison Table */}
          {compareResults && (
            <div className="bg-[#161617] border border-zinc-800 rounded-xl p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-zinc-300">
                  4-Approach Benchmark: <span className="text-zinc-400">"{testQuery}"</span>
                </span>
                <button
                  type="button"
                  onClick={() => setCompareResults(null)}
                  className="text-xs text-zinc-500 hover:text-zinc-300"
                >
                  Close
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-zinc-800 text-zinc-400">
                      <th className="py-1.5 pr-3">Mode</th>
                      <th className="py-1.5 pr-3">Part Code</th>
                      <th className="py-1.5 pr-3">Status</th>
                      <th className="py-1.5 pr-3">Score</th>
                      <th className="py-1.5">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-800/70">
                    {compareResults.map((r) => (
                      <tr key={r.mode}>
                        <td className="py-2 pr-3 font-mono text-zinc-200">{r.mode}</td>
                        <td className="py-2 pr-3 font-medium text-emerald-400">
                          {r.part_code ||
                            (r.candidates || []).find((candidate) =>
                              r.reason?.includes(candidate.part_code)
                            )?.part_code ||
                            "—"}
                        </td>
                        <td className="py-2 pr-3">{r.match_status}</td>
                        <td className="py-2 pr-3">{Math.round(r.confidence_score)}%</td>
                        <td className="py-2 text-zinc-400">{r.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Main Invoice Intelligence Card (Matches Screenshot Mockup) */}
        <div className="bg-[#1b1b1c] border border-zinc-800 rounded-2xl p-5 sm:p-6 shadow-xl space-y-6">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-xl font-semibold text-white tracking-tight">
                Invoice Intelligence
              </h2>
              <p className="text-sm text-zinc-400 mt-0.5">
                {invoice.invoice_number} · {enrichedItems.length} line items
              </p>
              {isSampleInvoice && (
                <p className="text-xs text-amber-300 mt-1">
                  Sample data — these scores are illustrative. Upload an invoice or run a search for live results.
                </p>
              )}
            </div>

            <button
              type="button"
              onClick={exportJsonSummary}
              title="Export matched JSON"
              className="p-2 rounded-lg bg-[#232b24] hover:bg-[#2c382e] text-emerald-400 border border-emerald-900/50 transition"
            >
              <FileSpreadsheet className="w-4 h-4" />
            </button>
          </div>

          {/* 3 Summary Bucket Cards */}
          <div className="grid grid-cols-3 gap-3">
            <button
              type="button"
              onClick={() => setFilter(filter === "HIGH" ? "ALL" : "HIGH")}
              className={`text-left bg-[#242426] rounded-xl p-4 border transition ${
                filter === "HIGH" ? "border-emerald-500/70" : "border-zinc-800 hover:border-zinc-700"
              }`}
            >
              <div className="text-3xl font-bold text-[#22c55e]">{counts.HIGH}</div>
              <div className="text-xs text-zinc-400 mt-1">High confidence</div>
            </button>

            <button
              type="button"
              onClick={() => setFilter(filter === "REVIEW" ? "ALL" : "REVIEW")}
              className={`text-left bg-[#242426] rounded-xl p-4 border transition ${
                filter === "REVIEW" ? "border-amber-500/70" : "border-zinc-800 hover:border-zinc-700"
              }`}
            >
              <div className="text-3xl font-bold text-[#f59e0b]">{counts.REVIEW}</div>
              <div className="text-xs text-zinc-400 mt-1">Needs review</div>
            </button>

            <button
              type="button"
              onClick={() => setFilter(filter === "LOW" ? "ALL" : "LOW")}
              className={`text-left bg-[#242426] rounded-xl p-4 border transition ${
                filter === "LOW" ? "border-red-500/70" : "border-zinc-800 hover:border-zinc-700"
              }`}
            >
              <div className="text-3xl font-bold text-[#ef4444]">{counts.LOW}</div>
              <div className="text-xs text-zinc-400 mt-1">Low confidence</div>
            </button>
          </div>

          {/* Filter Pills */}
          <div className="flex items-center gap-2">
            {[
              { id: "ALL", label: "All" },
              { id: "HIGH", label: "High" },
              { id: "REVIEW", label: "Review" },
              { id: "LOW", label: "Low" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-medium transition ${
                  filter === tab.id
                    ? "bg-zinc-800 text-white border border-zinc-600"
                    : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Line Items List */}
          <div className="space-y-3">
            {visibleItems.map((item) => {
              const score = Math.round(item.confidence_score ?? 0);
              const isExpanded = expandedLine === item.line_number;
              const confirmedCode = confirmedLines[item.line_number];

              const colorConfig =
                item.uiBucket === "HIGH"
                  ? {
                      text: "text-[#22c55e]",
                      bar: "bg-[#22c55e]",
                      sublabel: confirmedCode ? `Confirmed: ${confirmedCode}` : "High confidence",
                      codePrefix: `Matched: ${confirmedCode || item.part_code}`,
                    }
                  : item.uiBucket === "REVIEW"
                  ? {
                      text: "text-[#f59e0b]",
                      bar: "bg-[#eab308]",
                      sublabel: confirmedCode ? `Confirmed: ${confirmedCode}` : "Manual review required",
                      codePrefix: `Candidate: ${confirmedCode || item.part_code}`,
                    }
                  : {
                      text: "text-[#ef4444]",
                      bar: "bg-[#ef4444]",
                      sublabel: confirmedCode ? `Confirmed: ${confirmedCode}` : "Unresolved",
                      codePrefix: confirmedCode
                        ? `Confirmed: ${confirmedCode}`
                        : item.part_code
                        ? `Low candidate: ${item.part_code}`
                        : "No matching code",
                    };

              return (
                <div
                  key={item.line_number}
                  className="bg-[#242426] border border-zinc-800/90 rounded-xl overflow-hidden transition"
                >
                  {/* Card Summary Header */}
                  <button
                    type="button"
                    onClick={() => setExpandedLine(isExpanded ? null : item.line_number)}
                    className="w-full text-left p-4 hover:bg-zinc-800/40 transition"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <div className="text-sm font-semibold text-white">
                          {item.query}
                          {item.quantity ? (
                            <span className="ml-2 text-xs font-normal text-zinc-400">
                              (Qty: {item.quantity})
                            </span>
                          ) : null}
                        </div>
                        <div className="text-xs text-zinc-300 mt-1">{colorConfig.codePrefix}</div>
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <span className={`text-lg font-bold ${colorConfig.text}`}>{score}%</span>
                        {isExpanded ? (
                          <ChevronUp className="w-4 h-4 text-zinc-400" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-zinc-400" />
                        )}
                      </div>
                    </div>

                    {/* Progress Bar */}
                    <div className="w-full h-1.5 bg-zinc-700/80 rounded-full overflow-hidden mt-3">
                      <div
                        className={`h-full rounded-full transition-all duration-300 ${colorConfig.bar}`}
                        style={{ width: `${Math.max(4, Math.min(100, score))}%` }}
                      />
                    </div>

                    {/* Bottom Status Label */}
                    <div className={`text-xs font-medium mt-2.5 ${colorConfig.text}`}>
                      {colorConfig.sublabel}
                    </div>
                  </button>

                  {/* Expanded Inspection & Human-in-the-Loop Confirmation Panel */}
                  {isExpanded && (
                    <div className="border-t border-zinc-800 bg-[#1c1c1e] p-4 space-y-3 text-xs">
                      <div>
                        <span className="text-zinc-400 font-medium">AI Reasoning: </span>
                        <span className="text-zinc-200">{item.reason}</span>
                      </div>

                      {item.matched_description && (
                        <div>
                          <span className="text-zinc-400 font-medium">Master Description: </span>
                          <span className="text-zinc-200">{item.matched_description}</span>
                        </div>
                      )}

                      {item.missing_specifications?.length > 0 && (
                        <div className="text-amber-300">
                          <span className="font-medium">Missing Specs: </span>
                          {item.missing_specifications.join(", ")}
                        </div>
                      )}

                      {item.conflicting_specifications?.length > 0 && (
                        <div className="text-red-400">
                          <span className="font-medium">Conflicting Specs: </span>
                          {item.conflicting_specifications.join(", ")}
                        </div>
                      )}

                      {/* Candidate Selector + Confirm Mapping to PostgreSQL */}
                      <div className="pt-2 border-t border-zinc-800/80 flex flex-col sm:flex-row gap-2">
                        <select
                          value={selectedCodes[item.line_number] ?? item.part_code ?? ""}
                          onChange={(e) =>
                            setSelectedCodes((prev) => ({
                              ...prev,
                              [item.line_number]: e.target.value,
                            }))
                          }
                          className="flex-1 bg-[#262629] border border-zinc-700 rounded-lg px-2.5 py-1.5 text-zinc-200 focus:outline-none"
                        >
                          <option value="">-- Select part code to confirm --</option>
                          {(item.candidates || []).map((cand) => (
                            <option key={cand.part_code} value={cand.part_code}>
                              {cand.part_code} — {cand.description}
                            </option>
                          ))}
                        </select>

                        <input
                          type="text"
                          value={reviewerNotes[item.line_number] ?? ""}
                          onChange={(e) =>
                            setReviewerNotes((prev) => ({
                              ...prev,
                              [item.line_number]: e.target.value,
                            }))
                          }
                          placeholder="Reviewer note (optional)"
                          className="sm:w-48 bg-[#262629] border border-zinc-700 rounded-lg px-2.5 py-1.5 text-zinc-200 placeholder-zinc-500 focus:outline-none"
                        />

                        <button
                          type="button"
                          disabled={savingLine === item.line_number}
                          onClick={() => handleConfirmMapping(item)}
                          className="inline-flex items-center justify-center gap-1.5 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-medium px-3 py-1.5 rounded-lg transition"
                        >
                          {savingLine === item.line_number ? (
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <CheckCircle2 className="w-3.5 h-3.5" />
                          )}
                          {confirmedCode ? "Saved" : "Confirm"}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Confidence Threshold Settings Sliders */}
          <div className="pt-3 border-t border-zinc-800 space-y-4">
            <h3 className="text-sm font-semibold text-white">Confidence threshold settings</h3>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-zinc-400">Green — minimum score</span>
                <span className="font-semibold text-white">{greenThreshold}%</span>
              </div>
              <input
                type="range"
                min={50}
                max={100}
                value={greenThreshold}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setGreenThreshold(val);
                  if (yellowThreshold > val - 5) {
                    setYellowThreshold(Math.max(10, val - 5));
                  }
                }}
                className="w-full threshold-slider"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-zinc-400">Yellow — minimum score</span>
                <span className="font-semibold text-white">{yellowThreshold}%</span>
              </div>
              <input
                type="range"
                min={10}
                max={Math.min(95, greenThreshold - 5)}
                value={yellowThreshold}
                onChange={(e) => {
                  setYellowThreshold(Math.min(Number(e.target.value), greenThreshold - 5));
                }}
                className="w-full threshold-slider"
              />
            </div>

            <p className="text-xs text-zinc-400">
              Adjust the thresholds or click an invoice item to inspect its matching explanation.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
