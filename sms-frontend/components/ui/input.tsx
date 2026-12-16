import type { ComponentProps } from "react";

export function Input({ className = "", ...props }: ComponentProps<"input">) {
  return <input data-slot="input" className={"h-10 w-full rounded-md border border-line bg-input px-3 text-sm text-foreground outline-none focus-visible:ring-2 focus-visible:ring-brand-focus disabled:opacity-50 " + className} {...props} />;
}
