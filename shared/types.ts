export interface Patient {
  id: string;
  name: string;
  age: number;
  gender: string;
  conditions: string[];
}

export interface Medication {
  id: string;
  name: string;      // e.g. "Lisinopril"
  dosage: string;    // e.g. "10mg"
  frequency: string; // e.g. "daily"
  code?: string;     // RxNorm or NDC code
}

export interface PolypharmacyRisk {
  score: number;      // 0 to 10 scale or high/medium/low
  level: 'low' | 'medium' | 'high';
  findings: string[];
}

export interface InteractionReport {
  patientId: string;
  medications: Medication[];
  polypharmacyRisk: PolypharmacyRisk;
  interactionsCount: number;
  timestamp: string;
}
