"use client";

import { Fragment } from "react";
import { BookOpen, Pencil, Trash2 } from "lucide-react";
import type { ExamPaper } from "./types";

type PapersListProps = {
  grouped: Record<string, { examName: string; papers: ExamPaper[] }>;
  onEdit: (paper: ExamPaper) => void;
  onDelete: (paper: ExamPaper) => void;
  canDelete: boolean;
};
const passRate = (paper: ExamPaper) =>
  Math.round((paper.pass_marks / Math.max(paper.total_marks, 1)) * 100);
const rateClass = (rate: number) =>
  rate >= 60
    ? "border-emerald-400/25 bg-emerald-50 text-emerald-600 dark:border-emerald-400/20 dark:bg-emerald-500/10 dark:text-emerald-400"
    : rate >= 40
      ? "border-amber-400/25 bg-amber-50 text-amber-600 dark:border-amber-400/20 dark:bg-amber-500/10 dark:text-amber-400"
      : "border-red-400/25 bg-red-50 text-red-500 dark:border-red-400/20 dark:bg-red-500/10 dark:text-red-400";

function PaperActions({
  onEdit,
  onDelete,
  canDelete,
}: {
  onEdit: () => void;
  onDelete: () => void;
  canDelete: boolean;
}) {
  return (
    <div className="flex gap-1">
      <button
        type="button"
        title="Edit paper"
        onClick={onEdit}
        className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-[#8B6DF2]/10 hover:text-[#8B6DF2] dark:text-slate-500"
      >
        <Pencil size={16} />
      </button>
      {canDelete && (
        <button
          type="button"
          title="Delete paper and saved marks"
          onClick={onDelete}
          className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-red-500/10 hover:text-red-500 dark:text-slate-500"
        >
          <Trash2 size={16} />
        </button>
      )}
    </div>
  );
}

export default function PapersList({
  grouped,
  onEdit,
  onDelete,
  canDelete,
}: PapersListProps) {
  const groups = Object.entries(grouped);
  return (
    <>
      <div className="space-y-6 sm:hidden">
        {groups.map(([id, group]) => (
          <section key={id}>
            <h2 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              {group.examName}
            </h2>
            <div className="grid gap-3">
              {group.papers.map((paper) => {
                const rate = passRate(paper);
                return (
                  <article
                    key={paper.id}
                    className="rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.03]"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-slate-50">
                          <BookOpen size={15} className="text-[#8B6DF2]" />
                          {paper.subject_name}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-2">
                          <span className="rounded-md border border-blue-400/25 bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-600 dark:border-blue-400/20 dark:bg-blue-500/10 dark:text-blue-400">
                            {paper.classroom_name}
                          </span>
                          <span
                            className={`rounded-md border px-2 py-1 text-xs font-semibold ${rateClass(rate)}`}
                          >
                            {rate}% pass
                          </span>
                        </div>
                      </div>
                      <PaperActions
                        onEdit={() => onEdit(paper)}
                        onDelete={() => onDelete(paper)}
                        canDelete={canDelete}
                      />
                    </div>
                    <p className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-white/5 dark:text-slate-400">
                      Total:{" "}
                      <strong className="text-slate-700 dark:text-slate-200">
                        {paper.total_marks}
                      </strong>{" "}
                      · Pass:{" "}
                      <strong className="text-slate-700 dark:text-slate-200">
                        {paper.pass_marks}
                      </strong>
                    </p>
                  </article>
                );
              })}
            </div>
          </section>
        ))}
      </div>
      <div className="hidden overflow-x-auto rounded-xl border border-slate-200 dark:border-white/10 sm:block">
        <table className="w-full min-w-[760px] border-collapse text-left">
          <thead className="bg-slate-50 dark:bg-white/[0.03]">
            <tr>
              {[
                "Subject",
                "Classroom",
                "Total Marks",
                "Pass Marks",
                "Pass Rate",
                "Actions",
              ].map((heading) => (
                <th
                  key={heading}
                  className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400"
                >
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {groups.map(([id, group]) => (
              <Fragment key={id}>
                <tr className="border-t border-slate-100 bg-slate-50/60 dark:border-white/5 dark:bg-white/[0.02]">
                  <td
                    colSpan={6}
                    className="px-4 py-2 text-xs font-semibold text-slate-500 dark:text-slate-400"
                  >
                    {group.examName}{" "}
                    <span className="ml-2 rounded-full bg-slate-200 px-2 py-0.5 text-[10px] dark:bg-white/10 dark:text-slate-300">
                      {group.papers.length} papers
                    </span>
                  </td>
                </tr>
                {group.papers.map((paper) => {
                  const rate = passRate(paper);
                  return (
                    <tr
                      key={paper.id}
                      className="border-t border-slate-100 transition-colors hover:bg-slate-50 dark:border-white/5 dark:hover:bg-white/[0.02]"
                    >
                      <td className="px-4 py-3 text-sm font-semibold text-slate-900 dark:text-slate-100">
                        <span className="flex items-center gap-2">
                          <BookOpen size={15} className="text-[#8B6DF2]" />
                          {paper.subject_name}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded-md border border-blue-400/25 bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-600 dark:border-blue-400/20 dark:bg-blue-500/10 dark:text-blue-400">
                          {paper.classroom_name}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-200">
                        {paper.total_marks}
                      </td>
                      <td className="px-4 py-3 text-sm text-slate-500 dark:text-slate-400">
                        {paper.pass_marks}
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`rounded-md border px-2 py-1 text-xs font-semibold ${rateClass(rate)}`}
                        >
                          {rate}%
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <PaperActions
                          onEdit={() => onEdit(paper)}
                          onDelete={() => onDelete(paper)}
                          canDelete={canDelete}
                        />
                      </td>
                    </tr>
                  );
                })}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
