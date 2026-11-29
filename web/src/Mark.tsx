export function Mark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 31 7" width="4.4em" height="1em" aria-hidden="true">
      {[0, 8, 16].map((x) => (
        <rect key={x} x={x} y="0" width="7" height="7" fill="currentColor" />
      ))}
      <rect x="24.5" y="0.5" width="6" height="6" fill="none" stroke="currentColor" strokeWidth="1" />
    </svg>
  );
}
