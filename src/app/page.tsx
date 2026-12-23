import { BlockRenderer } from "@/components/blocks";
import { homeLayout } from "@/lib/layouts";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const layout = await homeLayout();
  return <BlockRenderer blocks={layout.blocks} />;
}
