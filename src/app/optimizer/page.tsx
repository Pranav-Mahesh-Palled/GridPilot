import { TodSchedulerPanel } from "@/components/tod-scheduler-panel";
import { WarningBanner } from "@/components/warning-banner";

export default function OptimizerPage() {
  return (
    <div className="space-y-6">
      <WarningBanner isPlaceholderSample={true} />
      <TodSchedulerPanel />
    </div>
  );
}
