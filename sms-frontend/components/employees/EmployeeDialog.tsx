"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import { Button } from "@/components/ui/button";

export default function EmployeeDialog({ title, children, onClose }: {
  title: string; children: ReactNode; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useId();
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);

  return <dialog ref={dialog} aria-labelledby={heading} onCancel={(event) => { event.preventDefault(); onClose(); }}
    className="m-auto max-h-[90vh] w-[min(94vw,42rem)] overflow-auto rounded-xl border border-line bg-dialog p-5 text-foreground shadow-xl backdrop:bg-black/55 sm:p-6">
    <header className="mb-5 flex items-center justify-between gap-3">
      <h2 id={heading} className="text-lg font-semibold">{title}</h2>
      <Button variant="outline" onClick={onClose}>Close</Button>
    </header>
    {children}
  </dialog>;
}
