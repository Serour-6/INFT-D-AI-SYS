import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useSession } from "../lib/session";
import { Dock } from "./Dock";
import { BubbleField } from "./Orb";
import { StatusBanner } from "./StatusBanner";

export function Wordmark({ className = "text-[34px]" }: { className?: string }) {
  return <span className={`font-script leading-none text-heading ${className}`}>Risk Review</span>;
}

/** White sheet over the grey orb scene, with the dock floating at the bottom. */
export function Shell({ children }: { children: ReactNode }) {
  const { config } = useSession();
  return (
    <>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-black focus:px-4 focus:py-2 focus:text-white">
        Skip to content
      </a>
      <div className="relative z-10 mx-0 min-h-[100svh] rounded-b-[24px] bg-background shadow-[0_1px_0_#0000000d] sm:mx-2.5">
        <header className="mx-auto flex max-w-wide items-center justify-between px-5 pt-6">
          <Link to="/" aria-label="Risk Review, overview" className="-ml-1 rounded-md px-1"><Wordmark className="text-[30px]" /></Link>
          {config && (
            <Link to="/model" className="rounded-full bg-[#f1f0ec] px-3 py-1 text-[12px] font-medium text-muted hover:text-heading">
              Model {config.model_version}
            </Link>
          )}
        </header>
        <main id="main" className="px-5 pt-14 pb-40 sm:pl-12"><StatusBanner />{children}</main>
      </div>
      <footer className="relative h-[380px] overflow-hidden">
        <BubbleField />
        <p className="absolute inset-x-0 top-10 z-10 mx-auto max-w-content px-5 text-center text-[13px] text-muted">
          Synthetic data only. The model estimates risk; a person makes every credit decision.
        </p>
      </footer>
      <Dock />
    </>
  );
}
