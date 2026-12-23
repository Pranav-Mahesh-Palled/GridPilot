import { MeterAnomalyPanel } from "@/components/meter-anomaly-panel";
import { WarningBanner } from "@/components/warning-banner";

export default function MeterPage() {
  return (
    <div className="space-y-6">
      <WarningBanner isPlaceholderSample={true} />
      <MeterAnomalyPanel />
    </div>
  );
}
