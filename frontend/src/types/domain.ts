// * ==============================================================================
// *                          Domain Types
// * ==============================================================================
// ? این فایل آینه دقیق مدل‌های Pydantic در Backend است - domain/models/*.py و
// ? grading/aggregator.py و analytics/*.py. هیچ فیلدی اینجا حدس زده نشده؛
// ? هرکدام مستقیماً از خواندن کد واقعی Backend استخراج شده‌اند.
//
// ! اگر Backend فیلدی اضافه/حذف کرد، این فایل باید دستی هماهنگ شود - این
// ! پروژه از تولید خودکار Type از OpenAPI استفاده نمی‌کند (تا وابستگی اضافه
// ! نشود)، پس این‌جا تنها منبع حقیقت سمت Frontend برای شکل داده‌هاست.

// * --------------------------- Enums (domain/models/enums.py) ---------------------------

export type QuestionType =
  | "multiple_choice"
  | "true_false"
  | "short_answer"
  | "fill_in_blank"
  | "numeric"
  | "matching"
  | "essay";

// ? فقط این ۵ نوع در Backend فعلی واقعاً Grader دارند (grading/orchestrator.py).
// ? matching و fill_in_blank در enum هست ولی هیچ Grader ای برایشان ثبت نشده -
// ? پس در فرم ساخت سؤال نباید انتخاب‌پذیر باشند.
export const GRADABLE_QUESTION_TYPES: QuestionType[] = [
  "multiple_choice",
  "true_false",
  "numeric",
  "short_answer",
  "fill_in_blank",
  "matching",
  "essay",
];

export type AnswerSource = "manual" | "image" | "pdf" | "excel" | "api";

export type GradingStatus = "not_graded" | "graded" | "needs_review" | "teacher_overridden";

export type GradingMethod = "rule_based" | "llm" | "teacher";

// * ------------------------------------ Exam ------------------------------------

export interface AcceptedAlternative {
  text: string;
  score_ratio: number;
}

export interface CorrectAnswer {
  selected_option?: string | null;
  text?: string | null;
  numeric_value?: number | null;
  unit?: string | null;
  matching_pairs?: Record<string, string> | null;
  essay_reference?: string | null;
  short_answer_mode?: "strict" | "partial";
  accepted_alternatives?: AcceptedAlternative[] | null;
}

export interface RubricCriterion {
  description: string;
  points: number;
}

export interface Rubric {
  criteria: RubricCriterion[];
}

export type QuestionImagePlacement = "above" | "below" | "left" | "right";

export interface QuestionImage {
  image_data_url: string;
  placement: QuestionImagePlacement;
  width_percent: number;
  max_height_px?: number | null;
}

export interface UploadedQuestionImage {
  image_data_url: string;
  width: number;
  height: number;
}

export interface Question {
  id: string;
  exam_id: string;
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

export interface Exam {
  id: string;
  title: string;
  questions: Question[];
  created_at: string;
  owner_teacher_id?: string | null;
  target_class_id?: string | null;
  duration_minutes?: number | null;
  starts_at?: string | null;
  ends_at?: string | null;
  share_token: string;
  has_password: boolean;
  auto_grade_and_publish?: boolean;
  results_published?: boolean;
  allow_student_photo_upload?: boolean;
  shuffle_questions?: boolean;
  shuffle_options?: boolean;
  track_tab_switches?: boolean;
  is_deleted: boolean;
}

// * ---------------------------------- Student / Class ----------------------------------

export interface SchoolClass {
  id: string;
  name: string;
  academic_year?: string | null;
  owner_teacher_id?: string | null;
}

export interface Student {
  id: string;
  full_name: string;
  student_code?: string | null;
  class_id?: string | null;
  user_id?: string | null;
  username?: string | null;
}

export interface AnswerContent {
  selected_option?: string | null;
  text?: string | null;
  numeric_value?: number | null;
  unit?: string | null;
  matching_pairs?: Record<string, string> | null;
}

export interface StudentAnswer {
  id: string;
  exam_id: string;
  student_id: string;
  question_id: string;
  answer_content: AnswerContent;
  source: AnswerSource;
  extraction_confidence?: number | null;
  image_quality?: number | null;
  extracted_text?: string | null;
  source_metadata?: Record<string, string> | null;
}

export interface SheetStatus {
  student_id: string;
  student_full_name: string;
  answered_questions: number;
  total_questions: number;
}

// * ---------------------------------- Grading ----------------------------------

export interface ConfidenceScore {
  image_quality?: number | null;
  extraction_confidence?: number | null;
  grading_confidence: number;
  final_score: number;
}

export interface GradeResult {
  id: string;
  question_id: string;
  student_id: string;
  exam_id: string;
  score: number;
  max_score: number;
  reasoning: string;
  confidence: ConfidenceScore;
  status: GradingStatus;
  grading_method: GradingMethod;
  graded_by: string;
  created_at: string;
  updated_at?: string | null;
}

export interface ExamScoreSummary {
  student_id: string;
  exam_id: string;
  total_score: number;
  max_total_score: number;
  percentage: number;
  graded_question_count: number;
  needs_review_question_count: number;
}

export interface ReviewQueueItem {
  grade_result: GradeResult;
  student_full_name: string;
  student_code?: string | null;
  exam_title: string;
  question_text: string;
  question_topic?: string | null;
  question_type?: QuestionType | null;
  student_answer?: AnswerContent | null;
  extracted_text?: string | null;
  correct_answer?: CorrectAnswer | null;
}

export interface GradeHistoryEntry {
  id: string;
  grade_result_id: string;
  exam_id: string;
  student_id: string;
  question_id: string;
  previous_score?: number | null;
  new_score: number;
  previous_status?: GradingStatus | null;
  new_status: GradingStatus;
  grading_method: GradingMethod;
  graded_by: string;
  reasoning: string;
  changed_by: string;
  created_at: string;
}

export interface SheetProcessingItem {
  student_id: string;
  student_full_name: string;
  student_code?: string | null;
  answered_questions: number;
  total_questions: number;
  graded_questions: number;
  needs_review_count: number;
  overridden_count: number;
  total_score?: number | null;
  max_total_score?: number | null;
  percentage?: number | null;
  overall_status: GradingStatus;
  is_online_submission?: boolean;
  results_published?: boolean;
  tab_switch_count?: number;
  blur_count?: number;
  is_flagged?: boolean;
  question_timings?: Record<string, number> | null;
}

export interface ExamProcessingStatus {
  exam_id: string;
  exam_title: string;
  total_questions: number;
  submitted_sheets_count: number;
  graded_sheets_count: number;
  needs_review_count: number;
  overridden_count: number;
  sheets: SheetProcessingItem[];
}

// * ---------------------------------- Analytics ----------------------------------

export interface QuestionAnalytics {
  question_id: string;
  question_text: string;
  topic?: string | null;
  participant_count: number;
  correct_percentage: number;
  average_score_ratio: number;
}

export interface ExamClassAnalytics {
  exam_id: string;
  participant_count: number;
  average_score: number;
  average_percentage: number;
  highest_score: number;
  lowest_score: number;
  score_distribution: number[];
  question_analytics: QuestionAnalytics[];
  topic_breakdown: Record<string, number>;
}

export interface ExamHistoryEntry {
  exam_id: string;
  exam_title: string;
  total_score: number;
  max_total_score: number;
  percentage: number;
}

export type StudentTrend = "improving" | "declining" | "stable" | "insufficient_data";

export interface StudentAnalytics {
  student_id: string;
  exam_history: ExamHistoryEntry[];
  overall_average_percentage: number;
  topic_breakdown: Record<string, number>;
  trend: StudentTrend;
}

export interface ClassComparison {
  exam_id: string;
  student_percentage: number;
  class_average_percentage: number;
  difference: number;
}

// * ------------------------------ Answer Extraction (Image) ------------------------------
// ? آینه دقیق extraction/answer_sheet_extractor.py

export interface ExtractedAnswer {
  question_id: string;
  raw_text: string;
  suggested_answer: AnswerContent;
  extraction_confidence: number;
  image_quality?: number | null;
}

export interface AnswerSheetExtractionResult {
  image_quality_score: number;
  quality_issues: string[];
  extracted_answers: ExtractedAnswer[];
}

export interface PDFExtractionResult {
  page_count: number;
  extraction_mode: "text" | "ocr" | "hybrid";
  extraction: AnswerSheetExtractionResult;
}

export interface CSVImportSummary {
  total_rows: number;
  imported_count: number;
  skipped_count: number;
  errors: Array<{ row_number: number; detail: string }>;
}

export interface DashboardSummary {
  class_count: number;
  student_count: number;
  exam_count: number;
  graded_sheet_count: number;
  needs_review_count: number;
}

export interface ServicesHealth {
  ocr_provider: string;
  tesseract: {
    available: boolean;
    version?: string;
    languages?: string[];
    configured_language?: string;
    error?: string;
  };
  ollama: {
    available: boolean;
    base_url: string;
    configured_model: string;
    models: string[];
    model_ready?: boolean;
    error?: string;
  };
}

export interface PrintablePagePreview {
  page_number: number;
  width: number;
  height: number;
  image_data_url: string;
}

export interface PrintableExamPreview {
  exam_id: string;
  exam_title: string;
  page_size: "a4" | "a5" | "letter";
  dpi: number;
  page_count: number;
  pages: PrintablePagePreview[];
}

// * ---------------------- Auth, Connections & Student Portal ----------------------

export type UserRole = "teacher" | "student";
export type ConnectionStatus = "pending" | "accepted" | "rejected";

export interface UserProfile {
  id: string;
  username: string;
  user_code: string;
  full_name: string;
  role: UserRole;
  bio?: string | null;
  plan?: "free" | "pro" | "school";
  plan_expires_at?: string | null;
  ai_usage_month?: string | null;
  ai_questions_used_this_month?: number;
  admin_role?: "admin" | "super_admin" | null;
  is_suspended?: boolean;
  impersonated_by?: string | null;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface TeacherStudentConnection {
  id: string;
  teacher_id: string;
  student_id: string;
  requester_id: string;
  status: ConnectionStatus;
  created_at: string;
  updated_at?: string | null;
}

export interface ConnectionSummary {
  id: string;
  status: ConnectionStatus;
  requester_id: string;
  created_at: string;
  peer: UserProfile;
}

export interface SanitizedQuestion {
  id: string;
  exam_id: string;
  question_text: string;
  question_type: QuestionType;
  max_score: number;
  options?: string[] | null;
  unit?: string | null;
  matching_left_items?: string[] | null;
  matching_right_items?: string[] | null;
  image?: QuestionImage | null;
  topic?: string | null;
}

export interface StudentExamListItem {
  exam_id: string;
  title: string;
  teacher_id?: string | null;
  teacher_name: string;
  teacher_username?: string | null;
  target_class_id?: string | null;
  target_class_name?: string | null;
  duration_minutes?: number | null;
  starts_at?: string | null;
  ends_at?: string | null;
  schedule_status?: "open" | "upcoming" | "ended";
  has_password: boolean;
  share_token: string;
  question_count: number;
  total_score: number;
  attempt_status: "not_started" | "in_progress" | "submitted";
  is_graded: boolean;
  graded_score?: number | null;
  max_total_score?: number | null;
}

export interface UnlockedExam {
  exam_id: string;
  title: string;
  teacher_name: string;
  duration_minutes?: number | null;
  started_at: string;
  expires_at?: string | null;
  already_submitted: boolean;
  allow_student_photo_upload?: boolean;
  track_tab_switches?: boolean;
  shuffle_questions?: boolean;
  shuffle_options?: boolean;
  tab_switch_count?: number;
  blur_count?: number;
  questions: SanitizedQuestion[];
  existing_answers: Record<string, AnswerContent>;
}

export interface StudentHistoryItem {
  exam_id: string;
  exam_title: string;
  teacher_name: string;
  started_at: string;
  submitted_at?: string | null;
  attempt_status: string;
  is_graded: boolean;
  total_score?: number | null;
  max_total_score?: number | null;
  percentage?: number | null;
  needs_review_count: number;
  results_published?: boolean;
}

export interface StudentQuestionResultItem {
  question_id: string;
  question_text: string;
  question_type: QuestionType;
  image?: QuestionImage | null;
  student_answer?: AnswerContent | null;
  score: number;
  max_score: number;
  status: GradingStatus;
  reasoning: string;
}

export interface StudentExamResultDetail {
  exam_id: string;
  exam_title: string;
  teacher_name: string;
  total_score: number;
  max_total_score: number;
  percentage: number;
  items: StudentQuestionResultItem[];
}

export interface GradeObjection {
  id: string;
  exam_id: string;
  exam_title: string;
  student_id: string;
  student_name: string;
  question_id?: string | null;
  question_text?: string | null;
  reason?: string | null;
  status: "pending" | "resolved" | "rejected" | string;
  teacher_note?: string | null;
  created_at: string;
  updated_at?: string | null;
}
