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

interface Medication {
  id: string;
  drug_name_raw: string;
  rxnorm_cui: string;
  dose: string;
  frequency: string;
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
  evidence: any;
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

  const fetchPatientDetails = () => {
    fetch(`http://localhost:8000/api/patients/${id}`)
      .then((res) => {
        if (!res.ok) {
          throw new Error("Unable to retrieve patient profile records.");
        }
        return res.json();
      })
      .then((resData: PatientDetailsResponse) => {
        setData(resData);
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
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchPatientDetails();
  }, [id]);

  const handleRunReview = async () => {
    setRunningReview(true);
    setReviewError(null);
    
    try {
      // Step 1: Run Polypharmacy burden and pairwise detectors
      setReviewStep("1/2: Analysing active medications & patient clearance pathways...");
      const reviewRes = await fetch(`http://localhost:8000/api/patients/${id}/review`, {
        method: "POST"
      });
      if (!reviewRes.ok) {
        throw new Error("Polypharmacy burden calculation failed.");
      }

      // Step 2: Generate agentic reconciliation report
      setReviewStep("2/2: Consultation with clinical pharmacist agent...");
      const reportRes = await fetch(`http://localhost:8000/api/patients/${id}/generate-report`, {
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
      const res = await fetch(`http://localhost:8000/api/patients/${id}/chat`, {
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
      // Rollback optimistic update on failure to keep log aligned
      setChatHistory(chatHistory);
    } finally {
      setSendingChat(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-parchment text-ink font-mono text-xs gap-3">
        <div className="w-6 h-6 border-2 border-amber border-t-transparent rounded-full animate-spin"></div>
        <span>Opening patient ledger...</span>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-parchment text-ink p-8">
        <div className="w-full max-w-md border border-signal-red/20 bg-signal-red/[0.02] p-6 rounded-custom flex flex-col gap-4 text-center">
          <span className="font-mono text-xs text-signal-red font-semibold uppercase tracking-wider">REGISTRY ACCESS ERROR</span>
          <p className="font-body text-sm text-ink/95 leading-relaxed">{error || "Patient not found."}</p>
          <Link href="/" className="font-mono text-xs text-amber hover:underline mt-2">
            ← Return to Registry Index
          </Link>
        </div>
      </div>
    );
  }

  const { patient, medications, latest_review, active_flags } = data;
  const agenticReport: AgenticReport | null = latest_review?.report_json?.agentic_report || null;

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
        <div className="font-mono text-xs text-slate">
          Risk Rating: <span className="font-semibold text-ink">{latest_review ? `${latest_review.overall_risk_score}/100` : "PENDING"}</span>
        </div>
      </header>

      {/* Main Grid Layout */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 p-6 sm:p-8 max-w-7xl w-full mx-auto">
        
        {/* Left Column: Patient Chart & Meds (5 cols) */}
        <section className="lg:col-span-5 flex flex-col gap-6">
          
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
            
            <div className="p-4 flex flex-col gap-3 max-h-[350px] overflow-y-auto">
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

        </section>

        {/* Right Column: Audit Results & Chat (7 cols) */}
        <section className="lg:col-span-7 flex flex-col gap-6">
          
          {/* No Review State */}
          {!latest_review && !runningReview && (
            <div className="border border-ink/10 border-dashed rounded-custom py-24 px-6 flex flex-col items-center justify-center text-center gap-3 bg-ink/[0.005]">
              <span className="font-mono text-xs text-slate font-semibold uppercase tracking-wider">Awaiting Audit</span>
              <p className="font-body text-sm text-ink/70 leading-relaxed max-w-sm">
                No active audit review exists for {patient.name.replace("Demo Patient — ", "")}. Click &ldquo;Initialize Audit Review&rdquo; to execute cumulative burden and interaction detectors.
              </p>
            </div>
          )}

          {/* Active Review Details */}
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
                        badgeBg = "bg-signal-red/10 text-signal-red border-signal-red/20";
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

              {/* Prescriber Follow-Up Chat Box */}
              <div className="border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.06)] flex flex-col overflow-hidden">
                <div className="border-b border-ink/15 bg-ink/[0.02] px-4 py-2.5 font-mono text-[10px] text-slate uppercase font-semibold">
                  Prescriber Consultation Chat (Grounding Guarded)
                </div>

                {/* Chat Log area */}
                <div className="p-4 flex flex-col gap-4 max-h-[300px] overflow-y-auto bg-ink/[0.005]">
                  {chatHistory.length === 0 ? (
                    <div className="py-6 text-center text-xs font-mono text-slate leading-relaxed">
                      No active messages in ledger session. <br /> Ask details like: &ldquo;Why is the sedative load flagged?&rdquo;
                    </div>
                  ) : (
                    chatHistory.map((chat, idx) => {
                      const isUser = chat.role === "user";
                      return (
                        <div
                          key={idx}
                          className={`flex flex-col gap-1 max-w-[85%] ${isUser ? "self-end items-end" : "self-start items-start"}`}
                        >
                          <span className="font-mono text-[8px] uppercase text-slate">
                            {isUser ? "Prescriber" : "Pharmacist Assistant"}
                          </span>
                          <p
                            className={`p-3 rounded-custom text-xs leading-relaxed ${
                              isUser
                                ? "bg-amber text-parchment border border-amber"
                                : "bg-parchment text-ink border border-ink/10 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                            }`}
                          >
                            {chat.content}
                          </p>
                        </div>
                      );
                    })
                  )}
                  {sendingChat && (
                    <div className="self-start flex flex-col gap-1 items-start max-w-[85%]">
                      <span className="font-mono text-[8px] uppercase text-slate">Pharmacist Assistant</span>
                      <div className="p-3 bg-parchment text-ink border border-ink/10 rounded-custom flex items-center gap-2 text-xs font-mono">
                        <div className="flex gap-1">
                          <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-75"></span>
                          <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-150"></span>
                          <span className="w-1.5 h-1.5 bg-slate rounded-full animate-bounce delay-225"></span>
                        </div>
                        <span>Reviewing clinical reference guidelines...</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Chat input form */}
                <form onSubmit={handleSendChat} className="p-3 border-t border-ink/10 bg-parchment flex gap-2">
                  <input
                    type="text"
                    value={chatMessage}
                    onChange={(e) => setChatMessage(e.target.value)}
                    placeholder="Consult assistant on cumulative factors..."
                    disabled={sendingChat}
                    className="flex-1 bg-parchment text-ink border border-ink/15 rounded-custom px-3 py-2 text-xs font-body focus:outline-none focus:border-amber/80 font-normal placeholder:text-slate/60"
                  />
                  <button
                    type="submit"
                    disabled={sendingChat || !chatMessage.trim()}
                    className="px-4 py-2 bg-amber hover:bg-amber/90 active:bg-amber/95 text-parchment font-mono text-xs font-semibold rounded-custom transition-colors cursor-pointer disabled:opacity-40"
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

            </div>
          )}

        </section>

      </main>
      
      {/* Footer */}
      <footer className="border-t border-ink/15 bg-ink/[0.01] px-6 py-4 flex flex-col sm:flex-row items-center justify-between text-xs font-mono text-slate gap-2 mt-auto">
        <span>DEPARTMENT OF GERIATRICS & PHARMACOLOGY</span>
        <span>SYSTEM ONLINE</span>
      </footer>

    </div>
  );
}
