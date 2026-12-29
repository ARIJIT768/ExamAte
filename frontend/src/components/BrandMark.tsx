import React from "react";
import Svg, { Path, Rect } from "react-native-svg";

interface BrandMarkProps {
  size?: number;
  color?: string;
}

/**
 * Restrained geometric folio + bookmark mark for ExamAte.
 */
export function BrandMark({ size = 28, color = "#1d4ed8" }: BrandMarkProps) {
  return (
    <Svg width={size} height={size} viewBox="0 0 28 28" fill="none">
      <Rect width={28} height={28} rx={7} fill={color} />
      <Path
        d="M8.5 8.5H15.5C17.1569 8.5 18.5 9.84315 18.5 11.5V19.5H11.5C9.84315 19.5 8.5 18.1569 8.5 16.5V8.5Z"
        stroke="#FFFFFF"
        strokeWidth={1.7}
        strokeLinejoin="round"
      />
      <Path
        d="M12.5 12H15.5M12.5 15H15.5M19.5 10V19.5"
        stroke="#BFDBFE"
        strokeWidth={1.7}
        strokeLinecap="round"
      />
    </Svg>
  );
}
