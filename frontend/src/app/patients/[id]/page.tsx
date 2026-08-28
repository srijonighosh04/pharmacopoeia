"use client";

import React, { useEffect, useState, use } from "react";
import Link from "next/link";

interface Patient {
  id: string;
  name: string;
  age: number;
  sex: string;
  renal_function: string;
  hepatic_function: string;
}

interface DrugReferenceInfo {
  generic_name: string | null;
  drug_class: string;
  anticholinergic_score: number;
  is_sedative: boolean;
  is_renally_cleared: boolean;
  is_hepatically_cleared: boolean;
}

interface Medication {
  id: string;
  drug_name_raw: string;
  rxnorm_cui: string;
  dose: string;
  frequency: string;
  reference: DrugReferenceInfo | null;
}

interface RankedConcern {
  concern: string;
  explanation: string;
  involved_drugs: string[];
  urgency: "high" | "medium" | "low";
}

interface AgenticReport {
  executive_summary: string;
  ranked_concerns: RankedConcern[];
  cumulative_burden_summary: string;
  recommended_actions: string[];
  confidence_level: string;
}

interface Flag {
  id: string;
  flag_type: string;
  severity: number;
  involved_medication_ids: string[];
  description: string;
  evidence: {
    source: string;
    mechanism_type?: "pharmacodynamic" | "pharmacokinetic";
  };
}

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

interface PatientDetailsResponse {
  patient: Patient;
  medications: Medication[];
  latest_review: {
    id: string;
    overall_risk_score: number;
    report_json: any;
    created_at: string;
  } | null;
  active_flags: Flag[];
}

export default function PatientReviewPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  const [data, setData] = useState<PatientDetailsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Review execution states
  const [runningReview, setRunningReview] = useState(false);
  const [reviewStep, setReviewStep] = useState<string>("");
  const [reviewError, setReviewError] = useState<string | null>(null);

  // Chat states
  const [chatMessage, setChatMessage] = useState("");
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [sendingChat, setSendingChat] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [chatOpen, setChatOpen] = useState(true); // Collapsible sidebar state

  // Selected diagram elements
  const [selectedNode, setSelectedNode] = useState<Medication | null>(null);
  const [selectedLine, setSelectedLine] = useState<Flag | null>(null);
  const [hoveredLineId, setHoveredLineId] = useState<string | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  const fetchPatientDetails = () => {
    fetch(`${API_URL}/api/patients/${id}`)
      .then((res) => {
        if (!res.ok) {
          throw new Error("Unable to retrieve patient profile records.");
        }
        return res.json();
      })
      .then((resData: PatientDetailsResponse) => {
        setData(resData);
        setBackendOnline(true);
        if (resData.latest_review?.report_json?.chat_history) {
          setChatHistory(resData.latest_review.report_json.chat_history);
        } else {
          setChatHistory([]);
        }
        setLoading(false);
      })
      .catch((err) => {
        console.error(err);
        setError("Error connecting to clinical backend registry.");
        setBackendOnline(false);
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchPatientDetails();
  }, [id]);

  const handleRunReview = async () => {
    setRunningReview(true);
    setReviewError(null);
    setSelectedNode(null);
    setSelectedLine(null);
    
    try {
      // Step 1: Run Polypharmacy burden and pairwise detectors
      setReviewStep("1/2: Analysing active medications & patient clearance pathways...");
      const reviewRes = await fetch(`${API_URL}/api/patients/${id}/review`, {
        method: "POST"
      });
      if (!reviewRes.ok) {
        throw new Error("Polypharmacy burden calculation failed.");
      }

      // Step 2: Generate agentic reconciliation report
      setReviewStep("2/2: Consultation with clinical pharmacist agent...");
      const reportRes = await fetch(`${API_URL}/api/patients/${id}/generate-report`, {
        method: "POST"
      });
      if (!reportRes.ok) {
        throw new Error("Agentic report reconciliation failed.");
      }

      // Success: refresh patient data
      fetchPatientDetails();
    } catch (err: any) {
      console.error(err);
      setReviewError(err?.message || "An unexpected error occurred during review.");
    } finally {
      setRunningReview(false);
      setReviewStep("");
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatMessage.trim() || sendingChat) return;

    const userMsg = chatMessage.trim();
    setChatMessage("");
    setChatError(null);
    setSendingChat(true);

    // Optimistically update chat history
    const updatedHistory: ChatMessage[] = [...chatHistory, { role: "user", content: userMsg }];
    setChatHistory(updatedHistory);

    try {
      const res = await fetch(`${API_URL}/api/patients/${id}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          message: userMsg,
          conversation_history: chatHistory // Send prior history
        })
      });

      if (!res.ok) {
        throw new Error("Chat assistant failed to respond. Verify key setup.");
      }

      const resData = await res.json();
      setChatHistory([...updatedHistory, { role: "assistant", content: resData.response }]);
    } catch (err: any) {
      console.error(err);
      setChatError("Conversation agent failed to compile response.");
      setChatHistory(chatHistory);
    } finally {
      setSendingChat(false);
    }
  };

  // Helper to format chat message text, wrapping matched drug names in clickable diagram highlighter links
  const formatMessageContent = (text: string, medicationsList: Medication[]) => {
    if (!medicationsList || medicationsList.length === 0) return text;
    
    // Sort medications by length descending so that longer matching names take precedence (e.g. "Lisinopril 10mg" before "Lisinopril")
    const sortedMeds = [...medicationsList].sort((a, b) => b.drug_name_raw.length - a.drug_name_raw.length);
    
    let parts: (string | React.ReactNode)[] = [text];
    
    for (const med of sortedMeds) {
      // Escape special regex chars
      const escapedName = med.drug_name_raw.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&');
      const regex = new RegExp(`\\b(${escapedName})\\b`, 'gi');
      
      const newParts: (string | React.ReactNode)[] = [];
      for (const part of parts) {
        if (typeof part !== 'string') {
          newParts.push(part);
          continue;
        }
        
        const matches = [...part.matchAll(regex)];
        if (matches.length === 0) {
          newParts.push(part);
          continue;
        }
        
        let lastIndex = 0;
        for (const match of matches) {
          const matchText = match[0];
          const matchIndex = match.index!;
          
          if (matchIndex > lastIndex) {
            newParts.push(part.substring(lastIndex, matchIndex));
          }
          
          newParts.push(
            <button
              key={`${med.id}-${matchIndex}`}
              onClick={() => {
                setSelectedNode(med);
                setSelectedLine(null);
                const diagEl = document.getElementById("reaction-diagram-container");
                if (diagEl) diagEl.scrollIntoView({ behavior: "smooth" });
              }}
              className="font-mono text-[10px] font-bold text-amber-dark hover:underline cursor-pointer bg-amber-dark/5 px-1 py-0.5 border border-amber-dark/20 rounded-custom inline-block align-baseline"
            >
              {matchText}
            </button>
          );
          
          lastIndex = matchIndex + matchText.length;
        }
        
        if (lastIndex < part.length) {
          newParts.push(part.substring(lastIndex));
        }
      }
      parts = newParts;
    }
    
    return <>{parts}</>;
  };

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col bg-parchment text-ink p-6 sm:p-8 animate-pulse">
        <header className="border-b border-ink/15 pb-4 mb-6 flex justify-between items-center">
          <div className="h-4 bg-ink/10 rounded w-1/4"></div>
          <div className="h-4 bg-ink/10 rounded w-1/6"></div>
        </header>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 max-w-7xl w-full mx-auto">
          {/* Column 1 */}
          <div className="lg:col-span-5 flex flex-col gap-6">
            <div className="border border-ink/15 rounded-custom p-4 h-[120px] bg-ink/[0.005] flex flex-col gap-2">
              <div className="h-4 bg-ink/10 rounded w-1/2"></div>
              <div className="h-3 bg-ink/5 rounded w-1/3"></div>
            </div>
            <div className="border border-ink/15 rounded-custom p-4 h-[250px] bg-ink/[0.005] flex flex-col gap-3">
              <div className="h-4 bg-ink/10 rounded w-1/3"></div>
              <div className="h-10 bg-ink/5 rounded w-full"></div>
              <div className="h-10 bg-ink/5 rounded w-full"></div>
              <div className="h-10 bg-ink/5 rounded w-full"></div>
            </div>
          </div>
          {/* Column 2 */}
          <div className="lg:col-span-4 border border-ink/15 rounded-custom p-4 h-[400px] bg-ink/[0.005] flex flex-col gap-3">
            <div className="h-4 bg-ink/10 rounded w-1/2"></div>
            <div className="h-20 bg-ink/5 rounded w-full"></div>
            <div className="h-32 bg-ink/5 rounded w-full"></div>
          </div>
          {/* Column 3 */}
          <div className="lg:col-span-3 border border-ink/15 rounded-custom p-4 h-[400px] bg-ink/[0.005] flex flex-col gap-3">
            <div className="h-4 bg-ink/10 rounded w-1/2"></div>
            <div className="h-full bg-ink/5 rounded w-full"></div>
          </div>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-parchment text-ink p-8">
        <div className="w-full max-w-md border border-signal-red/20 bg-signal-red/[0.02] p-6 rounded-custom flex flex-col gap-4 text-center">
          <span className="font-mono text-xs text-signal-red font-semibold uppercase tracking-wider">REGISTRY ACCESS ERROR</span>
          <p className="font-body text-sm text-ink/95 leading-relaxed">{error || "Patient not found."}</p>
          <Link href="/" className="font-mono text-xs text-amber-dark hover:underline mt-2">
            ← Return to Registry Index
          </Link>
        </div>
      </div>
    );
  }

  const { patient, medications, latest_review, active_flags } = data;
  const agenticReport: AgenticReport | null = latest_review?.report_json?.agentic_report || null;

  // Diagram Layout coordinates calculations (Circular SVG layout matches clinical ledger visual brief)
  const DIAGRAM_SIZE = 500;
  const CENTER = DIAGRAM_SIZE / 2;
  const RADIUS = 160;

  const getCoordinates = (index: number, total: number) => {
    const angle = (2 * Math.PI * index) / total - Math.PI / 2;
    const x = CENTER + RADIUS * Math.cos(angle);
    const y = CENTER + RADIUS * Math.sin(angle);
    return { x, y };
  };

  // Get only pairwise interaction flags
  const pairwiseFlags = active_flags.filter(
    (f) => f.flag_type === "pairwise_interaction" && f.involved_medication_ids.length === 2
  );

  return (
    <div className="flex min-h-screen flex-col bg-parchment text-ink selection:bg-amber/20">
      
      {/* Top Navbar */}
      <header className="border-b border-ink/15 bg-ink/[0.01] px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Link href="/" className="font-mono text-xs text-slate hover:text-ink transition-colors">
            ← Registry Index
          </Link>
          <span className="text-slate">/</span>
          <span className="font-mono text-xs text-ink font-semibold">Ledger ID: {patient.id.slice(0, 8)}...</span>
        </div>
        <div className="flex items-center gap-4">
          {latest_review && (
            <button
              onClick={() => setChatOpen(!chatOpen)}
              className="font-mono text-xs text-amber-dark hover:text-amber-dark/80 font-semibold px-2 py-1 border border-amber-dark/25 rounded-custom hover:bg-amber-dark/5 cursor-pointer transition-colors"
            >
              {chatOpen ? "[ 💬 Close Chat ]" : "[ 💬 Consultation Chat ]"}
            </button>
          )}
          <div className="font-mono text-xs text-slate flex items-center gap-2">
            <span className={`h-1.5 w-1.5 rounded-full ${
              backendOnline === null ? "bg-slate/40 animate-pulse" :
              backendOnline ? "bg-sage" : "bg-signal-red animate-pulse"
            }`}></span>
            Risk Rating: <span className="font-semibold text-ink">{latest_review ? `${latest_review.overall_risk_score}/100` : "PENDING"}</span>
          </div>
        </div>
      </header>

      {/* Main Grid Layout */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 p-6 sm:p-8 max-w-7xl w-full mx-auto">
        
        {/* Left/Middle Content Area (Adjusts columns dynamically based on chat sidebar toggle state) */}
        <div className={`${chatOpen ? "lg:col-span-9" : "lg:col-span-12"} grid grid-cols-1 md:grid-cols-2 gap-6 transition-all duration-300`}>
          
          {/* Column A: Patient Chart, Medications, and Reaction Diagram */}
          <div className="flex flex-col gap-6">
            
            {/* Patient Card (Chart Tab Style) */}
            <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
              <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 font-mono text-[10px] text-slate uppercase font-semibold">
                Clinical Profile
              </div>
              <div className="p-4 flex flex-col gap-3">
                <div>
                  <h2 className="font-display text-2xl font-bold text-ink leading-tight">
                    {patient.name.replace("Demo Patient — ", "")}
                  </h2>
                  <p className="font-body text-xs text-slate mt-1">
                    {patient.age} years old · {patient.sex === "M" ? "Male" : "Female"}
                  </p>
                </div>
                <div className="border-t border-ink/5 pt-3 grid grid-cols-2 gap-y-2 font-mono text-[10px] text-slate">
                  <div>RENAL FUNCTION:</div>
                  <div className="text-ink font-body font-semibold text-right">
                    {patient.renal_function.replace("_", " ")}
                  </div>
                  <div>HEPATIC FUNCTION:</div>
                  <div className="text-ink font-body font-semibold text-right">
                    {patient.hepatic_function.replace("_", " ")}
                  </div>
                </div>
              </div>
            </div>

            {/* Active Medications Chart */}
            <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
              <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 flex justify-between items-center">
                <span className="font-mono text-[10px] text-slate uppercase font-semibold">
                  Medication Record ({medications.length})
                </span>
              </div>
              
              <div className="p-4 flex flex-col gap-3 max-h-[220px] overflow-y-auto">
                {medications.length === 0 ? (
                  <div className="py-6 text-center text-xs font-mono text-slate">No active medications registered.</div>
                ) : (
                  medications.map((m) => (
                    <div
                      key={m.id}
                      className="border border-ink/10 rounded-custom bg-ink/[0.01] p-3 flex flex-col gap-1 border-l-4 border-l-amber relative shadow-[0_1px_2px_rgba(32,29,26,0.02)]"
                    >
                      <span className="font-mono text-sm font-bold text-ink">{m.drug_name_raw}</span>
                      <span className="font-body text-[11px] text-slate">
                        {m.dose} — {m.frequency}
                      </span>
                    </div>
                  ))
                )}
              </div>

              {/* Run Review Action Trigger */}
              <div className="p-4 border-t border-ink/10 bg-ink/[0.01] flex flex-col gap-3">
                {runningReview ? (
                  <div className="flex flex-col gap-2 p-3 border border-amber/20 bg-amber/[0.02] rounded-custom">
                    <div className="flex items-center gap-2 font-mono text-[10px] text-amber font-semibold">
                      <div className="w-3.5 h-3.5 border-2 border-amber border-t-transparent rounded-full animate-spin"></div>
                      <span>RUNNING CLINICAL AUDIT</span>
                    </div>
                    <p className="font-body text-[11px] text-ink/80 leading-relaxed animate-pulse">
                      {reviewStep}
                    </p>
                  </div>
                ) : (
                  <button
                    onClick={handleRunReview}
                    className="w-full py-3 bg-amber hover:bg-amber/90 active:bg-amber/95 text-parchment font-mono text-xs font-semibold rounded-custom transition-colors duration-150 text-center cursor-pointer shadow-[0_1px_2px_rgba(0,0,0,0.1)]"
                  >
                    {latest_review ? "Re-Run Audit Review" : "Initialize Audit Review"}
                  </button>
                )}

                {reviewError && (
                  <div className="border border-signal-red/20 bg-signal-red/[0.02] text-signal-red font-mono text-[10px] p-3 rounded-custom">
                    {reviewError}
                  </div>
                )}
              </div>
            </div>

            {/* Interaction Reaction Diagram Container */}
            {latest_review && medications.length > 0 && (
              <div 
                id="reaction-diagram-container"
                className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden"
              >
                <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 font-mono text-[10px] text-slate uppercase font-semibold">
                  Clinical Interaction & Burden Diagram
                </div>
                
                {/* Mobile optimization callout */}
                <div className="md:hidden border-b border-amber-dark/10 bg-amber/[0.02] p-3 text-center font-mono text-[9px] text-amber-dark leading-relaxed">
                  ⚠️ Interaction diagram optimized for desktop. Swipe horizontally to view full network.
                </div>
                
                <div className="p-4 overflow-x-auto select-none bg-ink/[0.005] flex flex-col items-start md:items-center w-full min-w-0 scrollbar-thin">
                  <div className="relative mx-auto flex-shrink-0" style={{ width: DIAGRAM_SIZE, height: DIAGRAM_SIZE }}>
                    
                    {/* Central SVG Canvas for Connecting lines */}
                    <svg width={DIAGRAM_SIZE} height={DIAGRAM_SIZE} className="absolute top-0 left-0 z-10 pointer-events-none">
                      <defs>
                        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
                          <feGaussianBlur stdDeviation="3" result="blur" />
                          <feComposite in="SourceGraphic" in2="blur" operator="over" />
                        </filter>
                      </defs>

                      {pairwiseFlags.map((flag) => {
                        const idx1 = medications.findIndex((m) => m.id === flag.involved_medication_ids[0]);
                        const idx2 = medications.findIndex((m) => m.id === flag.involved_medication_ids[1]);
                        
                        if (idx1 === -1 || idx2 === -1) return null;
                        
                        const c1 = getCoordinates(idx1, medications.length);
                        const c2 = getCoordinates(idx2, medications.length);
                        
                        // Map severity to color
                        let lineColor = "#6E7B58"; // Sage (minor)
                        if (flag.severity >= 80) {
                          lineColor = "#B23A2E"; // Signal-red (major)
                        } else if (flag.severity >= 40) {
                          lineColor = "#A8672B"; // Amber (moderate)
                        }
                        
                        // Map mechanism type to dasharray
                        const isPK = flag.evidence?.mechanism_type === "pharmacokinetic";
                        const strokeDash = isPK ? "6, 6" : "none";
                        
                        const isHovered = hoveredLineId === flag.id;
                        const isSelected = selectedLine?.id === flag.id;
                        const strokeW = isSelected ? 4 : isHovered ? 3.5 : 2;

                        return (
                          <g key={flag.id}>
                            {(isHovered || isSelected) && (
                              <line
                                x1={c1.x}
                                y1={c1.y}
                                x2={c2.x}
                                y2={c2.y}
                                stroke={lineColor}
                                strokeWidth={strokeW + 4}
                                strokeOpacity={0.3}
                                filter="url(#glow)"
                              />
                            )}
                            <line
                              x1={c1.x}
                              y1={c1.y}
                              x2={c2.x}
                              y2={c2.y}
                              stroke={lineColor}
                              strokeWidth={strokeW}
                              strokeDasharray={strokeDash}
                              strokeOpacity={0.85}
                            />
                            {/* Click target overlay */}
                            <line
                              x1={c1.x}
                              y1={c1.y}
                              x2={c2.x}
                              y2={c2.y}
                              stroke="transparent"
                              strokeWidth={14}
                              className="cursor-pointer pointer-events-auto"
                              onMouseEnter={() => setHoveredLineId(flag.id)}
                              onMouseLeave={() => setHoveredLineId(null)}
                              onClick={() => {
                                setSelectedLine(flag);
                                setSelectedNode(null);
                              }}
                            />
                          </g>
                        );
                      })}
                    </svg>

                    {/* Absolute Positioned HTML Medication Nodes */}
                    {medications.map((med, index) => {
                      const coords = getCoordinates(index, medications.length);
                      const isSelected = selectedNode?.id === med.id;
                      
                      const contributesToBurden = active_flags.some(
                        (f) => f.flag_type !== "pairwise_interaction" && f.involved_medication_ids.includes(med.id)
                      );
                      
                      const borderStyle = contributesToBurden 
                        ? "border-dashed border-amber/50 bg-amber/[0.01]" 
                        : "border-solid border-ink/10 bg-parchment";
                        
                      const selectionOutline = isSelected
                        ? "outline outline-2 outline-amber outline-offset-1 z-30"
                        : "hover:border-ink/40 z-20";

                      return (
                        <button
                          key={med.id}
                          onClick={() => {
                            setSelectedNode(med);
                            setSelectedLine(null);
                          }}
                          style={{
                            left: `${coords.x}px`,
                            top: `${coords.y}px`,
                            transform: "translate(-50%, -50%)",
                            position: "absolute",
                            width: "125px"
                          }}
                          className={`text-left border border-l-4 border-l-amber p-2 shadow-[0_1px_3px_rgba(32,29,26,0.05)] rounded-custom cursor-pointer transition-all duration-150 flex flex-col gap-0.5 relative ${borderStyle} ${selectionOutline}`}
                        >
                          {contributesToBurden && (
                            <span 
                              className="absolute top-1 right-1.5 w-1.5 h-1.5 bg-amber rounded-full animate-pulse"
                              title="Cumulative burden contributor"
                            />
                          )}
                          <span className="font-mono text-[9px] font-bold text-ink leading-tight truncate">
                            {med.drug_name_raw}
                          </span>
                          <span className="font-body text-[8px] text-slate truncate">
                            {med.dose} · {med.frequency}
                          </span>
                        </button>
                      );
                    })}
                    
                  </div>
                </div>

                {/* Diagram Legend */}
                <div className="border-t border-ink/10 p-3 bg-ink/[0.01] flex flex-wrap justify-between gap-x-4 gap-y-2 font-mono text-[9px] text-slate">
                  <div className="flex flex-col gap-0.5">
                    <span className="font-semibold uppercase text-ink">Severity:</span>
                    <div className="flex gap-2">
                      <span className="flex items-center gap-1"><span className="w-2 h-2 bg-sage rounded-full"></span> Minor</span>
                      <span className="flex items-center gap-1"><span className="w-2 h-2 bg-amber rounded-full"></span> Mod</span>
                      <span className="flex items-center gap-1"><span className="w-2 h-2 bg-signal-red rounded-full"></span> Major</span>
                    </div>
                  </div>

                  <div className="flex flex-col gap-0.5">
                    <span className="font-semibold uppercase text-ink">Mechanism:</span>
                    <div className="flex gap-2">
                      <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-slate"></span> PD</span>
                      <span className="flex items-center gap-1"><span className="w-3 h-0.5 border-t border-dashed border-slate"></span> PK</span>
                    </div>
                  </div>

                  <div className="flex flex-col gap-0.5">
                    <span className="font-semibold uppercase text-ink">Burden Contributor:</span>
                    <span className="flex items-center gap-1">
                      <span className="w-3.5 h-3.5 border border-dashed border-amber rounded-custom bg-amber/5 flex items-center justify-center text-[7px] text-amber font-bold">*</span>
                      Burden Load Node
                    </span>
                  </div>
                </div>
              </div>
            )}

          </div>

          {/* Column B: Pharmacist Report details & Inspector Details Panels */}
          <div className="flex flex-col gap-6">
            
            {/* Interactive Inspector Detail Panel */}
            {latest_review && (
              <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
                <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 font-mono text-[10px] text-slate uppercase font-semibold">
                  Clinical Inspector Details
                </div>

                <div className="p-4 min-h-[140px] flex flex-col justify-center bg-parchment">
                  {!selectedNode && !selectedLine && (
                    <p className="font-body text-xs text-slate text-center leading-relaxed italic">
                      Select a medication card node or interaction line in the diagram to inspect details.
                    </p>
                  )}

                  {selectedNode && (
                    <div className="flex flex-col gap-3">
                      <div className="flex justify-between items-start border-b border-ink/5 pb-2">
                        <div>
                          <h4 className="font-display font-bold text-base text-ink">
                            {selectedNode.drug_name_raw}
                          </h4>
                          <span className="font-mono text-[9px] text-slate uppercase">
                            RxCUI: {selectedNode.rxnorm_cui}
                          </span>
                        </div>
                        <span className="font-mono text-[9px] bg-amber/10 border border-amber/20 text-amber px-2 py-0.5 rounded-custom">
                          {selectedNode.reference?.drug_class || "Class Unknown"}
                        </span>
                      </div>

                      <div className="grid grid-cols-2 gap-x-4 gap-y-2 font-mono text-[10px] text-slate">
                        <div className="flex flex-col border border-ink/5 p-2 rounded-custom bg-ink/[0.005]">
                          <span>Anticholinergic Burden:</span>
                          <span className="text-ink font-semibold text-xs mt-1">
                            ACB Score: {selectedNode.reference?.anticholinergic_score ?? 0}
                          </span>
                        </div>

                        <div className="flex flex-col border border-ink/5 p-2 rounded-custom bg-ink/[0.005]">
                          <span>CNS Sedative Load:</span>
                          <span className="text-ink font-semibold text-xs mt-1">
                            {selectedNode.reference?.is_sedative ? "Yes (Depressant)" : "No"}
                          </span>
                        </div>

                        <div className="flex flex-col border border-ink/5 p-2 rounded-custom bg-ink/[0.005]">
                          <span>Renal Pathway:</span>
                          <span className="text-ink font-semibold text-xs mt-1">
                            {selectedNode.reference?.is_renally_cleared ? "Renally Cleared" : "No"}
                          </span>
                        </div>

                        <div className="flex flex-col border border-ink/5 p-2 rounded-custom bg-ink/[0.005]">
                          <span>Hepatic Pathway:</span>
                          <span className="text-ink font-semibold text-xs mt-1">
                            {selectedNode.reference?.is_hepatically_cleared ? "Hepatically Cleared" : "No"}
                          </span>
                        </div>
                      </div>

                      <div className="border-t border-ink/5 pt-3">
                        <span className="font-mono text-[9px] text-slate uppercase block mb-1.5">
                          Active Flags involving this drug:
                        </span>
                        <div className="flex flex-col gap-1.5">
                          {active_flags.filter((f) => f.involved_medication_ids.includes(selectedNode.id)).length === 0 ? (
                            <span className="font-body text-xs text-slate italic">None</span>
                          ) : (
                            active_flags
                              .filter((f) => f.involved_medication_ids.includes(selectedNode.id))
                              .map((f) => {
                                let fColor = "text-sage bg-sage/5 border-sage/10";
                                if (f.severity >= 80) fColor = "text-signal-red bg-signal-red/5 border-signal-red/10";
                                else if (f.severity >= 40) fColor = "text-amber bg-amber/5 border-amber/10";
                                
                                return (
                                  <div
                                    key={f.id}
                                    className={`border p-2 rounded-custom font-mono text-[9px] flex justify-between items-center ${fColor}`}
                                  >
                                    <span className="font-semibold uppercase truncate max-w-[80%]">
                                      {f.flag_type.replace("_", " ")}
                                    </span>
                                    <span>Severity: {f.severity}</span>
                                  </div>
                                );
                              })
                          )}
                        </div>
                      </div>
                    </div>
                  )}

                  {selectedLine && (
                    <div className="flex flex-col gap-3">
                      <div className="flex justify-between items-start border-b border-ink/5 pb-2">
                        <div>
                          <h4 className="font-display font-bold text-base text-ink">
                            Drug-Drug Interaction Flag
                          </h4>
                          <span className="font-mono text-[9px] text-slate uppercase">
                            Pairwise Mechanism Details
                          </span>
                        </div>
                        <span className="font-mono text-[9px] bg-signal-red/10 border border-signal-red/20 text-signal-red px-2 py-0.5 rounded-custom font-semibold">
                          Severity: {selectedLine.severity}/100
                        </span>
                      </div>

                      <div className="grid grid-cols-2 gap-2 text-[10px] font-mono text-slate border-b border-ink/5 pb-3">
                        <div>INVOLVED MEDS:</div>
                        <div className="text-ink text-right font-body font-semibold">
                          {selectedLine.involved_medication_ids
                            .map((mid) => medications.find((m) => m.id === mid)?.drug_name_raw || "Unknown")
                            .join(" + ")}
                        </div>

                        <div>MECHANISM TYPE:</div>
                        <div className="text-ink text-right uppercase font-semibold">
                          {selectedLine.evidence?.mechanism_type || "Pharmacodynamic"}
                        </div>
                      </div>

                      <div className="flex flex-col gap-1 pt-1">
                        <span className="font-mono text-[9px] text-slate uppercase font-semibold">Clinical Description:</span>
                        <p className="font-body text-xs text-ink/90 leading-relaxed bg-ink/[0.005] p-2.5 border border-ink/5 rounded-custom">
                          {selectedLine.description}
                        </p>
                      </div>

                      <div className="font-mono text-[8px] text-slate flex gap-1.5 items-center">
                        <span className="uppercase">Evidence Source:</span>
                        <span className="text-ink font-semibold italic truncate">
                          {selectedLine.evidence?.source || "Clinical Pharmacist database"}
                        </span>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Active Review Details (Pharmacist Report) */}
            {latest_review && (
              <div className="flex flex-col gap-6">
                
                {/* Executive Summary & Header */}
                <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
                  <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 flex justify-between items-center">
                    <span className="font-mono text-[10px] text-slate uppercase font-semibold">
                      Pharmacist Reconciliation Report
                    </span>
                    <span className="font-mono text-[10px] text-slate">
                      Reviewed: {new Date(latest_review.created_at).toLocaleString()}
                    </span>
                  </div>
                  
                  <div className="p-4 flex flex-col gap-4">
                    {/* Executive Summary */}
                    {agenticReport ? (
                      <div className="flex flex-col gap-2">
                        <span className="font-mono text-[10px] text-slate uppercase font-semibold">Executive Summary</span>
                        <p className="font-body text-sm text-ink/90 leading-relaxed bg-ink/[0.005] p-3 border border-ink/5 rounded-custom">
                          {agenticReport.executive_summary}
                        </p>
                      </div>
                    ) : (
                      <div className="py-2 text-xs font-mono text-slate bg-amber/5 p-3 rounded-custom border border-amber/15">
                        ⚠️ Burden detection checks have run successfully, but the clinical pharmacist agent report has not been generated. Please click &ldquo;Re-Run Audit Review&rdquo; to invoke Claude.
                      </div>
                    )}

                    {/* Visual separation of Cumulative vs Pairwise */}
                    <div className="grid grid-cols-2 gap-4 text-center font-mono text-[10px] border-t border-ink/5 pt-3">
                      <div className="border border-ink/10 rounded-custom p-2 bg-ink/[0.01]">
                        <span className="text-slate uppercase">Pairwise Interactions</span>
                        <span className="block text-lg font-bold text-ink mt-1">
                          {active_flags.filter(f => f.flag_type === "pairwise_interaction").length} Active
                        </span>
                      </div>
                      <div className="border border-amber/20 rounded-custom p-2 bg-amber/[0.01]">
                        <span className="text-amber uppercase">Cumulative Burden Loads</span>
                        <span className="block text-lg font-bold text-amber mt-1">
                          {active_flags.filter(f => f.flag_type !== "pairwise_interaction").length} Flagged
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Ranked Concerns (Urgency Color Coded) */}
                {agenticReport && agenticReport.ranked_concerns?.length > 0 && (
                  <div className="flex flex-col gap-3">
                    <h3 className="font-mono text-xs font-semibold text-slate uppercase tracking-wider">
                      Ranked Clinical Concerns
                    </h3>
                    <div className="flex flex-col gap-4">
                      {agenticReport.ranked_concerns.map((rc, idx) => {
                        let barColor = "border-l-sage";
                        let badgeBg = "bg-sage/10 text-sage border-sage/20";
                        
                        if (rc.urgency === "high") {
                          barColor = "border-l-signal-red";
                          badgeBg = "bg-signal-red/10 text-signal-red border-signal-red/20 font-semibold";
                        } else if (rc.urgency === "medium") {
                          barColor = "border-l-amber";
                          badgeBg = "bg-amber/10 text-amber border-amber/20";
                        }

                        return (
                          <div
                            key={idx}
                            className={`border border-ink/10 rounded-custom bg-parchment p-4 flex flex-col gap-3 border-l-4 ${barColor} shadow-[0_1px_3px_rgba(32,29,26,0.04)]`}
                          >
                            <div className="flex justify-between items-start gap-2">
                              <span className="font-display font-bold text-base text-ink">{rc.concern}</span>
                              <span className={`font-mono text-[9px] uppercase font-semibold px-2 py-0.5 border rounded-custom ${badgeBg}`}>
                                {rc.urgency} Urgency
                              </span>
                            </div>
                            
                            <p className="font-body text-xs text-ink/90 leading-relaxed">
                              {rc.explanation}
                            </p>

                            <div className="border-t border-ink/5 pt-2 flex flex-wrap gap-2 items-center">
                              <span className="font-mono text-[9px] text-slate uppercase">Involved:</span>
                              {rc.involved_drugs.map((drug, dIdx) => (
                                <span key={dIdx} className="font-mono text-[9px] bg-ink/[0.03] border border-ink/5 text-ink px-1.5 py-0.5 rounded-custom">
                                  {drug}
                                </span>
                              ))}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Cumulative Burden Summary (Visually Distinguishable) */}
                {agenticReport && agenticReport.cumulative_burden_summary && (
                  <div className="border border-amber/20 rounded-custom bg-amber/[0.01] p-4 flex flex-col gap-3 shadow-[0_1px_2px_rgba(168,103,43,0.02)]">
                    <div className="flex items-center gap-2 border-b border-amber/10 pb-2">
                      <span className="font-mono text-[10px] bg-amber text-parchment px-2 py-0.5 rounded-custom font-semibold">
                        CUMULATIVE LOAD
                      </span>
                      <span className="font-mono text-xs font-bold text-amber uppercase tracking-wider">
                        Polypharmacy Burden Reasoning
                      </span>
                    </div>
                    <p className="font-body text-xs text-ink/90 leading-relaxed italic">
                      {agenticReport.cumulative_burden_summary}
                    </p>
                  </div>
                )}

                {/* Recommended Actions */}
                {agenticReport && agenticReport.recommended_actions?.length > 0 && (
                  <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
                    <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 font-mono text-[10px] text-slate uppercase font-semibold">
                      Clinical Action Items
                    </div>
                    <div className="p-4 flex flex-col gap-2">
                      <ul className="list-decimal list-inside font-body text-xs text-ink/95 flex flex-col gap-2">
                        {agenticReport.recommended_actions.map((act, idx) => (
                          <li key={idx} className="leading-relaxed pl-1">
                            {act}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}

              </div>
            )}

          </div>

        </div>

        {/* Right Column: Collapsible Chat Panel Sidebar (3 cols) */}
        {latest_review && chatOpen && (
          <aside className="lg:col-span-3 border-t lg:border-t-0 lg:border-l border-ink/15 pt-6 lg:pt-0 lg:pl-6 flex flex-col gap-4 h-[calc(100vh-140px)] sticky top-[90px] overflow-hidden bg-parchment">
            <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col h-full overflow-hidden">
              
              {/* Sidebar Header */}
              <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-3 flex justify-between items-center">
                <span className="font-mono text-[10px] text-ink uppercase font-bold tracking-wider">
                  Prescriber Q&A Consultation
                </span>
                <span className="h-1.5 w-1.5 rounded-full bg-sage"></span>
              </div>

              {/* Chat Message Logs Area */}
              <div className="flex-1 p-4 overflow-y-auto bg-ink/[0.005] flex flex-col gap-4">
                {chatHistory.length === 0 ? (
                  <div className="py-12 text-center text-xs font-mono text-slate leading-relaxed">
                    Consultation session active. <br />
                    Ask about clearing paths, class duplications, or simulating drug removals: <br />
                    <span className="block mt-2 italic text-[10px] text-amber">e.g. &ldquo;Why is the sedative load flagged?&rdquo;</span>
                  </div>
                ) : (
                  chatHistory.map((chat, idx) => {
                    const isUser = chat.role === "user";
                    return (
                      <div
                        key={idx}
                        className={`flex flex-col gap-1 max-w-[90%] ${isUser ? "self-end items-end" : "self-start items-start"}`}
                      >
                        <span className="font-mono text-[8px] uppercase text-slate">
                          {isUser ? "Prescriber" : "Pharmacist Agent"}
                        </span>
                        <div
                          className={`p-3 rounded-custom text-xs leading-relaxed font-body ${
                            isUser
                              ? "bg-amber text-parchment border border-amber shadow-[0_1px_2px_rgba(0,0,0,0.1)]"
                              : "bg-parchment text-ink border border-ink/10 shadow-[0_1px_2px_rgba(32,29,26,0.03)]"
                          }`}
                        >
                          {/* Formatting helper applies clickable drug nodes triggers */}
                          {isUser ? chat.content : formatMessageContent(chat.content, medications)}
                        </div>
                      </div>
                    );
                  })
                )}
                
                {/* Sending Loader state */}
                {sendingChat && (
                  <div className="self-start flex flex-col gap-1 items-start max-w-[90%]">
                    <span className="font-mono text-[8px] uppercase text-slate">Pharmacist Agent</span>
                    <div className="p-3 bg-parchment text-ink border border-ink/10 rounded-custom flex items-center gap-2 text-xs font-mono">
                      <div className="flex gap-1">
                        <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-75"></span>
                        <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-150"></span>
                        <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-225"></span>
                      </div>
                      <span>Consulting guidelines...</span>
                    </div>
                  </div>
                )}
              </div>

              {/* Chat Send Form */}
              <form onSubmit={handleSendChat} className="p-3 border-t border-ink/10 bg-parchment flex gap-2">
                <input
                  type="text"
                  value={chatMessage}
                  onChange={(e) => setChatMessage(e.target.value)}
                  placeholder="Ask a follow-up question..."
                  disabled={sendingChat}
                  className="flex-1 bg-parchment text-ink border border-ink/15 rounded-custom px-3 py-2 text-xs font-body focus:outline-none focus:border-amber/80 font-normal placeholder:text-slate/60"
                />
                <button
                  type="submit"
                  disabled={sendingChat || !chatMessage.trim()}
                  className="px-3.5 py-2 bg-amber hover:bg-amber/90 active:bg-amber/95 text-parchment font-mono text-xs font-semibold rounded-custom transition-colors cursor-pointer disabled:opacity-40"
                >
                  Send
                </button>
              </form>

              {chatError && (
                <div className="border border-signal-red/20 bg-signal-red/[0.02] text-signal-red font-mono text-[9px] p-2 text-center border-t border-ink/5">
                  {chatError}
                </div>
              )}
            </div>
          </aside>
        )}

      </main>

      {/* Persistent Disclaimer (Clinical/Precise Portfolio Voice) */}
      <div className="max-w-7xl w-full mx-auto px-6 sm:px-8 mb-6">
        <div className="border border-ink/10 bg-ink/[0.01] rounded-custom p-4">
          <span className="font-mono text-[9px] uppercase text-slate font-semibold tracking-wider block mb-1">CLINICAL RESOURCE DISCLAIMER</span>
          <p className="font-body text-xs text-slate leading-relaxed">
            Educational/portfolio tool for clinical decision-support research. Not a substitute for professional pharmacist or physician judgment. Uses public RxNorm data and demo patient records.
          </p>
        </div>
      </div>
      
      {/* Footer */}
      <footer className="border-t border-ink/15 bg-ink/[0.01] px-6 py-4 flex flex-col sm:flex-row items-center justify-between text-xs font-mono text-slate gap-2 mt-auto">
        <span>DEPARTMENT OF GERIATRICS & PHARMACOLOGY</span>
        <span className={backendOnline === false ? "text-signal-red font-bold" : ""}>
          {backendOnline === false ? "SYSTEM OFFLINE" : "SYSTEM ONLINE"}
        </span>
      </footer>

    </div>
  );
}
