
"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ChevronDown,
  LogOut,
  UserRound,
  LockKeyhole,
  Download,
} from "lucide-react";
import { usePwa } from "@/app/providers/PwaProvider";

interface TopbarUserMenuProps {
  fullName?: string | null;
  email?: string | null;
  role?: string | null;
  onLogout: () => void;
}

export default function TopbarUserMenu({
  fullName,
  email,
  role,
  onLogout,
}: TopbarUserMenuProps) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const router = useRouter();
  const { canInstall, install } = usePwa();

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };

    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, []);

  const initials = fullName?.trim()
    ? fullName.trim().split(/\s+/).map((n) => n[0])
        .slice(0, 2).join("").toUpperCase()
    : "U";

  const navigate = (href: string) => {
    setOpen(false);
    router.push(href);
  };

  return (
    <div className="relative shrink-0" ref={ref}>
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="true"
        aria-label="Open user menu"
        title="Profile menu"
        onClick={() => setOpen((v) => !v)}
        className={`flex items-center gap-1 rounded-[10px] border px-[10px] py-[6px] transition-colors duration-200 sm:gap-2 sm:px-3 ${
          open
            ? "border-brand-decor bg-brand-soft"
            : "border-line hover:border-brand-decor hover:bg-hover"
        }`}
      >
        <div className="flex h-[30px] w-[30px] shrink-0 items-center justify-center rounded-full bg-brand-action text-[0.72rem] font-bold text-brand-on-action">
          {initials}
        </div>

        <span className="hidden max-w-[120px] truncate text-[0.82rem] font-medium text-foreground sm:block">
          {fullName ?? "User"}
        </span>

        <ChevronDown
          size={18}
          className={`hidden text-subtle transition-transform duration-200 sm:block ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div className="absolute right-0 top-[calc(100%+8px)] z-50 w-64 max-w-[calc(100vw-16px)] overflow-hidden rounded-xl border border-line bg-dialog shadow-[var(--shadow)]">
          {/* User information */}
          <div className="px-4 py-3">
            <p className="truncate text-[0.82rem] font-semibold text-foreground">
              {fullName ?? "User"}
            </p>
            {role && <p className="mt-0.5 text-[0.72rem] capitalize text-subtle">{role}</p>}
            {email && (
              <p className="mt-0.5 truncate text-[0.72rem] text-subtle">
                {email}
              </p>
            )}
          </div>

          <div className="border-t border-line" />

          {/* Account actions */}
          <div className="py-1">
            {canInstall && <button type="button" onClick={() => { setOpen(false); void install(); }} className="flex min-h-11 w-full items-center gap-3 px-4 py-2.5 text-left text-[0.84rem] text-secondary transition-colors hover:bg-hover">
              <Download size={17} aria-hidden="true" /> Install App
            </button>}
            <button
              type="button"
              onClick={() => navigate("/profile")}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[0.84rem] text-secondary transition-colors hover:bg-hover"
            >
              <UserRound size={17} />
              My Profile
            </button>

            <button
              type="button"
              onClick={() => navigate("/settings/security")}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[0.84rem] text-secondary transition-colors hover:bg-hover"
            >
              <LockKeyhole size={17} />
              Change Password
            </button>
          </div>

          <div className="border-t border-line" />

          {/* Logout */}
          <div className="py-1">
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                onLogout();
              }}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[0.84rem] text-danger transition-colors hover:bg-danger-soft"
            >
              <LogOut size={17} />
              Logout
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
