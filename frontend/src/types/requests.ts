// * ==============================================================================
// *                       API Request Payload Types
// * ==============================================================================
// ? آینه app/schemas.py - این‌ها بدنه درخواست‌هایی هستند که معلم پر می‌کند؛
// ? فیلدهایی مثل id که سرور خودش می‌سازد، اینجا وجود ندارند (دقیقاً مثل
// ? تصمیم معماری Backend که ExamCreateRequest را از خود Exam جدا نگه داشت).

import type {
  AnswerContent,
  AnswerSource,
  CorrectAnswer,
  QuestionImage,
  QuestionType,
  Rubric,
  UserRole,
} from "./domain";

export interface RegisterRequest {
  username: string;
  full_name: string;
  password: string;
  role: UserRole;
  bio?: string | null;
}

export interface LoginRequest {
  identifier: string;
  password: string;
}

export interface ProfileUpdateRequest {
  full_name?: string | null;
  bio?: string | null;
}

export interface ConnectionRequestBody {
  identifier: string;
}

export interface ExamCreateRequest {
  title: string;
  duration_minutes?: number | null;
  starts_at?: string | null;
  ends_at?: string | null;
  target_class_id?: string | null;
  access_password?: string | null;
  auto_grade_and_publish?: boolean;
  allow_student_photo_upload?: boolean;
  shuffle_questions?: boolean;
  shuffle_options?: boolean;
  track_tab_switches?: boolean;
}

export interface ExamUpdateRequest {
  title?: string | null;
  duration_minutes?: number | null;
  clear_duration?: boolean;
  starts_at?: string | null;
  clear_starts_at?: boolean;
  ends_at?: string | null;
  clear_ends_at?: boolean;
  target_class_id?: string | null;
  clear_target_class?: boolean;
  access_password?: string | null;
  clear_password?: boolean;
  auto_grade_and_publish?: boolean | null;
  results_published?: boolean | null;
  allow_student_photo_upload?: boolean | null;
  shuffle_questions?: boolean | null;
  shuffle_options?: boolean | null;
  track_tab_switches?: boolean | null;
}

export interface QuestionCreateRequest {
  question_text: string;
  question_type: QuestionType;
  correct_answer: CorrectAnswer;
  max_score: number;
  numeric_tolerance?: number | null;
  rubric?: Rubric | null;
  options?: string[] | null;
  image?: QuestionImage | null;
  topic?: string | null;
}

export type QuestionUpdateRequest = QuestionCreateRequest;

export interface SchoolClassCreateRequest {
  name: string;
  academic_year?: string | null;
}

export interface SchoolClassUpdateRequest {
  name: string;
  academic_year?: string | null;
}

export interface ClassStudentAssignRequest {
  student_id: string;
}

export interface ExamUnlockRequest {
  password?: string | null;
}

export interface AntiCheatSubmitPayload {
  tab_switch_count: number;
  blur_count: number;
  question_timings?: Record<string, number>;
  events?: Array<{ type: string; timestamp: string; question_id?: string }>;
}

export interface StudentExamSubmitRequest {
  answers: StudentAnswerSubmitItem[];
  anti_cheat?: AntiCheatSubmitPayload;
}

export interface StudentCreateRequest {
  full_name: string;
  student_code?: string | null;
  class_id?: string | null;
}

export interface StudentAnswerSubmitItem {
  question_id: string;
  answer_content: AnswerContent;
  extraction_confidence?: number | null;
  image_quality?: number | null;
  extracted_text?: string | null;
  source_metadata?: Record<string, string> | null;
}

export interface SheetSubmitRequest {
  answers: StudentAnswerSubmitItem[];
  source?: AnswerSource;
}

export interface TeacherOverrideRequest {
  final_score: number;
  teacher_reasoning: string;
  corrected_answer?: AnswerContent | null;
}
