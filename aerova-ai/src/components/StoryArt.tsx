export function WaterPath() {
  return (
    <svg
      className="water-trace"
      viewBox="0 0 1400 650"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <path
        className="water-under"
        d="M-90 580C240 365 430 630 672 412S988 530 1120 310s188-65 370-130"
      />
      <path
        className="water-thread"
        pathLength="1"
        d="M-90 580C240 365 430 630 672 412S988 530 1120 310s188-65 370-130"
      />
    </svg>
  );
}
export function Terrain() {
  return (
    <svg
      width="72"
      height="42"
      viewBox="0 0 80 44"
      fill="none"
      stroke="currentColor"
      strokeWidth=".85"
      aria-hidden="true"
    >
      {Array.from({ length: 7 }, (_, i) => (
        <path
          key={i}
          d={
            "M1 " +
            (35 + i) +
            " Q14 " +
            (32 + i) +
            " 22 " +
            (17 + i * 2) +
            " T40 " +
            (15 + i * 2) +
            " Q48 " +
            (2 + i * 4) +
            " 59 " +
            (16 + i * 2) +
            "T79 " +
            (19 + i * 2)
          }
        />
      ))}
    </svg>
  );
}
