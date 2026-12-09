import { draftBrian, DEFAULT_MEASUREMENTS } from "@/lib/pattern";

export const metadata = { title: "pattern — atelier" };
export const dynamic = "force-dynamic";

export default function PatternPage() {
  const svg = draftBrian(DEFAULT_MEASUREMENTS);
  return (
    <div className="h-screen w-full overflow-auto bg-bg p-4">
      <div className="mb-3 text-[13px] text-muted">
        Brian body block — parametric (Freesewing, MIT). {Math.round(DEFAULT_MEASUREMENTS.chest / 10)} cm chest.
      </div>
      <div className="bg-white inline-block rounded shadow" dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
}
