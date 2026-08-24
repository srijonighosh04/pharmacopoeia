# Data Sources & Clinical References

This document outlines the clinical references and scales used in **Pharmacopoeia** to evaluate patient medication lists. These classifications are for educational and simulation purposes.

---

## 1. Anticholinergic Cognitive Burden (ACB) Scale

Anticholinergic scores (ranging from 0 to 3) are sourced from the **Anticholinergic Cognitive Burden (ACB) Scale**, which is one of the most widely cited and validated clinical scales for measuring cumulative anticholinergic exposure in elderly populations.

*   **Score 0**: No anticholinergic properties.
*   **Score 1 (Mild)**: Possible anticholinergic properties (based on serum radioligand binding assays, but without clear clinical symptoms).
*   **Score 2 (Moderate)**: Clinically significant anticholinergic side effects (sometimes associated with cognitive impairment).
*   **Score 3 (Severe)**: Highly clinically significant anticholinergic side effects, frequently associated with delirium, cognitive decline, and increased fall risks.

### Citation:
> Campbell, N., Boustani, M., Limbil, T., Ott, C., Fox, C., Maidment, I., ... & Farlow, M. (2013). **The cognitive impact of anticholinergics: a clinical review.** *Clinical Interventions in Aging*, 8, 483-490.
> 
> Boustani, M., Campbell, N., Munger, S., Maidment, I., & Fox, C. (2008). **Impact of anticholinergics on the aging brain: a clinical review.** *Aging Health*, 4(3), 311-320.

---

## 2. Sedatives (CNS Depressants)

Sedative drug classifications are mapped based on consensus definitions of Central Nervous System (CNS) depressants, including:
- Benzodiazepines (e.g., Lorazepam, Diazepam)
- Tricyclic Antidepressants (e.g., Amitriptyline)
- First-generation H1 Antihistamines (e.g., Diphenhydramine)
- Gabapentinoids (e.g., Gabapentin)
- Opioids (e.g., Tramadol, Oxycodone)

*Note: Concurrent use of multiple sedatives creates a high cumulative sedative load, which is a major contributor to fall risk, gait instability, and respiratory depression in geriatrics.*

---

## 3. Renal & Hepatic Clearance Classifications

Clearance routes are mapped from FDA prescribing information and package inserts:
- **Renally Cleared**: Drugs that undergo significant excretion (usually >50-60%) via the kidneys as active drug or metabolites. Requires dose-adjustment in renal impairment (e.g., Gabapentin, Metformin, Furosemide).
- **Hepatically Cleared**: Drugs undergoing major metabolism via hepatic cytochrome P450 (CYP) pathways or biliary excretion (e.g., Atorvastatin, Simvastatin, Metoprolol, Sildenafil).

---

## 4. NIH RxNav & RxNorm API

Drug names, concept codes (RxCUI), and class associations are normalized using the National Library of Medicine (NLM) RxNav APIs:
- **Spelling / Approximate Matching**: `/REST/approximateTerm`
- **Class / Group Mapping (ATC & EPC)**: `/REST/rxclass/class/byRxcui`

*URL: [NIH RxNav API Documentation](https://rxnav.nlm.nih.gov/)*
