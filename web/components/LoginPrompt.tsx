import Link from "next/link";

export default function LoginPrompt({ what }: { what: string }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl bg-soft p-8 text-center">
      <p className="text-ink-2">{what}은(는) 로그인하면 계정에 저장돼요. 다른 기기에서도 그대로 보여요.</p>
      <Link href="/login" className="btn btn-primary">로그인하기</Link>
    </div>
  );
}
