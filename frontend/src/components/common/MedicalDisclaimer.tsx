import { AlertTriangle } from "lucide-react";

export function MedicalDisclaimer() {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <p>
        <strong>Medical Disclaimer:</strong> MedRAG is a research and information
        assistant. It is not a substitute for professional medical advice,
        diagnosis, or treatment. Always consult a qualified healthcare provider
        with questions about medical conditions.
      </p>
    </div>
  );
}
