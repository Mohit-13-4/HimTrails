import { DIFFICULTY, UNRATED_COLOR } from "../format";
import type { Difficulty } from "../types";

export function DifficultyBadge({ difficulty }: { difficulty: Difficulty | null }) {
  const { label, color } = difficulty
    ? DIFFICULTY[difficulty]
    : { label: "Not rated", color: UNRATED_COLOR };
  return (
    <span className="badge" style={{ "--dot": color } as React.CSSProperties}>
      {label}
    </span>
  );
}
