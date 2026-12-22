import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight, ShieldCheck } from "lucide-react";
import SchoolixLogo from "@/components/brand/SchoolixLogo";
import LandingNavigation from "@/components/marketing/LandingNavigation";
import { FeatureSection, TrustSection, WhySection, ScreensSection, WorkflowSection, PricingSection, FaqSection, FinalCta } from "@/components/marketing/LandingSections";
import { contactEmail, demoHref, demoUrl, siteUrl } from "@/app/lib/publicSite";
import styles from "@/components/marketing/LandingPage.module.css";

const description = "Schoolix brings student records, attendance, fees, examinations, results and reporting together in one organized school management workspace.";
export const metadata: Metadata = {
  title: "Schoolix — A clearer way to manage your school",
  description,
  ...(siteUrl ? { metadataBase: siteUrl, alternates: { canonical: "/" } } : {}),
  openGraph: { title: "Schoolix — School days, made simpler.", description, type: "website", ...(siteUrl ? { url: siteUrl.href } : {}) },
  twitter: { card: "summary", title: "Schoolix — School days, made simpler.", description },
};

export default function LandingPage() {
  return <div className="dark"><div className={`${styles.page} schoolix-landing`}>
    <a href="#main-content" className={styles.skipLink}>Skip to content</a>
    <LandingNavigation />
    <main id="main-content">
      <section className={`${styles.container} ${styles.hero}`} aria-labelledby="hero-title">
        <div className={styles.heroCopy}>
          <p className={styles.heroEyebrow}><span />A connected workspace for your school</p>
          <h1 id="hero-title">Run your school.<br /><span>All in one place.</span></h1>
          <p className={styles.heroDescription}>Coordinate student records, attendance, fees and exams in one workspace for administrators, teachers and finance teams.</p>
          <div className={styles.heroActions}>
            <Link href="/request-demo" prefetch={false} className={styles.primaryButton}>Request Demo <ArrowUpRight size={19} aria-hidden="true" /></Link>
            <a href={demoHref ?? "#contact"} className={styles.textButton}>Book Demo <ArrowUpRight size={16} aria-hidden="true" /></a>
            <a href={contactEmail ? `mailto:${contactEmail}?subject=Schoolix%20sales%20enquiry` : "#contact"} className={styles.textButton}>Contact Sales</a>
          </div>
          <p className={styles.heroFootnote}><ShieldCheck size={17} aria-hidden="true" />Clear school workspaces with role-based access for your team.</p>
        </div>
        <div className={styles.heroVisual}><div className={styles.previewHalo} /><div className={styles.heroVideoFrame}><video className={styles.heroVideo} autoPlay muted loop playsInline preload="auto" poster="/landing/schoolix-product-tour-poster.webp" aria-label="Schoolix product tour featuring the dashboard, students, attendance, examinations, timetables, staff and reports"><source src="/landing/schoolix-product-tour.mp4" type="video/mp4" />Your browser does not support video.</video></div></div>
      </section>
      <TrustSection />
      <FeatureSection />
      <ScreensSection />
      <WhySection />
      <WorkflowSection />
      <PricingSection />
      <FaqSection />
      <FinalCta demoHref={demoHref} demoUrl={demoUrl} contactEmail={contactEmail} />
    </main>
    <footer className={`${styles.container} ${styles.footer}`}>
      <div className={styles.footerTop}>
        <div><Link href="/" prefetch={false} className={styles.brand} aria-label="Schoolix home"><SchoolixLogo variant="full" size={30} /></Link><p>A clearer way to run your school.</p></div>
        <nav aria-label="Footer navigation"><a href="#features">Features</a><a href="#product">Product</a><a href="#pricing">Pricing</a><a href="#faq">FAQ</a><a href="#contact">Contact</a><Link href="/signin" prefetch={false}>Login</Link></nav>
      </div>
      <div className={styles.footerBottom}><span>© {new Date().getFullYear()} Schoolix. All rights reserved.</span>{contactEmail ? <a href={`mailto:${encodeURIComponent(contactEmail)}`}>{contactEmail}</a> : <span>Thoughtfully connected. Purposefully simple.</span>}</div>
    </footer>
  </div></div>;
}
