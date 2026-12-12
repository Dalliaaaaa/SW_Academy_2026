/** KG이니시스 웹표준결제(PC) 결제창 열기. 서버(/payments/inicis/prepare)가 서명까지 만든 폼 값을 받아 연다. */

declare global {
  interface Window {
    INIStdPay?: { pay: (formId: string) => void; viewOff?: () => void };
    jQuery?: unknown;
  }
}

const loaded: Record<string, Promise<void>> = {};

function loadScript(src: string): Promise<void> {
  loaded[src] ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src;
    s.charset = "UTF-8";
    s.onload = () => resolve();
    s.onerror = () => {
      delete loaded[src];
      reject(new Error(`결제 모듈을 불러오지 못했어요: ${src}`));
    };
    document.head.appendChild(s);
  });
  return loaded[src];
}

export const FORM_ID = "inicis-pay-form";

/** 숨은 폼을 만들어 INIStdPay.pay 로 결제창을 연다. 결제를 마치면 이니시스가 브라우저를 서버 returnUrl 로 보낸다. */
export async function openInicis(jsUrl: string, fields: Record<string, string>) {
  // INIStdPay.js 는 jQuery 가 있는 페이지를 가정하는 경우가 있어 없으면 먼저 넣는다
  if (!window.jQuery) {
    try {
      await loadScript("https://cdnjs.cloudflare.com/ajax/libs/jquery/1.12.4/jquery.min.js");
    } catch {
      /* jQuery 없이도 대개 열린다: 그대로 진행 */
    }
  }
  await loadScript(jsUrl);
  document.getElementById(FORM_ID)?.remove();
  const form = document.createElement("form");
  form.id = FORM_ID;
  form.method = "POST";
  form.acceptCharset = "UTF-8";
  form.style.display = "none";
  for (const [k, v] of Object.entries(fields)) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = k;
    input.value = v;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  if (!window.INIStdPay) throw new Error("결제 모듈(INIStdPay)을 찾지 못했어요");
  guardLayer();
  window.INIStdPay.pay(FORM_ID);
}

/**
 * 결제창 닫기 보조.
 * 결제창(이니시스 iframe)이 X를 누르면 closeUrl(우리 /pay/close)로 이동하는데, 개발 중(localhost)에는
 * 크롬이 '공개 사이트 → 내 컴퓨터' 이동을 막아(로컬 네트워크 접근 차단) 회색 오류 화면만 남는다.
 * 1) 결제창 iframe 에 local-network-access 권한을 넘겨 이동이 되게 하고
 * 2) 그래도 막히면 쓸 수 있게 화면 오른쪽 위에 우리 '결제창 닫기' 버튼을 띄운다.
 * 실제 도메인(https)에서는 1)·2) 없이도 닫힌다.
 */
const CLOSE_ID = "oni-pay-close";

export function closeInicis() {
  try {
    window.INIStdPay?.viewOff?.();
  } catch {
    /* ignore */
  }
  // viewOff 가 없거나 실패하면 결제창 요소를 직접 걷어 낸다
  document.querySelectorAll("iframe").forEach((f) => {
    if (/inicis\.com/.test(f.src) || f.name?.startsWith("iframe")) {
      const layer = f.closest("div[id^='inicis'], div[class*='inipay'], div[id*='INI']") ?? f;
      layer.remove();
    }
  });
  document.querySelectorAll<HTMLElement>("[id^='inicis'], [id*='INIStdPay'], [class*='inipay_modal'], #iniStdPayLayer").forEach((el) => el.remove());
  document.getElementById(CLOSE_ID)?.remove();
  document.getElementById(ASK_ID)?.remove();
  document.body.style.overflow = "";
}

const ASK_ID = "oni-pay-ask";

/** 결제창이 다른 화면으로 넘어갔는데(닫기·결과) 우리 화면이 못 받았을 때: 크롬 오류 화면 위에 안내를 띄운다 */
function askClosed() {
  if (document.getElementById(ASK_ID)) return;
  const wrap = document.createElement("div");
  wrap.id = ASK_ID;
  Object.assign(wrap.style, {
    position: "fixed", inset: "0", zIndex: "2147483646", display: "grid", placeItems: "center",
    background: "rgba(20,30,26,.45)", fontFamily: "inherit",
  });
  wrap.innerHTML = `
    <div role="dialog" aria-modal="true" style="width:min(360px,calc(100vw - 32px));background:#fff;border-radius:20px;padding:24px;box-shadow:0 20px 50px rgba(0,0,0,.25);text-align:center">
      <b style="display:block;font-size:17px;color:#1d2a25">결제창을 닫으셨나요?</b>
      <p style="margin:10px 0 18px;font-size:13.5px;line-height:1.6;color:#5f6b66">결제가 끝나지 않았어요. 주문서로 돌아가 다시 결제할 수 있어요.</p>
      <div style="display:flex;gap:8px">
        <button type="button" data-a="stay" style="flex:1;height:44px;border-radius:12px;border:1px solid #d9e1dc;background:#fff;font-weight:600;cursor:pointer">계속 결제하기</button>
        <button type="button" data-a="close" style="flex:1;height:44px;border-radius:12px;border:0;background:#24312e;color:#fff;font-weight:700;cursor:pointer">주문서로 돌아가기</button>
      </div>
    </div>`;
  wrap.addEventListener("click", (e) => {
    const a = (e.target as HTMLElement).closest("button")?.dataset.a;
    if (a === "close") closeInicis();
    else if (a === "stay") wrap.remove();
  });
  document.body.appendChild(wrap);
}

/** 이 iframe 문서를 우리가 읽을 수 있나 (= 우리 도메인 화면이나 빈 화면) */
function readable(f: HTMLIFrameElement) {
  try {
    void f.contentWindow?.location.href;
    return true;
  } catch {
    return false;
  }
}

function guardLayer() {
  if (typeof MutationObserver === "undefined") return;
  const allow = (f: HTMLIFrameElement) => {
    // 크롬 버전에 따라 이름이 다르다 (local-network-access → local-network / loopback-network)
    if (!/local-network-access/.test(f.allow)) f.allow = [f.allow, "local-network-access", "local-network", "loopback-network"].filter(Boolean).join("; ");
  };
  const showClose = () => {
    if (document.getElementById(CLOSE_ID)) return;
    const b = document.createElement("button");
    b.id = CLOSE_ID;
    b.type = "button";
    b.textContent = "결제창 닫기 ✕";
    b.setAttribute("aria-label", "결제창 닫기");
    Object.assign(b.style, {
      position: "fixed", top: "16px", right: "16px", zIndex: "2147483647", padding: "10px 16px",
      borderRadius: "999px", border: "0", background: "#24312e", color: "#fff", fontSize: "14px",
      fontWeight: "700", cursor: "pointer", boxShadow: "0 6px 18px rgba(0,0,0,.25)",
    });
    b.onclick = () => closeInicis();
    document.body.appendChild(b);
  };
  // 결제창 문서가 바뀔 때마다 본다. 이니시스 화면(다른 도메인)이 한 번 뜬 뒤에 또 다른 도메인 화면으로 바뀌면
  // 대개 X(닫기)나 결과 이동이 크롬에 막혀 오류 화면이 뜬 것이다 → 안내 창을 띄운다.
  const tracked = new WeakSet<HTMLIFrameElement>();
  const track = (f: HTMLIFrameElement) => {
    if (tracked.has(f)) return;
    tracked.add(f);
    let cross = readable(f) ? 0 : 1;
    f.addEventListener("load", () => {
      if (readable(f)) return;                  // 빈 화면이나 우리 /pay/close·/pay/return: 그쪽이 처리
      cross += 1;
      if (cross >= 2) askClosed();
    });
  };
  const scan = () => {
    const frames = [...document.querySelectorAll("iframe")].filter((f) => /inicis\.com/.test(f.src) || /iframe/i.test(f.name ?? ""));
    frames.forEach(allow);
    frames.forEach(track);
    if (frames.length) showClose();
    else if (document.getElementById(CLOSE_ID)) document.getElementById(CLOSE_ID)?.remove();
  };
  const ob = new MutationObserver(scan);
  ob.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["src"] });
  scan();
  // 결제창이 사라지면(결제 완료로 화면 이동, 닫기) 감시를 끝낸다
  setTimeout(() => {
    const stop = setInterval(() => {
      if (![...document.querySelectorAll("iframe")].some((f) => /inicis\.com/.test(f.src))) {
        ob.disconnect();
        document.getElementById(CLOSE_ID)?.remove();
        clearInterval(stop);
      }
    }, 1000);
  }, 3000);
}


/**
 * 페이지 이동 방식 결제 (이니시스 모바일웹). 결제 화면으로 이 페이지를 통째로 보내고, 결과는 /pay/return 으로 돌아온다.
 * 결제창을 iframe 으로 띄우지 않으므로 localhost·Docker 시연에서도 크롬 '로컬 네트워크 접근' 차단에 걸리지 않는다.
 */
export function goInicis(action: string, fields: Record<string, string>) {
  document.getElementById(FORM_ID)?.remove();
  const form = document.createElement("form");
  form.id = FORM_ID;
  form.method = "POST";
  form.action = action;
  form.acceptCharset = "UTF-8";
  form.style.display = "none";
  for (const [k, v] of Object.entries(fields)) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = k;
    input.value = v;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}
