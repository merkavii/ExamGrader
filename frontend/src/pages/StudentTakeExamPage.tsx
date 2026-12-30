// * ==============================================================================
// *                         StudentTakeExamPage
// * ==============================================================================

import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, Camera, CheckCircle2, Clock, Loader2, Lock, Send } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { studentPortalApi } from "@/api/studentPortal";
import { PageHeader } from "@/components/common/PageHeader";
import { FillInBlankInputs } from "@/components/common/FillInBlankText";
import { QuestionContentWithImage } from "@/components/common/QuestionImageBlock";
import { LoadingState } from "@/components/common/StateViews";
import { questionTypeLabel } from "@/components/common/StatusBadges";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/contexts/AuthContext";
import {
  useExtractStudentAnswerPhoto,
  useSubmitStudentExam,
  useUnlockStudentExam,
} from "@/hooks/useStudentPortal";
import type { AnswerContent, UnlockedExam } from "@/types/domain";

function parseUtcDateMs(raw: string): number {
  const trimmed = raw.trim();
  const hasOffset = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(trimmed);
  const normalized = hasOffset ? trimmed : `${trimmed}Z`;
  return new Date(normalized).getTime();
}

function formatRemainingSeconds(sec: number): string {
  const clamped = Math.max(0, sec);
  const hrs = Math.floor(clamped / 3600);
  const mins = Math.floor((clamped % 3600) / 60);
  const secs = clamped % 60;
  const pad = (n: number) => String(n).padStart(2, "0");
  return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
}

export function StudentTakeExamPage() {
  const { shareToken } = useParams<{ shareToken: string }>();
  const { user } = useAuth();
  const navigate = useNavigate();
  const unlockExam = useUnlockStudentExam();
  const autoSubmittedRef = useRef(false);
  const submitLatestRef = useRef<() => void>(() => {});

  const [unlocked, setUnlocked] = useState<UnlockedExam | null>(null);
  const [needsPassword, setNeedsPassword] = useState(false);
  const [password, setPassword] = useState("");
  const [accessDeniedMessage, setAccessDeniedMessage] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, AnswerContent>>({});
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(null);
  const [draftSavedAt, setDraftSavedAt] = useState<string | null>(null);
  const [tabSwitchCount, setTabSwitchCount] = useState(0);
  const [blurCount, setBlurCount] = useState(0);
  const tabSwitchRef = useRef(0);
  const blurRef = useRef(0);
  const timingsRef = useRef<Record<string, number>>({});
  const activeQuestionRef = useRef<{ id: string; enteredAt: number } | null>(null);
  const proctorEventsRef = useRef<Array<{ type: string; timestamp: string; question_id?: string }>>([]);
  const lastProctorReportRef = useRef<number>(0);

  const flushActiveQuestionTiming = () => {
    const active = activeQuestionRef.current;
    if (!active) return;
    const elapsed = Math.floor((Date.now() - active.enteredAt) / 1000);
    if (elapsed > 0) {
      timingsRef.current[active.id] = (timingsRef.current[active.id] ?? 0) + elapsed;
    }
    activeQuestionRef.current = { id: active.id, enteredAt: Date.now() };
  };

  const trackQuestionFocus = (questionId: string) => {
    if (activeQuestionRef.current?.id === questionId) return;
    flushActiveQuestionTiming();
    activeQuestionRef.current = { id: questionId, enteredAt: Date.now() };
  };

  const submitExam = useSubmitStudentExam(unlocked?.exam_id ?? "");
  const extractPhoto = useExtractStudentAnswerPhoto(unlocked?.exam_id ?? "");
  const [extractingQid, setExtractingQid] = useState<string | null>(null);

  const draftStorageKey =
    user && unlocked ? `exam_draft_${user.id}_${unlocked.exam_id}` : null;

  function loadDraftAnswers(examId: string): Record<string, AnswerContent> {
    if (!user) return {};
    try {
      const raw = localStorage.getItem(`exam_draft_${user.id}_${examId}`);
      if (!raw) return {};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch {
      return {};
    }
  }

  function clearDraftAnswers(examId: string) {
    if (!user) return;
    try {
      localStorage.removeItem(`exam_draft_${user.id}_${examId}`);
    } catch {
      // ignore storage errors
    }
  }

  useEffect(() => {
    if (!shareToken) return;
    setUnlocked(null);
    setAccessDeniedMessage(null);
    setNeedsPassword(false);

    unlockExam.mutate(
      { shareToken, payload: {} },
      {
        onSuccess: (data) => {
          setUnlocked(data);
          autoSubmittedRef.current = false;
          tabSwitchRef.current = data.tab_switch_count ?? 0;
          blurRef.current = data.blur_count ?? 0;
          setTabSwitchCount(tabSwitchRef.current);
          setBlurCount(blurRef.current);
          const draft = data.already_submitted ? {} : loadDraftAnswers(data.exam_id);
          setAnswers({ ...(data.existing_answers ?? {}), ...draft });
        },
        onError: (err) => {
          if (err instanceof ApiError) {
            if (err.status === 403 && err.detail.includes("رمز")) {
              setNeedsPassword(true);
            } else {
              setAccessDeniedMessage(err.detail);
            }
          } else {
            setAccessDeniedMessage("خطا در دریافت اطلاعات آزمون");
          }
        },
      }
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shareToken]);

  useEffect(() => {
    if (!unlocked?.expires_at || unlocked.already_submitted) {
      setRemainingSeconds(null);
      return;
    }
    const targetMs = parseUtcDateMs(unlocked.expires_at);
    const updateTimer = () => {
      const diff = Math.floor((targetMs - Date.now()) / 1000);
      setRemainingSeconds(diff);
    };
    updateTimer();
    const interval = setInterval(updateTimer, 1000);
    return () => clearInterval(interval);
  }, [unlocked]);

  function handleUnlockWithPassword(e: React.FormEvent) {
    e.preventDefault();
    if (!shareToken || !password.trim()) return;
    unlockExam.mutate(
      { shareToken, payload: { password: password.trim() } },
      {
        onSuccess: (data) => {
          setUnlocked(data);
          setNeedsPassword(false);
          autoSubmittedRef.current = false;
          tabSwitchRef.current = data.tab_switch_count ?? 0;
          blurRef.current = data.blur_count ?? 0;
          setTabSwitchCount(tabSwitchRef.current);
          setBlurCount(blurRef.current);
          const draft = data.already_submitted ? {} : loadDraftAnswers(data.exam_id);
          setAnswers({ ...(data.existing_answers ?? {}), ...draft });
        },
        onError: (err) => {
          toast.error(err instanceof ApiError ? err.detail : "رمز اشتباه است");
        },
      }
    );
  }

  useEffect(() => {
    if (!draftStorageKey || !unlocked || unlocked.already_submitted) return;
    if (Object.keys(answers).length === 0) return;
    try {
      localStorage.setItem(draftStorageKey, JSON.stringify(answers));
      setDraftSavedAt(new Date().toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
    } catch {
      // ignore storage errors
    }
  }, [answers, draftStorageKey, unlocked]);

  useEffect(() => {
    if (!unlocked || unlocked.already_submitted || unlocked.track_tab_switches === false) {
      return;
    }

    const recordEvent = (eventType: "tab_switch" | "blur") => {
      const now = Date.now();
      if (now - lastProctorReportRef.current < 800) return;
      lastProctorReportRef.current = now;

      const qid = activeQuestionRef.current?.id;
      if (eventType === "tab_switch") {
        tabSwitchRef.current += 1;
        setTabSwitchCount(tabSwitchRef.current);
        toast.warning("خروج از صفحه آزمون ثبت شد — لطفاً روی برگه آزمون بمانید.");
      } else {
        blurRef.current += 1;
        setBlurCount(blurRef.current);
      }
      proctorEventsRef.current = [
        ...proctorEventsRef.current.slice(-99),
        {
          type: eventType,
          timestamp: new Date(now).toISOString(),
          ...(qid ? { question_id: qid } : {}),
        },
      ];
      void studentPortalApi.reportProctorEvent(unlocked.exam_id, eventType, qid).catch(() => {
        // fallback summary will also be sent on submit
      });
    };

    const handleVisibility = () => {
      if (document.hidden) {
        recordEvent("tab_switch");
      }
    };
    const handleBlur = () => {
      if (!document.hidden) {
        recordEvent("blur");
      }
    };

    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("blur", handleBlur);
    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("blur", handleBlur);
    };
  }, [unlocked]);

  function executeSubmit(isAutoSubmit = false) {
    if (!unlocked || submitExam.isPending || unlocked.already_submitted) return;
    flushActiveQuestionTiming();
    const payload = {
      answers: unlocked.questions
        .map((q) => ({
          question_id: q.id,
          answer_content: answers[q.id] ?? {},
        }))
        .filter((item) => {
          const c = item.answer_content;
          return (
            Boolean(c.selected_option) ||
            Boolean(c.text?.trim()) ||
            (c.numeric_value !== null && c.numeric_value !== undefined) ||
            Boolean(c.matching_pairs && Object.keys(c.matching_pairs).length > 0)
          );
        }),
      anti_cheat:
        unlocked.track_tab_switches === false
          ? undefined
          : {
              tab_switch_count: tabSwitchRef.current,
              blur_count: blurRef.current,
              question_timings: { ...timingsRef.current },
              events: proctorEventsRef.current,
            },
    };

    submitExam.mutate(payload, {
      onSuccess: () => {
        clearDraftAnswers(unlocked.exam_id);
        toast.success(
          isAutoSubmit
            ? "زمان آزمون به پایان رسید؛ پاسخ‌های شما به‌صورت خودکار ثبت شدند"
            : "پاسخ‌های شما با موفقیت ثبت و در تاریخچه ذخیره شد"
        );
        navigate("/student/history", { replace: true });
      },
      onError: (err) => {
        toast.error(err instanceof ApiError ? err.detail : "خطا در ارسال پاسخ‌ها");
      },
    });
  }

  submitLatestRef.current = () => executeSubmit(true);

  useEffect(() => {
    if (!unlocked?.expires_at || unlocked.already_submitted) return;
    if (remainingSeconds !== null && remainingSeconds <= 0 && !autoSubmittedRef.current) {
      autoSubmittedRef.current = true;
      toast.warning("زمان آزمون به پایان رسید — در حال ارسال خودکار پاسخ‌ها...");
      submitLatestRef.current();
    }
  }, [remainingSeconds, unlocked]);

  function updateAnswer(questionId: string, content: AnswerContent) {
    trackQuestionFocus(questionId);
    setAnswers((prev) => ({ ...prev, [questionId]: content }));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    executeSubmit(false);
  }

  if (unlockExam.isPending && !needsPassword && !unlocked && !accessDeniedMessage) {
    return <LoadingState label="در حال بررسی دسترسی و بارگذاری آزمون..." />;
  }

  if (accessDeniedMessage) {
    return (
      <div className="mx-auto max-w-lg py-10">
        <Card className="border-destructive/40">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-destructive">
              <AlertTriangle className="h-5 w-5" />
              عدم امکان دسترسی به آزمون
            </CardTitle>
            <CardDescription>{accessDeniedMessage}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            <Button asChild>
              <Link to="/connections">ارتباط با معلم</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/student/exams">بازگشت به آزمون‌های من</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (needsPassword) {
    return (
      <div className="mx-auto max-w-md py-10">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5 text-primary" />
              آزمون محافظت‌شده با رمز
            </CardTitle>
            <CardDescription>
              برای ورود به این آزمون، رمزی که معلم در اختیارتان گذاشته را وارد کنید.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUnlockWithPassword} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="exam-pass">رمز ورود به آزمون</Label>
                <Input
                  id="exam-pass"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoFocus
                />
              </div>
              <Button type="submit" className="w-full" disabled={unlockExam.isPending}>
                {unlockExam.isPending ? "در حال بررسی..." : "ورود و شروع آزمون"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!unlocked) return null;

  const totalDurationSeconds = unlocked.duration_minutes ? unlocked.duration_minutes * 60 : null;
  const remainingPct =
    remainingSeconds !== null && totalDurationSeconds && totalDurationSeconds > 0
      ? Math.max(0, Math.min(100, (remainingSeconds / totalDurationSeconds) * 100))
      : null;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* نوار تایمر ثابت در بالای صفحه هنگام اسکرول */}
      {remainingSeconds !== null && !unlocked.already_submitted && (
        <div
          className={`sticky top-2 z-30 overflow-hidden rounded-xl border bg-card/95 shadow-lg backdrop-blur supports-[backdrop-filter]:bg-card/85 ${
            remainingSeconds <= 60
              ? "border-destructive/70"
              : remainingSeconds <= 300
                ? "border-warning/70"
                : "border-primary/40"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
            <div className="flex items-center gap-2 text-xs sm:text-sm">
              <Clock
                className={`h-4 w-4 ${
                  remainingSeconds <= 60
                    ? "animate-pulse text-destructive"
                    : remainingSeconds <= 300
                      ? "text-warning"
                      : "text-primary"
                }`}
              />
              <span className="font-medium text-muted-foreground">زمان باقی‌مانده آزمون:</span>
            </div>
            <span
              dir="ltr"
              className={`font-mono text-lg font-extrabold tracking-wider tabular-nums ${
                remainingSeconds <= 60
                  ? "text-destructive"
                  : remainingSeconds <= 300
                    ? "text-warning"
                    : "text-foreground"
              }`}
            >
              {formatRemainingSeconds(remainingSeconds)}
            </span>
          </div>
          {remainingPct !== null && (
            <div className="h-1 w-full bg-secondary">
              <div
                className={`h-full transition-all duration-1000 ${
                  remainingSeconds <= 60
                    ? "bg-destructive"
                    : remainingSeconds <= 300
                      ? "bg-warning"
                      : "bg-primary"
                }`}
                style={{ width: `${remainingPct}%` }}
              />
            </div>
          )}
        </div>
      )}

      <PageHeader
        title={unlocked.title}
        description={`معلم: ${unlocked.teacher_name} • ${unlocked.questions.length} سؤال`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {unlocked.track_tab_switches !== false && !unlocked.already_submitted && (tabSwitchCount > 0 || blurCount > 0) && (
              <Badge
                variant={tabSwitchCount >= 3 || blurCount >= 5 ? "destructive" : "warning"}
                className="text-[11px]"
              >
                ثبت خروج از صفحه: {tabSwitchCount} تب · {blurCount} فوکوس
              </Badge>
            )}
            {draftSavedAt && !unlocked.already_submitted && (
              <Badge variant="outline" className="text-[11px] text-emerald-400">
                ذخیره خودکار ({draftSavedAt})
              </Badge>
            )}
            {unlocked.already_submitted && (
              <Badge variant="success" className="gap-1 px-3 py-1.5">
                <CheckCircle2 className="h-4 w-4" />
                ارسال‌شده
              </Badge>
            )}
          </div>
        }
      />

      {unlocked.already_submitted && (
        <Card className="border-emerald-500/40 bg-emerald-50/40 dark:bg-emerald-950/20">
          <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
            <p className="text-sm font-medium">
              پاسخ‌های شما قبلاً برای این آزمون ثبت نهایی شده است.
            </p>
            <Button size="sm" asChild>
              <Link to="/student/history">مشاهده در تاریخچه آزمون‌ها</Link>
            </Button>
          </CardContent>
        </Card>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        {unlocked.questions.map((q, index) => {
          const current = answers[q.id] ?? {};
          const disabled = unlocked.already_submitted || submitExam.isPending;

          return (
            <Card key={q.id}>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-muted-foreground">
                    سؤال {index + 1}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Badge variant="outline">{questionTypeLabel(q.question_type)}</Badge>
                    <Badge variant="secondary">{q.max_score} نمره</Badge>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {q.question_type !== "fill_in_blank" ? (
                  <QuestionContentWithImage questionText={q.question_text} image={q.image} />
                ) : (
                  <>
                    {q.image && (
                      <QuestionContentWithImage questionText="" image={q.image} />
                    )}
                    <FillInBlankInputs
                      text={q.question_text}
                      value={current.text ?? ""}
                      disabled={disabled}
                      onChange={(joined) => updateAnswer(q.id, { text: joined })}
                    />
                  </>
                )}

                {q.question_type === "multiple_choice" && q.options && (
                  <div className="space-y-2">
                    {q.options.map((opt) => (
                      <label
                        key={opt}
                        className="flex cursor-pointer items-center gap-2.5 rounded-md border p-2.5 text-sm hover:bg-accent"
                      >
                        <input
                          type="radio"
                          name={`q-${q.id}`}
                          disabled={disabled}
                          checked={current.selected_option === opt}
                          onChange={() => updateAnswer(q.id, { selected_option: opt })}
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                )}

                {q.question_type === "true_false" && (
                  <div className="grid grid-cols-2 gap-3">
                    {[
                      { value: "true", label: "صحیح", modifier: "tf-choice--true" },
                      { value: "false", label: "غلط", modifier: "tf-choice--false" },
                    ].map((opt) => {
                      const isChecked = current.selected_option === opt.value;
                      return (
                        <div
                          key={opt.value}
                          className={`rounded-xl border p-3 transition-colors ${
                            isChecked
                              ? opt.value === "true"
                                ? "border-emerald-500/60 bg-emerald-500/10"
                                : "border-rose-500/60 bg-rose-500/10"
                              : "hover:bg-accent/50"
                          }`}
                        >
                          <label className={`tf-choice ${opt.modifier} w-full`}>
                            <input
                              type="checkbox"
                              disabled={disabled}
                              checked={isChecked}
                              onChange={() =>
                                updateAnswer(
                                  q.id,
                                  isChecked ? {} : { selected_option: opt.value }
                                )
                              }
                            />
                            <div className="tf-checkmark" />
                            <span className="text-sm font-semibold">{opt.label}</span>
                          </label>
                        </div>
                      );
                    })}
                  </div>
                )}

                {q.question_type === "numeric" && (
                  <div className="flex items-center gap-2">
                    <Input
                      type="number"
                      step="any"
                      disabled={disabled}
                      placeholder="پاسخ عددی خود را بنویسید..."
                      value={
                        current.numeric_value !== null && current.numeric_value !== undefined
                          ? String(current.numeric_value)
                          : ""
                      }
                      onChange={(e) => {
                        const val = e.target.value;
                        updateAnswer(q.id, {
                          numeric_value: val === "" ? null : Number(val),
                          unit: q.unit ?? undefined,
                        });
                      }}
                    />
                    {q.unit && <Badge variant="outline">{q.unit}</Badge>}
                  </div>
                )}

                {q.question_type === "short_answer" && (
                  <Input
                    disabled={disabled}
                    placeholder="پاسخ کوتاه..."
                    value={current.text ?? ""}
                    onChange={(e) => updateAnswer(q.id, { text: e.target.value })}
                  />
                )}

                {q.question_type === "matching" && q.matching_left_items && q.matching_right_items && (
                  <div className="space-y-2.5 rounded-lg border bg-secondary/20 p-3">
                    <p className="text-xs text-muted-foreground">
                      برای هر مورد سمت راست، گزینه متناظر را انتخاب کنید:
                    </p>
                    {q.matching_left_items.map((leftItem) => {
                      const pairMap = current.matching_pairs ?? {};
                      return (
                        <div
                          key={leftItem}
                          className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between"
                        >
                          <span className="text-sm font-medium">{leftItem}</span>
                          <select
                            disabled={disabled}
                            value={pairMap[leftItem] ?? ""}
                            onChange={(e) => {
                              const nextMap = { ...pairMap };
                              if (e.target.value) nextMap[leftItem] = e.target.value;
                              else delete nextMap[leftItem];
                              updateAnswer(q.id, { matching_pairs: nextMap });
                            }}
                            className="h-9 rounded-md border border-input bg-background px-3 text-sm sm:w-56"
                          >
                            <option value="">انتخاب کنید...</option>
                            {q.matching_right_items?.map((rightItem) => (
                              <option key={rightItem} value={rightItem}>
                                {rightItem}
                              </option>
                            ))}
                          </select>
                        </div>
                      );
                    })}
                  </div>
                )}

                {q.question_type === "essay" && (
                  <Textarea
                    rows={4}
                    disabled={disabled}
                    placeholder="پاسخ تشریحی خود را کامل بنویسید..."
                    value={current.text ?? ""}
                    onChange={(e) => updateAnswer(q.id, { text: e.target.value })}
                  />
                )}

                {unlocked.allow_student_photo_upload &&
                  !disabled &&
                  (q.question_type === "essay" ||
                    q.question_type === "short_answer" ||
                    q.question_type === "numeric") && (
                    <StudentPhotoAnswerButton
                      isLoading={extractingQid === q.id}
                      disabled={Boolean(extractingQid)}
                      onFileSelected={(file) => {
                        setExtractingQid(q.id);
                        extractPhoto.mutate(
                          { imageFile: file, questionId: q.id },
                          {
                            onSuccess: (res) => {
                              if (q.question_type === "numeric") {
                                const parsed = Number(res.text.replace(/[^\d.-]/g, ""));
                                if (Number.isFinite(parsed) && res.text.trim() !== "") {
                                  updateAnswer(q.id, {
                                    numeric_value: parsed,
                                    unit: q.unit ?? undefined,
                                  });
                                } else {
                                  updateAnswer(q.id, { text: res.text });
                                }
                              } else {
                                updateAnswer(q.id, { text: res.text });
                              }
                              toast.success(
                                `متن از عکس خوانده شد (اطمینان ${Math.round(res.confidence)}٪) — پیش از ثبت نهایی بررسی کنید`
                              );
                            },
                            onError: (err) =>
                              toast.error(
                                err instanceof ApiError
                                  ? err.detail
                                  : "خطا در خواندن عکس پاسخ"
                              ),
                            onSettled: () => setExtractingQid(null),
                          }
                        );
                      }}
                    />
                  )}
              </CardContent>
            </Card>
          );
        })}

        {!unlocked.already_submitted && (
          <div className="flex justify-end">
            <Button type="submit" size="lg" disabled={submitExam.isPending} className="gap-2">
              <Send className="h-4 w-4" />
              {submitExam.isPending ? "در حال ثبت نهایی..." : "ثبت نهایی پاسخ‌های آزمون"}
            </Button>
          </div>
        )}
      </form>
    </div>
  );
}

function StudentPhotoAnswerButton({
  onFileSelected,
  isLoading,
  disabled,
}: {
  onFileSelected: (file: File) => void;
  isLoading: boolean;
  disabled: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <div className="flex items-center justify-end pt-1">
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        capture="environment"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFileSelected(f);
          e.target.value = "";
        }}
      />
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="h-8 gap-1.5 text-xs"
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
      >
        {isLoading ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <Camera className="h-3.5 w-3.5 text-primary" />
        )}
        {isLoading ? "در حال خواندن دست‌خط..." : "آپلود عکس دست‌نویس (خواندن با AI)"}
      </Button>
    </div>
  );
}
