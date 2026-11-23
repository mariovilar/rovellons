import { ca } from "@/strings/ca";

// The historical plate's credit (the /troballes caption and the /sobre credits): the work's
// title in italic and Sowerby's binomial in the folio's Latin italic (`latin`), as the plan sets
// Latin names. `lead` and `end` are each place's own words around the shared parts.
export default function PlateCredit({ lead, end }: { lead?: string; end: string }) {
  const p = ca.plate;
  return (
    <>
      {lead ? `${lead} ` : null}
      {p.author}, <i>{p.work}</i>, {p.plate}, {p.as} <span className="latin">{p.binomial}</span>
      {end}
    </>
  );
}
