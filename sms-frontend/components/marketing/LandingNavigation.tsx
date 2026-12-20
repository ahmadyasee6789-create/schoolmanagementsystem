"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowUpRight, Menu, X } from "lucide-react";
import SchoolixLogo from "@/components/brand/SchoolixLogo";
import styles from "./LandingPage.module.css";

const links = [
  { href: "#features", label: "Features" },
  { href: "#product", label: "Product Preview" },
  { href: "#pricing", label: "Pricing" },
  { href: "#contact", label: "Contact Sales" },
];

export default function LandingNavigation() {
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  return (
    <header className={styles.header}>
      <nav
        className={`${styles.container} ${styles.navigation}`}
        aria-label="Main navigation"
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            setOpen(false);
            toggle.current?.focus();
          }
        }}
      >
        <Link
          href="/"
          prefetch={false}
          className={styles.brand}
          aria-label="Schoolix home"
        >
          <SchoolixLogo variant="full" size={32} />
        </Link>
        <div className={styles.desktopLinks}>
          {links.map((link) => (
            <a key={link.href} href={link.href}>
              {link.label}
            </a>
          ))}
        </div>
        <div className={styles.desktopActions}>
          <Link prefetch={false} href="/request-demo" className={styles.smallButton}>
            Request Demo
          </Link>
          <Link prefetch={false} href="/signin" className={styles.login}>
            Login
          </Link>
          <a href="#contact" className={styles.login}>
            Book Demo <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        </div>
        <button
          ref={toggle}
          type="button"
          aria-label={open ? "Close navigation" : "Open navigation"}
          aria-expanded={open}
          aria-controls="public-mobile-navigation"
          className={styles.menuToggle}
          onClick={() => setOpen(!open)}
        >
          {open ? <X size={23} /> : <Menu size={23} />}
        </button>
        {open && (
          <div id="public-mobile-navigation" className={styles.mobileLinks}>
            {links.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
              >
                {link.label}
              </a>
            ))}
            <Link href="/request-demo" prefetch={false}>
              Request Demo
            </Link>
            <Link href="/signin" prefetch={false}>
              Login
            </Link>
            <a
              href="#contact"
              className={styles.smallButton}
              onClick={() => setOpen(false)}
            >
              Book Demo <ArrowUpRight size={16} aria-hidden="true" />
            </a>
          </div>
        )}
      </nav>
    </header>
  );
}
