export type IconName =
  | "home"
  | "route"
  | "library"
  | "chat"
  | "phone"
  | "report"
  | "trend"
  | "comment"
  | "badge"
  | "inbox"
  | "audit"
  | "users"
  | "map"
  | "assign"
  | "blocker"
  | "folder"
  | "doc"
  | "persona"
  | "rubric"
  | "quality"
  | "log"
  | "settings"
  | "key";

const PATHS: Record<IconName, React.ReactNode> = {
  home: <path d="M3 10.5L12 4l9 6.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />,
  route: (
    <>
      <circle cx="6" cy="6" r="2.5" />
      <circle cx="18" cy="18" r="2.5" />
      <path d="M8.5 6H14a4 4 0 0 1 0 8h-4a4 4 0 0 0 0 8h5.5" />
    </>
  ),
  library: (
    <>
      <path d="M4 4h5v16H4zM11 4h4v16h-4z" />
      <path d="M17.5 4.8l3 15" />
    </>
  ),
  chat: <path d="M4 5h16v11H9l-5 4z" />,
  phone: (
    <>
      <path d="M7.5 3.5h-2A2.5 2.5 0 0 0 3 6c0 8.3 6.7 15 15 15a2.5 2.5 0 0 0 2.5-2.5v-2l-4.5-1.8-2 2.4a15.6 15.6 0 0 1-5.6-5.6l2.4-2z" />
    </>
  ),
  report: (
    <>
      <path d="M6 3h8l4 4v14H6z" />
      <path d="M14 3v4h4M9 13h6M9 17h4" />
    </>
  ),
  trend: (
    <>
      <path d="M4 19V5M4 19h16" />
      <path d="M8 15l3.5-4.5L15 13l4-6" />
    </>
  ),
  comment: (
    <>
      <path d="M5 5h14v10H12l-4 4v-4H5z" />
      <path d="M9 9h6" />
    </>
  ),
  badge: (
    <>
      <path d="M12 3l7 3v6c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6l7-3z" />
      <path d="M9 12l2 2 4-4" />
    </>
  ),
  inbox: (
    <>
      <path d="M3 13h5l1.5 3h5L16 13h5" />
      <path d="M3 13l2.5-8h13L21 13v6H3z" />
    </>
  ),
  audit: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path d="M15.5 15.5L21 21M9 11h4" />
    </>
  ),
  users: (
    <>
      <circle cx="9" cy="8" r="3.2" />
      <path d="M3 20a6 6 0 0 1 12 0M16.5 5.2a3.2 3.2 0 0 1 0 5.6M18 20a6 6 0 0 0-2.5-4.9" />
    </>
  ),
  map: (
    <>
      <path d="M12 3l8 5v8l-8 5-8-5V8z" />
      <path d="M12 8v8M8 10.5v3M16 10.5v3" />
    </>
  ),
  assign: (
    <>
      <path d="M5 4h11l3 3v13H5z" />
      <path d="M9 12l2 2 4-4" />
    </>
  ),
  blocker: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M6 6l12 12" />
    </>
  ),
  folder: <path d="M3 6h6l2 2.5h10V19H3z" />,
  doc: (
    <>
      <path d="M7 3h7l4 4v14H7z" />
      <path d="M14 3v4h4M10 12h6M10 16h4" />
    </>
  ),
  persona: (
    <>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M5 20a7 7 0 0 1 14 0" />
    </>
  ),
  rubric: (
    <>
      <path d="M4 5h16v14H4z" />
      <path d="M4 10h16M10 10v9" />
    </>
  ),
  quality: (
    <>
      <path d="M12 4l2.3 4.8 5.2.7-3.8 3.6.9 5.2-4.6-2.5-4.6 2.5.9-5.2L4.5 9.5l5.2-.7z" />
    </>
  ),
  log: (
    <>
      <path d="M5 4h14v16H5z" />
      <path d="M8.5 9h7M8.5 12.5h7M8.5 16h4" />
    </>
  ),
  settings: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 3v2.2M12 18.8V21M21 12h-2.2M5.2 12H3M18.4 5.6l-1.6 1.6M7.2 16.8l-1.6 1.6M18.4 18.4l-1.6-1.6M7.2 7.2L5.6 5.6" />
    </>
  ),
  key: (
    <>
      <path d="m2 21 9.6-9.6" />
      <path d="m7.5 15.5 2.3 2.3a1 1 0 0 1 0 1.4l-2.1 2.1a1 1 0 0 1-1.4 0L4 19" />
      <circle cx="15.5" cy="7.5" r="5.5" />
    </>
  ),
};

export default function Icon({
  name,
  className = "h-4 w-4",
}: {
  name: IconName;
  className?: string;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {PATHS[name]}
    </svg>
  );
}
