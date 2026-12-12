/**
 * KG이니시스 returnUrl. 이니시스는 returnUrl 이 결제를 요청한 화면과 같은 도메인이길 요구해서(V023)
 * 웹에서 받는다. 받은 폼 값을 그대로 추천 서버(/payments/inicis/return)에 넘기고,
 * 서버가 알려 주는 다음 화면(주문 상세 또는 결제 실패 사유를 단 주문서)으로 브라우저를 보낸다.
 */
const API = (process.env.API_URL_INTERNAL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

/**
 * 이니시스는 결제 결과를 결제창(iframe) 안에서 이 주소로 보낸다. 그대로 이동하면 주문 화면이 결제창 안에 뜨므로
 * 작은 HTML 로 맨 바깥 창(top)을 다음 화면으로 옮긴다.
 */
function goTop(url: string) {
  const u = JSON.stringify(url);
  return new Response(
    `<!doctype html><meta charset="utf-8"><title>결제 확인 중</title><p style="font:14px sans-serif;color:#666;padding:24px">결제 결과를 확인하는 중이에요…</p><script>try{window.top.location.replace(${u})}catch(e){location.replace(${u})}</script>`,
    { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } },
  );
}

export async function POST(req: Request) {
  const body = await req.text();
  const fail = (msg: string) => goTop(new URL(`/checkout?payfail=${encodeURIComponent(msg)}`, req.url).toString());
  try {
    const r = await fetch(`${API}/payments/inicis/return`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body,
      redirect: "manual",
      cache: "no-store",
    });
    const next = r.headers.get("location");
    if (!next) return fail("결제 서버에서 응답을 받지 못했어요");
    return goTop(new URL(next, req.url).toString());
  } catch {
    return fail("결제 서버에 연결하지 못했어요. 결제가 됐는지 주문 내역에서 확인해 주세요");
  }
}

// 결제창이 GET 으로 돌아오는 경우(창 닫기 등)
export function GET(req: Request) {
  return Response.redirect(new URL("/checkout", req.url), 303);
}
