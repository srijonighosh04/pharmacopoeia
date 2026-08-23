export default function Home() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4 sm:p-8 bg-parchment text-ink selection:bg-amber/20">
      {/* Ledger Container */}
      <div className="w-full max-w-2xl border border-ink/15 rounded-custom bg-parchment shadow-[1px_1px_4px_rgba(32,29,26,0.08)] flex flex-col overflow-hidden">
        
        {/* Ledger Header */}
        <div className="border-b border-ink/15 bg-ink/[0.02] px-6 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="flex items-center gap-3">
            <span className="h-2 w-2 rounded-full bg-signal-red"></span>
            <span className="font-mono text-xs tracking-wider text-slate uppercase">Clinical Registry</span>
          </div>
          <div className="font-mono text-xs text-slate">
            System ID: <span className="text-ink">PH-2026-v4</span>
          </div>
        </div>

        {/* Ledger Body */}
        <div className="p-6 sm:p-8 flex flex-col gap-6">
          
          {/* Main Title Section */}
          <div className="flex flex-col gap-3">
            <h1 className="font-display text-4xl sm:text-5xl font-bold tracking-tight text-ink">
              Pharmacopoeia
            </h1>
            <p className="font-body text-lg sm:text-xl text-ink/80 leading-relaxed max-w-xl">
              An agentic tool that reviews a patient&apos;s full medication list for drug interactions and cumulative polypharmacy risk.
            </p>
          </div>

          {/* Divider */}
          <div className="border-t border-dashed border-ink/15 my-2"></div>

          {/* Clinical Chart Preview */}
          <div className="border border-ink/10 rounded-custom p-4 bg-ink/[0.01] flex flex-col gap-4">
            <div className="flex justify-between items-center border-b border-ink/10 pb-2">
              <span className="font-mono text-xs font-semibold text-slate">ACTIVE MEDICATION RECORD</span>
              <span className="font-mono text-xs bg-signal-red/10 text-signal-red px-2 py-0.5 rounded-custom font-semibold">
                RISK LEVEL: SEC-4
              </span>
            </div>
            
            <div className="grid grid-cols-3 gap-2 text-xs font-mono">
              <div className="text-slate">PATIENT:</div>
              <div className="col-span-2 text-ink font-body font-semibold">Arthur Pendelton</div>
              
              <div className="text-slate">DOB/AGE:</div>
              <div className="col-span-2 text-ink">1948-07-12 (78 yrs)</div>
              
              <div className="text-slate">MEDICATIONS:</div>
              <div className="col-span-2 text-ink">9 active prescriptions</div>
            </div>

            <div className="border-t border-ink/10 pt-2 flex flex-col gap-2">
              <span className="font-mono text-[10px] uppercase text-slate tracking-wider">Sample Polypharmacy Audit</span>
              <div className="font-mono text-xs flex flex-col gap-1.5">
                <div className="flex justify-between items-center py-1 border-b border-ink/5">
                  <span className="text-ink">01. Lisinopril <span className="text-slate">10mg</span></span>
                  <span className="text-sage font-semibold uppercase text-[10px]">No Contradiction</span>
                </div>
                <div className="flex justify-between items-center py-1 border-b border-ink/5">
                  <span className="text-ink">02. Spironolactone <span className="text-slate">25mg</span></span>
                  <span className="text-amber font-semibold uppercase text-[10px]">Moderate Risk</span>
                </div>
                <div className="flex justify-between items-center py-1">
                  <span className="text-ink">03. Potassium Chloride <span className="text-slate">20mEq</span></span>
                  <span className="text-signal-red font-semibold uppercase text-[10px]">Severe Interaction</span>
                </div>
              </div>
            </div>
          </div>

          {/* Actions */}
          <div className="flex flex-col sm:flex-row items-center gap-4 mt-2">
            <button 
              type="button"
              className="w-full sm:w-auto px-6 py-3 bg-amber hover:bg-amber/90 active:bg-amber/95 text-parchment font-mono text-sm font-semibold rounded-custom transition-colors duration-150 ease-in-out text-center cursor-pointer shadow-[0_1px_2px_rgba(0,0,0,0.1)]"
            >
              Start a review
            </button>
            <div className="text-xs text-slate font-mono text-center sm:text-left">
              * Non-functional mockup. Requires patient intake records.
            </div>
          </div>

        </div>

        {/* Ledger Footer */}
        <div className="border-t border-ink/15 bg-ink/[0.01] px-6 py-4 flex flex-col sm:flex-row items-center justify-between text-xs font-mono text-slate gap-2">
          <span>DEPARTMENT OF GERIATRICS & PHARMACOLOGY</span>
          <span>SYSTEM ONLINE</span>
        </div>

      </div>
    </div>
  );
}
