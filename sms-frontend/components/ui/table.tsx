import type { ComponentProps } from "react";

export function Table({ className = "", ...props }: ComponentProps<"table">) {
  return <div data-slot="table-container" className="w-full overflow-x-auto">
    <table data-slot="table" className={"w-full text-sm " + className} {...props} />
  </div>;
}

export function TableHeader(props: ComponentProps<"thead">) {
  return <thead data-slot="table-header" {...props} />;
}

export function TableBody(props: ComponentProps<"tbody">) {
  return <tbody data-slot="table-body" {...props} />;
}

export function TableRow(props: ComponentProps<"tr">) {
  return <tr data-slot="table-row" {...props} />;
}

export function TableHead({ className = "", ...props }: ComponentProps<"th">) {
  return <th data-slot="table-head" scope="col" className={"px-4 py-3 text-start font-semibold " + className} {...props} />;
}

export function TableCell({ className = "", ...props }: ComponentProps<"td">) {
  return <td data-slot="table-cell" className={"px-4 py-3 " + className} {...props} />;
}
