/** 홈·추천·전체 상품 화면이 함께 쓰는 제목 줄, 상품 칸 격자, 불러오는 동안의 자리 */
/** 섹션 제목: "제목 | 설명" 한 줄 */
export function SectionTitle({ id, title, sub, children }: { id?: string; title: React.ReactNode; sub?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5">
        <h2 id={id} className="text-[22px] font-extrabold tracking-[-0.035em] md:text-[24px]">
          {title}
        </h2>
        {sub && (
          <>
            <span aria-hidden className="hidden h-[18px] w-px bg-[#cfd6d2] md:block" />
            <p className="text-[15px] text-muted md:text-[16px]">{sub}</p>
          </>
        )}
      </div>
      {children}
    </div>
  );
}

export const GRID = "grid grid-cols-[repeat(auto-fill,minmax(min(200px,100%),1fr))] gap-x-4 gap-y-8";
export const Skeleton = () => (
  <>
    {Array.from({ length: 5 }).map((_, i) => (
      <div key={i} className="flex flex-col gap-2.5">
        <div className="aspect-square animate-pulse rounded-xl bg-soft" />
        <div className="h-4 w-2/3 animate-pulse rounded bg-soft" />
        <div className="h-4 w-1/2 animate-pulse rounded bg-soft" />
      </div>
    ))}
  </>
);

