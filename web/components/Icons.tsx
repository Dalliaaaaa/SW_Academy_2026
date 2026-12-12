type P = { size?: number; className?: string; strokeWidth?: number };

const base = (size: number, sw: number, className?: string) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: sw,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  className,
  "aria-hidden": true,
});

export const SearchIcon = ({ size = 20, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <circle cx="11" cy="11" r="7" />
    <path d="M20 20l-4-4" />
  </svg>
);
export const ChatIcon = ({ size = 20, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M4 5h16v11H9l-5 4z" />
  </svg>
);
export const SendIcon = ({ size = 18, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </svg>
);
export const HeartIcon = ({ size = 22, className, strokeWidth = 2, filled = false }: P & { filled?: boolean }) => (
  <svg {...base(size, strokeWidth, className)} fill={filled ? "currentColor" : "none"}>
    <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
  </svg>
);
export const CloseIcon = ({ size = 18, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M6 6l12 12M18 6L6 18" />
  </svg>
);
export const ChevronDown = ({ size = 18, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M6 9l6 6 6-6" />
  </svg>
);
export const AlertIcon = ({ size = 20, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M12 3l9 16H3z" />
    <path d="M12 10v4M12 17v.5" />
  </svg>
);
export const CheckIcon = ({ size = 20, className, strokeWidth = 2.2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M5 12l5 5 9-10" />
  </svg>
);
export const CartIcon = ({ size = 22, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M4 5h2l2 11h10l2-8H7" />
    <circle cx="9" cy="20" r="1.3" />
    <circle cx="17" cy="20" r="1.3" />
  </svg>
);
export const HomeIcon = ({ size = 22, className, strokeWidth = 2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M4 11l8-7 8 7v9H4z" />
  </svg>
);
export const BoxIcon = ({ size = 22, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <rect x="4" y="7" width="16" height="13" rx="2" />
    <path d="M8 7V4h8v3M4 12h16" />
  </svg>
);
export const UserIcon = ({ size = 22, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21c1-4 4.5-6 8-6s7 2 8 6" />
  </svg>
);
export const PillIcon = ({ size = 56, className, strokeWidth = 1.4 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <rect x="7" y="3" width="10" height="18" rx="3" />
    <path d="M7 9h10" />
  </svg>
);

/**
 * oni 로고 (C안: 두 색 캡슐이 맞물린 O + 은은한 입체감).
 * 이전 로고는 아래 WordmarkClassic / LogoMarkClassic 으로 남겨 두었다 (되돌릴 때 이름만 바꾸면 된다).
 */
export const LogoMark = ({ size = 32 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 200 200" fill="none" role="img" aria-label="oni">
    <defs>
      <linearGradient id="oniLmm" gradientUnits="userSpaceOnUse" x1="20" y1="20" x2="160" y2="190">
        <stop offset="0" stopColor="#94D3AE" />
        <stop offset="1" stopColor="#5DAF83" />
      </linearGradient>
      <linearGradient id="oniLmf" gradientUnits="userSpaceOnUse" x1="40" y1="40" x2="190" y2="190">
        <stop offset="0" stopColor="#4B9670" />
        <stop offset="1" stopColor="#2A5E45" />
      </linearGradient>
    </defs>
    {/* O: 한가운데를 곧은 사선으로 나눈 두 쪽 (위 민트·아래 초록) + 윤기 */}
    <path d="M 157.2 35.8 A 86 86 0 0 0 35.8 157.2 L 79.1 113.8 A 25 25 0 0 1 113.8 79.1 Z" fill="url(#oniLmm)" />
    <path d="M 42.8 164.2 A 86 86 0 0 0 164.2 42.8 L 120.9 86.2 A 25 25 0 0 1 86.2 120.9 Z" fill="url(#oniLmf)" />
    <path d="M 26.6 80.3 A 76 76 0 0 1 59.7 35.5" stroke="#fff" strokeOpacity=".6" strokeWidth="8" strokeLinecap="round" />
  </svg>
);

export const Wordmark = ({ height = 30 }: { height?: number }) => (
  <svg height={height} width={(height * 410) / 212} viewBox="0 0 410 212" fill="none" role="img" aria-label="oni">
    <defs>
      <linearGradient id="oniWm" gradientUnits="userSpaceOnUse" x1="40" y1="50" x2="150" y2="200">
        <stop offset="0" stopColor="#94D3AE" />
        <stop offset="1" stopColor="#5DAF83" />
      </linearGradient>
      <linearGradient id="oniWf" gradientUnits="userSpaceOnUse" x1="30" y1="30" x2="400" y2="210">
        <stop offset="0" stopColor="#4B9670" />
        <stop offset="1" stopColor="#2A5E45" />
      </linearGradient>
    </defs>
    {/* O: 한가운데를 곧은 사선으로 나눈 두 쪽 (위 민트·아래 초록) + 윤기 */}
    <path d="M 155.9 63.8 A 78 78 0 0 0 45.8 173.9 L 84.9 134.8 A 23 23 0 0 1 116.8 102.9 Z" fill="url(#oniWm)" />
    <path d="M 52.1 180.2 A 78 78 0 0 0 162.2 70.1 L 123.1 109.2 A 23 23 0 0 1 91.2 141.1 Z" fill="url(#oniWf)" />
    <path d="M 38.3 104.4 A 68 68 0 0 1 68.0 64.3" stroke="#fff" strokeOpacity=".6" strokeWidth="7" strokeLinecap="round" />
    {/* n, i: 지금 로고와 같은 자리·간격 */}
    <path
      d="M 194 113 A 69 69 0 0 1 332 113 L 332 177 A 23 23 0 0 1 286 177 L 286 113 A 23 23 0 0 0 240 113 L 240 177 A 23 23 0 0 1 194 177 Z"
      fill="url(#oniWf)"
    />
    <rect x="346" y="88" width="54" height="112" rx="27" fill="url(#oniWf)" />
    <circle cx="373" cy="37" r="27" fill="url(#oniWm)" />
    <circle cx="365" cy="29" r="7" fill="#fff" opacity=".55" />
  </svg>
);

export const LogoMarkClassic = ({ size = 32 }: { size?: number }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 200 200"
    fill="none"
    role="img"
    aria-label="oni"
  >
    {/* 좌상단 반원 (소프트 민트 그린) */}
    <path
      d="M 157.84 36.22 A 86.00 86.00 0 0 0 36.22 157.84 L 80.06 114.00 A 24.00 24.00 0 0 1 114.00 80.06 Z"
      fill="#78C199"
    />
    {/* 우하단 반원 (딥 포레스트 그린) */}
    <path
      d="M 42.16 163.78 A 86.00 86.00 0 0 0 163.78 42.16 L 119.94 86.00 A 24.00 24.00 0 0 1 86.00 119.94 Z"
      fill="#377858"
    />
  </svg>
);

export const WordmarkClassic = ({ height = 30 }: { height?: number }) => (
  <svg
    height={height}
    width={(height * 410) / 212}
    viewBox="0 0 410 212"
    fill="none"
    role="img"
    aria-label="oni"
  >
    <path
      d="M 153.84 50.22 A 86.00 86.00 0 0 0 32.22 171.84 L 76.06 128.00 A 24.00 24.00 0 0 1 110.00 94.06 Z"
      fill="#78C199"
    />
    <path
      d="M 38.16 177.78 A 86.00 86.00 0 0 0 159.78 56.16 L 115.94 100.00 A 24.00 24.00 0 0 1 82.00 133.94 Z"
      fill="#377858"
    />
    <path
      d="M 194 113 A 69 69 0 0 1 332 113 L 332 177 A 23 23 0 0 1 286 177 L 286 113 A 23 23 0 0 0 240 113 L 240 177 A 23 23 0 0 1 194 177 Z"
      fill="#377858"
    />
    <circle cx="373" cy="37" r="27" fill="#78C199" />
    <rect x="346" y="88" width="54" height="112" rx="27" fill="#377858" />
  </svg>
);
export const MenuIcon = ({ size = 26, className, strokeWidth = 2.2 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M4 6h16M4 12h16M4 18h16" />
  </svg>
);
export const ChevronLeft = ({ size = 22, className, strokeWidth = 2.4 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M15 5l-7 7 7 7" />
  </svg>
);
export const ChevronRight = ({ size = 22, className, strokeWidth = 2.4 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M9 5l7 7-7 7" />
  </svg>
);
export const PauseIcon = ({ size = 12, className }: { size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 12 12" fill="currentColor" className={className} aria-hidden>
    <rect x="2" y="1" width="2.6" height="10" />
    <rect x="7.4" y="1" width="2.6" height="10" />
  </svg>
);
export const PlayIcon = ({ size = 12, className }: { size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 12 12" fill="currentColor" className={className} aria-hidden>
    <path d="M3 1.5v9l7.5-4.5z" />
  </svg>
);
export const GridIcon = ({ size = 20, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <rect x="4" y="4" width="6.5" height="6.5" rx="1.5" />
    <rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5" />
    <rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5" />
    <rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5" />
  </svg>
);
export const StarIcon = ({ size = 20, className }: { size?: number; className?: string }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden>
    <path d="M12 2.5l2.9 6 6.6.8-4.9 4.5 1.3 6.5L12 17l-5.9 3.3 1.3-6.5-4.9-4.5 6.6-.8z" />
  </svg>
);
export const ShieldIcon = ({ size = 22, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z" />
    <path d="M9 12l2 2 4-4" />
  </svg>
);
export const BellIcon = ({ size = 22, className, strokeWidth = 1.8 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M6 16v-5a6 6 0 1 1 12 0v5l1.5 2h-15z" />
    <path d="M10 20.5a2 2 0 0 0 4 0" />
  </svg>
);

/** 건강 고민(목표) 아이콘. 키는 서버 health_goals.csv 의 goal_id. */
const GOAL_PATHS: Record<string, string> = {
  immune: "M12 3l7.5 3v5.5c0 4.7-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.8-7.5-9.5V6L12 3zM12 9v6M9 12h6",
  energy: "M13 2.5 5 13.5h6l-1 8 8-11h-6l1-8z",
  sleep: "M19.5 14.5A7.5 7.5 0 0 1 9.5 4.5a7.5 7.5 0 1 0 10 10zM17.5 3v3M16 4.5h3",
  eye: "M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12zM12 9.25a2.75 2.75 0 1 0 0 5.5 2.75 2.75 0 1 0 0-5.5z",
  bone: "M8.5 4.5a2.5 2.5 0 0 0-4 2.9 2.5 2.5 0 0 0 1.2 4.4L12 18.3a2.5 2.5 0 0 0 4.4 1.2 2.5 2.5 0 0 0 2.9-4 2.5 2.5 0 0 0-2.4-4.2L10.7 5a2.5 2.5 0 0 0-2.2-.5z",
  joint: "M12 3v4.5M8.5 7.5h7c0 2.2-1.6 3.5-3.5 3.5s-3.5-1.3-3.5-3.5zM8.5 16.5c0-2.2 1.6-3.5 3.5-3.5s3.5 1.3 3.5 3.5h-7zM12 16.5V21",
  digestive: "M9.5 3v3.5c0 1.5-1 2.4-2.3 3.3C5.6 11 4.6 12.9 5 15.3c.6 3.4 3.7 5.4 7 5 2.3-.3 3.4-1.6 4.7-2.5 1.5-1 3.3-.9 3.8-2.8.5-1.9-.9-3.5-2.8-3.3-1.5.1-2.4 1.3-3.6 1.1-1.3-.2-1.8-1.6-1.8-2.9V3",
  skin_hair: "M11 4s5 5.6 5 9.4a5 5 0 0 1-10 0C6 9.6 11 4 11 4zM18.5 3.5v3.5M16.75 5.25h3.5",
  stress_mood: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM8.5 14.5c1.8 2 5.2 2 7 0M9 9.5v.5M15 9.5v.5",
  heart_circulation: "M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10zM7 11h3l1.5-2.5 2 5L15 11h2",
  liver: "M4 10c0-4 4-6 9-6 4 0 7 2 7 5 0 5-5 11-9 11-2 0-2-3-4-5-2-1.5-3-3-3-5z",
};
export const GoalIcon = ({ goal, size = 26, className }: { goal: string; size?: number; className?: string }) => (
  <svg {...base(size, 1.75, className)}>
    <path d={GOAL_PATHS[goal] ?? GOAL_PATHS.immune} />
  </svg>
);

/** 영양제 통 (빈 영양제함 안내) */
export const BottleIcon = ({ size = 24, className, strokeWidth = 1.75 }: P) => (
  <svg {...base(size, strokeWidth, className)}>
    <path d="M9 2.5h6M9.5 2.5v3M14.5 2.5v3M8 5.5h8a1.5 1.5 0 0 1 1.5 1.5v12.5a2 2 0 0 1-2 2h-7a2 2 0 0 1-2-2V7A1.5 1.5 0 0 1 8 5.5zM6.5 10.5h11M6.5 16.5h11M10.5 13.5h3" />
  </svg>
);
