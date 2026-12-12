/** 건강 고민: id 는 서버 health_goals.csv 의 goal_id, ask 는 AI 도우미에게 보낼 말. */
export const GOALS = [
  { id: "immune", label: "면역", ask: "면역력이 걱정돼" },
  { id: "energy", label: "에너지·피로", ask: "요즘 너무 피곤해" },
  { id: "sleep", label: "수면", ask: "잠을 자주 깨" },
  { id: "eye", label: "눈", ask: "눈이 건조하고 침침해" },
  { id: "bone", label: "뼈", ask: "뼈 건강을 챙기고 싶어" },
  { id: "joint", label: "관절", ask: "무릎 관절이 신경 쓰여" },
  { id: "digestive", label: "장·소화", ask: "소화가 잘 안 돼" },
  { id: "skin_hair", label: "피부·모발·손톱", ask: "머리카락이 많이 빠져" },
  { id: "stress_mood", label: "스트레스·기분", ask: "스트레스가 많아" },
  { id: "heart_circulation", label: "혈행", ask: "혈행 관리하고 싶어" },
] as const;
export type GoalId = (typeof GOALS)[number]["id"];

/** 건강 고민마다 다른 파스텔 색 (선택된 고민은 브랜드 초록) */
export const GOAL_TONE: Record<GoalId, { bg: string; fg: string }> = {
  immune: { bg: "#ffe8e2", fg: "#b8402a" },
  energy: { bg: "#ffecd9", fg: "#a8530f" },
  sleep: { bg: "#ecebfa", fg: "#4a4f9f" },
  eye: { bg: "#fff3c7", fg: "#7f6100" },
  bone: { bg: "#f3ede1", fg: "#7a5a2a" },
  joint: { bg: "#e6eef4", fg: "#3f5c70" },
  digestive: { bg: "#efe8fa", fg: "#6d4aa8" },
  skin_hair: { bg: "#fde6ee", fg: "#a8345e" },
  stress_mood: { bg: "#e4f3ea", fg: "#1f6f54" },
  heart_circulation: { bg: "#ffe4e4", fg: "#b3263a" },
};

