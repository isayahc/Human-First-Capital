import { NetworkEcosystemWorkspace } from "@/components/network-ecosystem-workspace";
import { getNetworkEcosystemDashboard } from "@/lib/api";

export default async function Home() {
  const initialDashboard = await getNetworkEcosystemDashboard().catch(() => null);
  return <NetworkEcosystemWorkspace initialDashboard={initialDashboard} />;
}
