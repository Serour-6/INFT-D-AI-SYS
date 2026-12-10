import { AnimatePresence, motion } from "motion/react";
import { AtSign, House, Menu, Plus } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { cn } from "../lib/cn";
import { useSession } from "../lib/session";

const itemClass =
  "flex h-11 w-full shrink-0 items-center gap-3 rounded-[20px] px-3.5 text-left font-medium whitespace-nowrap transition-colors duration-140 active:bg-white/15 hover:bg-white/10 focus-visible:outline-2 focus-visible:outline-[#007aff] focus-visible:outline-offset-[-3px]";

function DockButton({ label, onClick, active, children, expanded }: {
  label: string; onClick: () => void; active?: boolean; children: ReactNode; expanded?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      aria-expanded={expanded}
      className={cn(
        "group relative flex size-11 shrink-0 items-center justify-center rounded-full transition-colors duration-140 hover:bg-white/10 active:bg-white/15",
        active && "bg-white/15",
      )}
    >
      {children}
      <span className={cn(expanded && "hidden", "pointer-events-none absolute bottom-[calc(100%+12px)] left-1/2 -translate-x-1/2 translate-y-1 rounded-[9px] bg-black px-2.5 py-1.5 text-[11px] leading-4 whitespace-nowrap text-white opacity-0 shadow-[0_0_0_1px_#ffffff1f,0_6px_20px_#00000040] transition-[opacity,translate] duration-140 group-hover:translate-y-0 group-hover:opacity-100 group-hover:delay-300 group-focus-visible:translate-y-0 group-focus-visible:opacity-100")}>
        {label}
      </span>
    </button>
  );
}

/** Floating black dock at the bottom of every page, with a menu and an account panel. */
export function Dock() {
  const { user, signOut } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState<"menu" | "account" | null>(null);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => setOpen(null), [location.pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(null);
    const onClick = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(null);
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => { document.removeEventListener("keydown", onKey); document.removeEventListener("mousedown", onClick); };
  }, [open]);

  const links = [
    { to: "/", label: "Overview" },
    { to: "/new", label: "New assessment" },
    { to: "/applications", label: "Applications" },
    { to: "/batch", label: "Batch scoring" },
    { to: "/monitoring", label: "Monitoring" },
    { to: "/model", label: "Model" },
    ...(user?.role === "admin" ? [{ to: "/operations", label: "Operations" }, { to: "/admin", label: "Team and audit" }] : []),
  ];

  return (
    <div ref={ref} className="fixed bottom-5 left-1/2 z-40 w-[min(300px,calc(100vw-32px))] -translate-x-1/2">
      <AnimatePresence>
        {open && (
          <motion.div
            key={open}
            initial={{ opacity: 0, y: 8, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 6, scale: 0.98 }}
            transition={{ duration: 0.22, ease: [0.2, 0.75, 0.2, 1] }}
            className="absolute bottom-[calc(100%+10px)] left-0 w-full origin-bottom rounded-[28px] bg-black/90 p-2 text-[14px] text-white shadow-[0_0_0_1px_#ffffff1f,0_12px_40px_#0000004d] backdrop-blur-xl"
          >
            {open === "menu" ? (
              <nav aria-label="Pages">
                {links.map((l, i) => (
                  <NavLink key={l.to} to={l.to} end={l.to === "/"} className={({ isActive }) => cn(itemClass, isActive && "bg-white/10")}>
                    <span className="w-5 text-center text-[#a1a1aa] tabular-nums">{i + 1}</span>
                    {l.label}
                  </NavLink>
                ))}
              </nav>
            ) : (
              <div>
                <div className="px-3.5 pt-2 pb-3">
                  <p className="font-medium">{user?.name}</p>
                  <p className="text-[13px] text-[#a1a1aa]">{user?.email} · {user?.role === "admin" ? "Administrator" : "Credit officer"}</p>
                </div>
                <NavLink to="/account" className={itemClass}>Account and password</NavLink>
                <button type="button" className={itemClass} onClick={async () => { await signOut(); navigate("/signin"); }}>Sign out</button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
      <nav aria-label="Dock" className="mx-auto flex w-fit items-center gap-1 rounded-full bg-black p-1 text-white shadow-[0_0_0_1px_#ffffff1f,0_10px_30px_#00000040]">
        <DockButton label="Overview" onClick={() => navigate("/")} active={location.pathname === "/"}><House className="size-5" strokeWidth={1.8} /></DockButton>
        <DockButton label="New assessment" onClick={() => navigate("/new")} active={location.pathname === "/new"}><Plus className="size-5" strokeWidth={1.8} /></DockButton>
        <DockButton label="Menu" onClick={() => setOpen(open === "menu" ? null : "menu")} active={open === "menu"} expanded={open === "menu"}><Menu className="size-5" strokeWidth={1.8} /></DockButton>
        <DockButton label="Account" onClick={() => setOpen(open === "account" ? null : "account")} active={open === "account"} expanded={open === "account"}><AtSign className="size-5" strokeWidth={1.8} /></DockButton>
      </nav>
    </div>
  );
}
