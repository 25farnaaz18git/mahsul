import { Link } from "react-router-dom";
export function Mark() {
  return (
    <svg
      viewBox="0 0 42 40"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M5 13c12-.7 19 6.4 19 17-12-1.4-17.7-7.9-19-17ZM36.5 3.5c1 13.3-3.6 22.9-14.8 25.8-.6-12 4.8-19.8 14.8-25.8Z" />
      <path d="m13 20 10 10m8-17L16 36" />
    </svg>
  );
}
export function Brand() {
  return (
    <Link className="brand" to="/" aria-label="maḥṣūl home">
      <Mark />
      <span>maḥṣūl</span>
    </Link>
  );
}
