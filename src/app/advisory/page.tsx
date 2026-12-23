import { AdvisoryPanel } from "@/components/advisory-panel";
import { WarningBanner } from "@/components/warning-banner";

export default function AdvisoryPage() {
  return (
    <div className="space-y-6">
      <WarningBanner isPlaceholderSample={true} />
      <AdvisoryPanel />
    </div>
  );
}
