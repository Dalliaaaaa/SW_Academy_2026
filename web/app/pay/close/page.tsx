"use client";

import { useEffect } from "react";
import { API_URL } from "@/lib/api";

/**
 * KG이니시스 결제창의 '닫기'(closeUrl). 결제를 요청한 화면과 같은 도메인이어야 해서(V023) 웹에 둔다.
 * 이니시스가 이 페이지를 결제창 안에 띄우면 INIStdPay_close.js 가 결제창을 닫는다.
 */
const DEFAULT = "https://stgstdpay.inicis.com/stdjs/INIStdPay_close.js";

export default function PayClose() {
  useEffect(() => {
    // 결제창 iframe 안에서 열렸으면 부모(우리 주문서)의 결제창을 바로 닫는다 (같은 도메인)
    try {
      const parent = window.parent as Window & { INIStdPay?: { viewOff?: () => void } };
      if (parent !== window && parent.INIStdPay?.viewOff) {
        parent.INIStdPay.viewOff();
        return;
      }
    } catch {
      /* 다른 도메인: 아래 이니시스 스크립트로 닫는다 */
    }
    let src = DEFAULT;
    fetch(`${API_URL}/meta`)
      .then((r) => r.json())
      .then((m) => {
        if (m?.payments?.close_js) src = m.payments.close_js;
      })
      .catch(() => {})
      .finally(() => {
        const s = document.createElement("script");
        s.src = src;
        s.charset = "UTF-8";
        document.body.appendChild(s);
      });
  }, []);
  return <p style={{ padding: 24, fontSize: 14, color: "#666" }}>결제창을 닫는 중이에요…</p>;
}
