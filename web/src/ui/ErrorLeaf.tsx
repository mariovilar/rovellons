import { FolioRule } from "./FolioFrame";
import ReadPage from "./ReadPage";

// The error pages' leaf (404, error, global error): the narrow folio page with the Read pages'
// type and rhythm, the heading over the ornamental rule, the message, then the actions.
export default function ErrorLeaf({
  title,
  message,
  alert = false,
  children,
}: {
  title: string;
  message: string;
  alert?: boolean;
  children: React.ReactNode;
}) {
  return (
    <ReadPage width="narrow" className="flex flex-col items-center gap-5 text-center sm:py-14">
      <h1 className="text-3xl sm:text-4xl">{title}</h1>
      <FolioRule />
      <p role={alert ? "alert" : undefined} className="max-w-[45ch] font-text text-lg text-muted-foreground">
        {message}
      </p>
      <div className="flex flex-wrap items-center justify-center gap-3 pt-2">{children}</div>
    </ReadPage>
  );
}
