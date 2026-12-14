// Tele Dev's own mark: a rounded tile holding a "T" whose crossbar ends in angle brackets.
export default function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" role="img" aria-label="Tele Dev" fill="none">
      <rect width="28" height="28" rx="8" fill="#dab2ff" />
      <path d="M7 10.5 5 14l2 3.5M21 10.5 23 14l-2 3.5" stroke="#0f0f12" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" opacity=".55" />
      <path d="M10 9.5h8M14 9.5v9.5" stroke="#0f0f12" strokeWidth="2.25" strokeLinecap="round" />
    </svg>
  );
}
