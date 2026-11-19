import { ca } from "@/strings/ca";

export default function Home() {
  return (
    <main className="p-4">
      <h1 className="text-2xl font-semibold">{ca.site.name}</h1>
      <p>{ca.site.description}</p>
    </main>
  );
}
