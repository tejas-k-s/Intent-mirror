import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function base(props: IconProps) {
  return {
    xmlns: "http://www.w3.org/2000/svg",
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
    focusable: false,
    ...props,
    className: props.className ?? "h-5 w-5",
  };
}

export function MirrorMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 40 40"
      className={className}
      aria-hidden="true"
      focusable="false"
    >
      <rect width="40" height="40" rx="12" fill="#17151d" />
      <circle cx="16" cy="20" r="8.2" fill="none" stroke="#b7afff" strokeWidth="1.8" />
      <circle cx="24" cy="20" r="8.2" fill="none" stroke="#6c5ce7" strokeWidth="1.8" />
      <path d="M20 12.4v15.2" stroke="#fffdf9" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function Sparkle(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M12 3.5l1.7 4.7 4.8 1.8-4.8 1.8L12 16.5l-1.7-4.7L5.5 10l4.8-1.8L12 3.5z" />
      <path d="M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z" />
    </svg>
  );
}

export function Lock(props: IconProps) {
  return (
    <svg {...base(props)}>
      <rect x="4.5" y="10.5" width="15" height="10" rx="2.5" />
      <path d="M8 10.5V8a4 4 0 018 0v2.5" />
      <path d="M12 14.5v2.2" />
    </svg>
  );
}

export function Plus(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

export function Trash(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M4.5 7h15M9.5 7V5.5A1.5 1.5 0 0111 4h2a1.5 1.5 0 011.5 1.5V7" />
      <path d="M6.5 7l.8 12a2 2 0 002 1.9h5.4a2 2 0 002-1.9l.8-12" />
      <path d="M10 11v6M14 11v6" />
    </svg>
  );
}

export function ChevronDown(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M6 9.5l6 6 6-6" />
    </svg>
  );
}

export function Check(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M5 12.5l4.2 4.2L19 7" />
    </svg>
  );
}

export function Copy(props: IconProps) {
  return (
    <svg {...base(props)}>
      <rect x="8.5" y="8.5" width="11" height="11" rx="2" />
      <path d="M15.5 8.5v-2a2 2 0 00-2-2h-7a2 2 0 00-2 2v7a2 2 0 002 2h2" />
    </svg>
  );
}

export function ArrowRight(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M4.5 12h15M13.5 6l6 6-6 6" />
    </svg>
  );
}

export function AlertTriangle(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M12 3.8L21 20H3L12 3.8z" />
      <path d="M12 9.2v4.6M12 17.2v.1" />
    </svg>
  );
}

export function Users(props: IconProps) {
  return (
    <svg {...base(props)}>
      <circle cx="9" cy="8.5" r="3.2" />
      <path d="M3.8 19.5c.4-3 2.5-4.7 5.2-4.7s4.8 1.7 5.2 4.7" />
      <path d="M15.6 5.6a3.2 3.2 0 010 5.8M17.2 14.9c1.8.5 3 1.9 3.3 4.1" />
    </svg>
  );
}

export function Split(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M4 5.5h5l4 6.5 4 6.5h3" />
      <path d="M4 18.5h5l3.2-4.8M17 5.5h3" />
      <path d="M17.5 3l2.5 2.5L17.5 8M17.5 16l2.5 2.5-2.5 2.5" />
    </svg>
  );
}

export function MessageSquare(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M20 15.5a2.5 2.5 0 01-2.5 2.5H9l-4.5 3v-3.2A2.5 2.5 0 013.5 15V6.5A2.5 2.5 0 016 4h11.5A2.5 2.5 0 0120 6.5v9z" />
      <path d="M7.5 9h9M7.5 12.5h6" />
    </svg>
  );
}

export function Refresh(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M20 5.5v5h-5" />
      <path d="M19.4 10.5A7.7 7.7 0 105.5 15" />
    </svg>
  );
}

export function Close(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

export function Info(props: IconProps) {
  return (
    <svg {...base(props)}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 11v5.2M12 7.8v.2" />
    </svg>
  );
}

export function Shield(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M12 3.2l7 2.6v5.1c0 4.4-3 7.4-7 9.9-4-2.5-7-5.5-7-9.9V5.8l7-2.6z" />
      <path d="M8.8 11.8l2.2 2.2 4.2-4.4" />
    </svg>
  );
}

export function Wand(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M4 20l11-11" />
      <path d="M12.5 5.5l1-2.5 1 2.5 2.5 1-2.5 1-1 2.5-1-2.5-2.5-1 2.5-1z" />
      <path d="M18 13l.7 1.8 1.8.7-1.8.7L18 18l-.7-1.8-1.8-.7 1.8-.7L18 13z" />
    </svg>
  );
}

export function Eye(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M2.8 12s3.2-5.8 9.2-5.8 9.2 5.8 9.2 5.8-3.2 5.8-9.2 5.8S2.8 12 2.8 12z" />
      <circle cx="12" cy="12" r="2.7" />
    </svg>
  );
}

export function Quote(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M9.5 6.5c-2.8.7-4.5 2.7-4.5 5.6V18h5v-5H7.2c0-2 .8-3.2 2.3-3.7V6.5z" />
      <path d="M19 6.5c-2.8.7-4.5 2.7-4.5 5.6V18h5v-5h-2.8c0-2 .8-3.2 2.3-3.7V6.5z" />
    </svg>
  );
}

export function Send(props: IconProps) {
  return (
    <svg {...base(props)}>
      <path d="M4.5 11.5l15-7-7 15-2.2-6.3-5.8-1.7z" />
      <path d="M10.3 13.2L19.5 4.5" />
    </svg>
  );
}

export function Globe(props: IconProps) {
  return (
    <svg {...base(props)}>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M3.8 12h16.4" />
      <path d="M12 3.5c2.3 2.4 3.5 5.3 3.5 8.5s-1.2 6.1-3.5 8.5c-2.3-2.4-3.5-5.3-3.5-8.5S9.7 5.9 12 3.5z" />
    </svg>
  );
}
