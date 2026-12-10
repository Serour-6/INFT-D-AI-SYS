import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** Manila folder with papers that fan out on hover, rebuilt from the reference's "Elsewhere" links. */
export function Folder({ to, label, caption, icon }: { to: string; label: string; caption?: string; icon?: ReactNode }) {
  return (
    <Link to={to} className="folder-link group block min-w-0 rounded-[10px]" aria-label={caption ? `${label}: ${caption}` : label}>
      <span className="folder-shell" aria-hidden="true">
        <span className="folder-back">
          <svg viewBox="0 0 200 120" preserveAspectRatio="none" focusable="false">
            <path className="folder-back-shape" d="M17 4H79C83 4 86 5 89 8L102 20H185C193 20 197 25 197 32V106C197 113 192 117 185 117H15C8 117 3 112 3 105V18C3 10 9 4 17 4Z" />
          </svg>
        </span>
        <span className="folder-paper folder-paper-back"><span className="block paper-line paper-line-short" /><span className="block paper-line" /><span className="block paper-line" /></span>
        <span className="folder-paper folder-paper-middle"><span className="block paper-line paper-line-short" /><span className="block paper-line" /></span>
        <span className="folder-paper folder-paper-front"><span className="block paper-line paper-line-short" /><span className="block paper-line" /><span className="block paper-line paper-line-medium" /></span>
        <span className="folder-front">
          <span className="relative z-1 truncate text-[15px] leading-5 font-medium tracking-[-0.01em] text-heading [text-shadow:0_1px_#ffffff30] compact:text-[13px]">{label}</span>
          {icon && <span className="relative z-1 text-heading/70">{icon}</span>}
        </span>
      </span>
      {caption && <span className="mt-2 block text-center text-[13px] text-muted">{caption}</span>}
    </Link>
  );
}
