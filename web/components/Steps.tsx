export default function Steps({ step }: { step: 1 | 2 }) {
  return (
    <div className="flex gap-2" aria-label={`${step} / 2 단계`}>
      <span className="h-1 flex-1 rounded bg-brand" />
      <span className={`h-1 flex-1 rounded ${step === 2 ? "bg-brand" : "bg-line-2"}`} />
    </div>
  );
}
