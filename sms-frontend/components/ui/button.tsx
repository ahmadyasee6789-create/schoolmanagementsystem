import type { ComponentProps } from "react";

type Props = ComponentProps<"button"> & { variant?: "default" | "outline" | "destructive" };

export function Button({ type = "button", variant = "default", className = "", ...props }: Props) {
  const colors = {
    default: "bg-action text-on-action hover:bg-action-hover",
    outline: "border border-line hover:bg-input",
    destructive: "bg-red-700 text-white hover:bg-red-800",
  };
  return <button type={type} data-slot="button" className={"inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-4 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-focus disabled:cursor-not-allowed disabled:opacity-50 " + colors[variant] + " " + className} {...props} />;
}
