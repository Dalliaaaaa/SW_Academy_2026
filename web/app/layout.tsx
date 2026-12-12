import type { Metadata, Viewport } from "next";
import "@fontsource/noto-sans-kr/400.css";
import "@fontsource/noto-sans-kr/500.css";
import "@fontsource/noto-sans-kr/700.css";
import "@fontsource/noto-sans-kr/800.css";
import "./globals.css";
import AgentDock from "@/components/AgentDock";
import { MobileTabBar } from "@/components/Header";
import { ChatProvider } from "@/lib/chat";
import { StoreProvider } from "@/lib/store";

export const metadata: Metadata = {
  title: "oni · 나에게 맞는 영양제",
  description: "지금 드시는 영양제와 겹치지 않게, 함께 먹으면 좋은 영양제를 추천해요.",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = { themeColor: "#0e7a55", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-white pb-14 md:pb-0">
        <StoreProvider>
          <ChatProvider>
            {children}
            <AgentDock />
            <MobileTabBar />
          </ChatProvider>
        </StoreProvider>
      </body>
    </html>
  );
}
