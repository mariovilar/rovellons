import type { Metadata } from "next";
import findings from "../../../content/findings.ca.json";
import hypotheses from "@/generated/hypotheses.json";
import { ca } from "@/strings/ca";
import FindingsView, { type FindingItem } from "@/ui/FindingsView";

export const metadata: Metadata = {
  title: ca.findings.title,
};

const statuses = Object.fromEntries(hypotheses.hypotheses.map((h) => [h.id, h.status]));

export default function TroballesPage() {
  return <FindingsView items={findings.items as FindingItem[]} statuses={statuses} />;
}
