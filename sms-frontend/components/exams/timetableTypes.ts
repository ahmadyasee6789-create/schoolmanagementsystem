export type TimetableExam = {
  id: number;
  name: string;
  start_date: string;
  end_date: string;
  is_published: boolean;
  is_locked: boolean;
};

export type TimetablePaper = {
  id: number;
  exam_id: number;
  classroom_id: number;
  subject_id: number;
  exam_name: string;
  classroom_name: string;
  section: string;
  subject_name: string;
};

export type TimetableEntry = TimetablePaper & {
  exam_paper_id: number;
  exam_published: boolean;
  academic_year_id: number;
  academic_year: string;
  id: number;
  exam_date: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  room: string | null;
  invigilator_member_id: number | null;
  invigilator_name: string | null;
  instructions: string | null;
};

export type TimetableOptions = {
  academic_years: { id: number; name: string; is_active: boolean }[];
  selected_academic_year_id: number | null;
  exams: TimetableExam[];
  exam_papers: TimetablePaper[];
};

export type TeacherOption = { member_id: number; full_name: string };
export type TimetableForm = {
  exam_paper_id: string;
  exam_date: string;
  start_time: string;
  end_time: string;
  room: string;
  invigilator_member_id: string;
  instructions: string;
};

export const emptyTimetableForm: TimetableForm = {
  exam_paper_id: "", exam_date: "", start_time: "09:00", end_time: "12:00",
  room: "", invigilator_member_id: "", instructions: "",
};
