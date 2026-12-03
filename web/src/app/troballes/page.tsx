import type { Metadata } from "next";
import findings from "../../../content/findings.ca.json";
import hypotheses from "@/generated/hypotheses.json";
import { shareMetadata } from "@/app/share";
import { ca } from "@/strings/ca";
import FindingsView, { type FindingItem } from "@/ui/FindingsView";

export const metadata: Metadata = {
  title: ca.findings.title,
  ...shareMetadata("troballes"),
};

const statuses = Object.fromEntries(hypotheses.hypotheses.map((h) => [h.id, h.status]));

export default function TroballesPage() {
  return <FindingsView items={findings.items as FindingItem[]} statuses={statuses} />;
}
