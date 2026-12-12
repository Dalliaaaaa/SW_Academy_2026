import type { Order, OrderStatus } from "./types";

export const STATUS: Record<OrderStatus, { label: string; cls: string }> = {
  pending: { label: "결제 대기", cls: "bg-soft text-muted" },
  refunded: { label: "환불됨", cls: "bg-soft text-muted" },
  paid: { label: "결제완료", cls: "bg-[#eef2fc] text-[#2c3f8f]" },
  shipping: { label: "배송중", cls: "bg-warn-bg text-warn" },
  delivered: { label: "배송완료", cls: "bg-mint text-brand-ink" },
  cancelled: { label: "주문취소", cls: "bg-soft text-muted" },
};

export const STEPS: OrderStatus[] = ["paid", "shipping", "delivered"];

export const fmtDate = (iso: string | null, withTime = false) => {
  if (!iso) return "";
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z");
  return d.toLocaleString("ko-KR", {
    year: "numeric",
    month: "long",
    day: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
};

/** "Greenleaf Vitamin D3 … 외 2개" */
export const orderTitle = (o: Order) => {
  const first = o.lines[0]?.item?.name ?? o.lines[0]?.item_id ?? "주문";
  return o.lines.length > 1 ? `${first} 외 ${o.lines.length - 1}개` : first;
};

export const orderNo = (o: Order) => o.id.slice(0, 8).toUpperCase();

export const usd = (n: number) => `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
export const krw = (n: number) => `${n.toLocaleString("ko-KR")}원`;
