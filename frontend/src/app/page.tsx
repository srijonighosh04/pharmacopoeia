"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

interface Patient {
  id: string;
  name: string;
  age: number;
  sex: string;
  renal_function: string;
  hepatic_function: string;
  latest_score: number | null;
}

export default function Home() {
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  useEffect(() => {
    fetch(`${API_URL}/api/patients`)
      .then((res) => {
        if (!res.ok) {
          throw new Error("Failed to retrieve clinical registry");
        }
        return res.json();
      })
      .then((data) => {
        setPatients(data);
        setBackendOnline(true);
        setLoading(false);
      })
      .catch((err) => {
        console.error(err);
        setError("Unable to connect to clinical backend registry. Make sure the backend server is active.");
        setBackendOnline(false);
        setLoading(false);
      });
  }, [API_URL]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-start p-4 sm:p-8 bg-parchment text-ink selection:bg-amber/20">
      {/* Ledger Container */}
      <div className="w-full max-w-4xl border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.08)] flex flex-col overflow-hidden my-8">
        
        {/* Ledger Header */}
        <div className="border-b border-ink/15 bg-ink/[0.02] px-6 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="flex items-center gap-3">
            <span className={`h-2.5 w-2.5 rounded-full ${
              backendOnline === null ? "bg-slate/40 animate-pulse" :
              backendOnline ? "bg-sage" : "bg-signal-red animate-pulse"
            }`}></span>
            <span className={`font-mono text-xs tracking-wider uppercase ${
              backendOnline === false ? "text-signal-red font-semibold" : "text-slate"
            }`}>
              {backendOnline === null ? "Clinical Registry (Checking...)" :
               backendOnline ? "Clinical Registry (Online)" : "Clinical Registry (Offline)"}
            </span>
          </div>
          <div className="flex items-center gap-4 font-mono text-xs text-slate">
            <Link href="/history" className="text-amber-dark hover:underline hover:text-amber-dark/80 font-semibold">
              [ 📋 History Ledger ]
            </Link>
            <span>·</span>
            <div>
              System ID: <span className="text-ink">PH-2026-v4</span>
            </div>
          </div>
        </div>

        {/* Ledger Body */}
        <div className="p-6 sm:p-8 flex flex-col gap-8">
          
          {/* Main Title Section */}
          <div className="flex flex-col gap-3">
            <h1 className="font-display text-4xl sm:text-5xl font-bold tracking-tight text-ink">
              Pharmacopoeia
            </h1>
            <p className="font-body text-lg sm:text-xl text-ink/80 leading-relaxed max-w-2xl">
              A clinical decision support tool designed to analyze patient medication records for drug-drug interactions and compound polypharmacy burdens.
            </p>
          </div>

          {/* Divider */}
          <div className="border-t border-dashed border-ink/15"></div>

          {/* Demo Patients Section */}
          <div className="flex flex-col gap-4">
            <h2 className="font-mono text-xs font-semibold text-slate uppercase tracking-wider">
              Select Patient Chart to Begin Audit
            </h2>

            {loading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="border border-ink/10 rounded-custom p-4 bg-ink/[0.005] animate-pulse flex flex-col justify-between gap-4 h-[125px]">
                    <div className="flex justify-between items-start">
                      <div className="flex flex-col gap-2 w-2/3">
                        <div className="h-4 bg-ink/10 rounded w-3/4"></div>
                        <div className="h-3 bg-ink/5 rounded w-1/3"></div>
                      </div>
                      <div className="h-5 bg-ink/10 rounded w-1/4"></div>
                    </div>
                    <div className="border-t border-ink/5 pt-3 grid grid-cols-2 gap-2">
                      <div className="h-3 bg-ink/5 rounded w-1/2"></div>
                      <div className="h-3 bg-ink/5 rounded w-3/4 justify-self-end"></div>
                    </div>
                  </div>
                ))}
              </div>
            ) : error ? (
              <div className="border border-signal-red/20 rounded-custom p-4 bg-signal-red/[0.02] text-signal-red font-mono text-xs">
                {error}
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {patients.map((p) => {
                  // Determine risk color and title
                  let chipBg = "bg-slate/10 text-slate border-slate/20";
                  let chipText = "Not Audited";
                  
                  if (p.latest_score !== null) {
                    if (p.latest_score < 40) {
                      chipBg = "bg-sage/15 text-sage border-sage/30";
                      chipText = `Low Risk (Score: ${p.latest_score})`;
                    } else if (p.latest_score < 80) {
                      chipBg = "bg-amber/15 text-amber border-amber/30";
                      chipText = `Moderate Risk (Score: ${p.latest_score})`;
                    } else {
                      chipBg = "bg-signal-red/15 text-signal-red border-signal-red/30";
                      chipText = `High Risk (Score: ${p.latest_score})`;
                    }
                  }

                  return (
                    <Link
                      key={p.id}
                      href={`/patients/${p.id}`}
                      className="border border-ink/10 hover:border-ink/30 active:border-ink/40 rounded-custom p-4 bg-ink/[0.01] hover:bg-ink/[0.02] flex flex-col justify-between gap-4 transition-all duration-150 group cursor-pointer shadow-[0_1px_2px_rgba(32,29,26,0.03)]"
                    >
                      <div className="flex justify-between items-start gap-2">
                        <div className="flex flex-col gap-1">
                          <span className="font-display text-lg font-bold text-ink group-hover:text-amber-dark transition-colors duration-150">
                            {p.name.replace("Demo Patient — ", "")}
                          </span>
                          <span className="font-body text-xs text-slate">
                            {p.age} yrs · {p.sex}
                          </span>
                        </div>
                        <span className={`font-mono text-[10px] uppercase font-semibold px-2 py-0.5 border rounded-custom ${chipBg}`}>
                          {chipText}
                        </span>
                      </div>

                      <div className="grid grid-cols-2 gap-x-2 gap-y-1 font-mono text-[10px] text-slate border-t border-ink/5 pt-3">
                        <div>RENAL FUNCTION:</div>
                        <div className="text-ink text-right font-body font-semibold">
                          {p.renal_function.replace("_", " ")}
                        </div>
                        <div>HEPATIC FUNCTION:</div>
                        <div className="text-ink text-right font-body font-semibold">
                          {p.hepatic_function.replace("_", " ")}
                        </div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          {/* Explanation Callout */}
          <div className="border border-amber/15 bg-amber/[0.02] rounded-custom p-4 flex flex-col gap-2">
            <span className="font-mono text-[10px] uppercase text-amber-dark font-semibold tracking-wider">PROJECT CORE THESIS</span>
            <p className="font-body text-sm text-ink/90 leading-relaxed">
              Standard clinical checkers isolate pairwise drug-drug interactions, often failing to detect the compounding load of multiple sub-critical agents. **Pharmacopoeia** analyzes the patient&apos;s holistic clinical factors to measure cumulative anticholinergic burden, sedative loads, therapeutic duplications, and pathway clearance clustering.
            </p>
          </div>

          {/* Persistent Disclaimer (Clinical Voice) */}
          <div className="border border-ink/10 bg-ink/[0.01] rounded-custom p-4 mt-2">
            <span className="font-mono text-[9px] uppercase text-slate font-semibold tracking-wider block mb-1">CLINICAL RESOURCE DISCLAIMER</span>
            <p className="font-body text-xs text-slate leading-relaxed">
              Educational/portfolio tool for clinical decision-support research. Not a substitute for professional pharmacist or physician judgment. Uses public RxNorm data and demo patient records.
            </p>
          </div>

        </div>

        {/* Ledger Footer */}
        <div className="border-t border-ink/15 bg-ink/[0.01] px-6 py-4 flex flex-col sm:flex-row items-center justify-between text-xs font-mono text-slate gap-2">
          <span>DEPARTMENT OF GERIATRICS & PHARMACOLOGY</span>
          <span className={backendOnline === false ? "text-signal-red font-bold" : ""}>
            {backendOnline === false ? "SYSTEM OFFLINE" : "SYSTEM ONLINE"}
          </span>
        </div>

      </div>
    </div>
  );
}
