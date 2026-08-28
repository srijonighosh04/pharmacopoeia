"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

interface ReviewRecord {
  id: string;
  patient_id: string;
  patient_name: string;
  overall_risk_score: number;
  created_at: string;
}

export default function HistoryPage() {
  const [reviews, setReviews] = useState<ReviewRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  useEffect(() => {
    fetch(`${API_URL}/api/reviews`)
      .then((res) => {
        if (!res.ok) {
          throw new Error("Failed to retrieve review audit history");
        }
        return res.json();
      })
      .then((data) => {
        setReviews(data);
        setBackendOnline(true);
        setLoading(false);
      })
      .catch((err) => {
        console.error(err);
        setError("Unable to connect to clinical backend registry.");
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
            <Link href="/" className="font-mono text-xs text-slate hover:text-ink transition-colors">
              ← Registry Index
            </Link>
            <span className="text-slate font-mono text-xs">/</span>
            <span className="font-mono text-xs tracking-wider text-ink font-semibold uppercase">Audit Review History</span>
          </div>
          <div className="font-mono text-xs text-slate">
            System ID: <span className="text-ink">PH-2026-v4</span>
          </div>
        </div>

        {/* Ledger Body */}
        <div className="p-6 sm:p-8 flex flex-col gap-6">
          
          {/* Main Title Section */}
          <div className="flex flex-col gap-2">
            <h1 className="font-display text-3xl font-bold tracking-tight text-ink">
              Clinical Audit Ledger
            </h1>
            <p className="font-body text-sm text-ink/80 leading-relaxed">
              Historical archive of patient medication audits. Select any ledger row to inspect detailed clinical interaction reports and consultation threads.
            </p>
          </div>

          {/* Divider */}
          <div className="border-t border-dashed border-ink/15"></div>

          {/* Table Ledger */}
          <div className="overflow-x-auto border border-ink/10 rounded-custom">
            {loading ? (
              <div className="flex flex-col items-center justify-center py-12 gap-3 bg-ink/[0.005]">
                <div className="w-6 h-6 border-2 border-amber border-t-transparent rounded-full animate-spin"></div>
                <span className="font-mono text-xs text-slate">Accessing archive logs...</span>
              </div>
            ) : error ? (
              <div className="p-4 bg-signal-red/[0.02] text-signal-red border border-signal-red/20 font-mono text-xs text-center">
                {error}
              </div>
            ) : reviews.length === 0 ? (
              <div className="py-12 text-center text-xs font-mono text-slate bg-ink/[0.005]">
                No historical audits recorded. Navigate to Registry Index to run reviews.
              </div>
            ) : (
              <table className="w-full text-left border-collapse font-body text-sm">
                <thead>
                  <tr className="border-b border-ink/15 bg-ink/[0.02] font-mono text-[10px] text-slate uppercase font-semibold">
                    <th className="py-3 px-4">Audit Date</th>
                    <th className="py-3 px-4">Patient Name</th>
                    <th className="py-3 px-4">Audit UUID</th>
                    <th className="py-3 px-4 text-center">Risk Score</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink/10">
                  {reviews.map((r) => {
                    // Risk level color chip mapping
                    let chipText = "Low";
                    let chipClass = "text-sage bg-sage/10 border-sage/20";
                    if (r.overall_risk_score >= 80) {
                      chipText = "High";
                      chipClass = "text-signal-red bg-signal-red/10 border-signal-red/20 font-bold";
                    } else if (r.overall_risk_score >= 40) {
                      chipText = "Moderate";
                      chipClass = "text-amber bg-amber/10 border-amber/20";
                    }

                    return (
                      <tr key={r.id} className="hover:bg-ink/[0.005] transition-colors duration-100">
                        <td className="py-3.5 px-4 font-mono text-[11px] text-slate whitespace-nowrap">
                          {new Date(r.created_at).toLocaleString()}
                        </td>
                        <td className="py-3.5 px-4 font-display font-semibold text-ink whitespace-nowrap">
                          {r.patient_name.replace("Demo Patient — ", "")}
                        </td>
                        <td className="py-3.5 px-4 font-mono text-[10px] text-slate whitespace-nowrap">
                          {r.id.slice(0, 8)}...{r.id.slice(-8)}
                        </td>
                        <td className="py-3.5 px-4 text-center whitespace-nowrap">
                          <span className={`font-mono text-xs font-semibold px-2.5 py-0.5 border rounded-custom ${chipClass}`}>
                            {r.overall_risk_score} ({chipText})
                          </span>
                        </td>
                        <td className="py-3.5 px-4 text-right whitespace-nowrap">
                          <Link
                            href={`/patients/${r.patient_id}`}
                            className="font-mono text-xs text-amber-dark hover:underline hover:text-amber-dark/80 font-semibold"
                          >
                            Inspect Chart →
                          </Link>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>

          {/* Persistent Disclaimer (Matches Apothecary Precise/Clinical voice) */}
          <div className="border border-ink/10 bg-ink/[0.01] rounded-custom p-4 mt-4">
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
