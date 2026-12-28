// * ==============================================================================
// *                  AdminConsolePage (Admin & Super Admin)
// * ==============================================================================

import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  Ban,
  Crown,
  KeyRound,
  LogIn,
  LogOut,
  RefreshCw,
  ScrollText,
  Search,
  Settings2,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";
import { toast } from "sonner";
import {
  adminApi,
  getStoredAdminToken,
  setStoredAdminToken,
  startImpersonationSession,
  type AdminAuditLog,
  type AdminOverview,
  type AdminPlan,
  type AdminSetting,
} from "@/api/admin";
import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { PageSkeleton } from "@/components/ui/skeleton";
import { formatFaNumber } from "@/lib/formatNumber";
import type { UserProfile } from "@/types/domain";

type AdminUser = UserProfile & { admin_role?: string | null; is_suspended?: boolean };

export function AdminConsolePage() {
  const navigate = useNavigate();
  const [me, setMe] = useState<(UserProfile & { admin_role: "admin" | "super_admin" }) | null>(null);
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [plans, setPlans] = useState<AdminPlan[]>([]);
  const [settingsList, setSettingsList] = useState<AdminSetting[]>([]);
  const [logs, setLogs] = useState<AdminAuditLog[]>([]);
  const [userSearch, setUserSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [actionFilter, setActionFilter] = useState("");

  // Dialog states
  const [impTarget, setImpTarget] = useState<AdminUser | null>(null);
  const [impReason, setImpReason] = useState("بررسی و رفع مشکل کاربر");
  const [planTarget, setPlanTarget] = useState<AdminUser | null>(null);
  const [planChoice, setPlanChoice] = useState("pro");
  const [planDays, setPlanDays] = useState("30");
  const [pwdTarget, setPwdTarget] = useState<AdminUser | null>(null);
  const [newPwd, setNewPwd] = useState("");
  const [pwdReason, setPwdReason] = useState("درخواست بازیابی رمز عبور کاربر");

  const isSuper = me?.admin_role === "super_admin";

  const refreshAll = useCallback(async () => {
    try {
      const [ov, usr, pls, sets, aud] = await Promise.all([
        adminApi.overview(),
        adminApi.listUsers({ q: userSearch || undefined, role: roleFilter || undefined }),
        adminApi.listPlans(),
        adminApi.listSettings(),
        adminApi.listAuditLogs(actionFilter || undefined),
      ]);
      setOverview(ov);
      setUsers(usr);
      setPlans(pls);
      setSettingsList(sets);
      setLogs(aud);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setStoredAdminToken(null);
        navigate("/admin/login", { replace: true });
      } else {
        toast.error(err instanceof ApiError ? err.detail : "خطا در بارگذاری اطلاعات پنل");
      }
    }
  }, [navigate, userSearch, roleFilter, actionFilter]);

  useEffect(() => {
    if (!getStoredAdminToken()) {
      navigate("/admin/login", { replace: true });
      return;
    }
    adminApi
      .me()
      .then(async (profile) => {
        setMe(profile);
        await refreshAll();
      })
      .catch(() => {
        setStoredAdminToken(null);
        navigate("/admin/login", { replace: true });
      })
      .finally(() => setLoading(false));
  }, [navigate, refreshAll]);

  function handleAdminLogout() {
    setStoredAdminToken(null);
    navigate("/admin/login", { replace: true });
  }

  async function handleImpersonateConfirm() {
    if (!impTarget) return;
    try {
      const res = await adminApi.impersonate(impTarget.id, impReason.trim());
      startImpersonationSession(res.access_token, {
        adminUsername: res.impersonated_by,
        targetUsername: res.target_user.username,
        targetFullName: res.target_user.full_name,
        targetRole: res.target_user.role,
      });
      toast.success(`وارد حساب پشتیبانی @${res.target_user.username} شدید`);
      window.location.href = res.target_user.role === "student" ? "/student" : "/";
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در ورود پشتیبانی");
    }
  }

  async function handleToggleSuspend(target: AdminUser) {
    const next = !target.is_suspended;
    const reason = window.prompt(
      next
        ? `دلیل مسدودسازی @${target.username} را وارد کنید:`
        : `دلیل رفع مسدودی @${target.username} را وارد کنید:`,
      next ? "نقض قوانین یا درخواست پشتیبانی" : "رفع مشکل کاربر"
    );
    if (!reason || reason.trim().length < 3) return;
    try {
      await adminApi.updateStatus(target.id, next, reason.trim());
      toast.success(next ? "حساب مسدود شد" : "مسدودی حساب رفع شد");
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر وضعیت");
    }
  }

  async function handleRevokeSessions(target: AdminUser) {
    try {
      await adminApi.revokeSessions(target.id);
      toast.success(`تمام نشست‌های فعال @${target.username} بسته شد`);
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در بستن نشست‌ها");
    }
  }

  async function handleChangeAdminRole(target: AdminUser, nextRole: "admin" | "super_admin" | null) {
    const reason = window.prompt(
      `دلیل تغییر سطح دسترسی مدیریتی @${target.username}:`,
      "مدیریت سطح دسترسی تیم"
    );
    if (!reason || reason.trim().length < 3) return;
    try {
      await adminApi.updateAdminRole(target.id, nextRole, reason.trim());
      toast.success("سطح دسترسی مدیریتی به‌روزرسانی شد");
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر سطح دسترسی");
    }
  }

  async function handleSaveUserPlan() {
    if (!planTarget) return;
    try {
      await adminApi.updateUserPlan(
        planTarget.id,
        planChoice,
        Number(planDays) || 30,
        "تنظیم دستی توسط سوپرادمین"
      );
      toast.success(`پلن @${planTarget.username} به‌روزرسانی شد`);
      setPlanTarget(null);
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر پلن");
    }
  }

  async function handleResetPasswordConfirm() {
    if (!pwdTarget) return;
    try {
      await adminApi.resetPassword(pwdTarget.id, newPwd, pwdReason.trim());
      toast.success(`رمز عبور @${pwdTarget.username} تغییر کرد و نشست‌های قبلی بسته شدند`);
      setPwdTarget(null);
      setNewPwd("");
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در بازنشانی رمز");
    }
  }

  async function handleSavePlan(plan: AdminPlan) {
    try {
      await adminApi.updatePlan(plan.id, {
        label_fa: plan.label_fa,
        monthly_price_toman: Number(plan.monthly_price_toman) || 0,
        yearly_price_toman: Number(plan.yearly_price_toman) || 0,
        max_classes: plan.max_classes,
        clear_max_classes: plan.max_classes === null,
        max_students: plan.max_students,
        clear_max_students: plan.max_students === null,
        max_active_exams: plan.max_active_exams,
        clear_max_active_exams: plan.max_active_exams === null,
        monthly_ai_questions: plan.monthly_ai_questions,
        clear_monthly_ai_questions: plan.monthly_ai_questions === null,
      });
      toast.success(`قیمت و محدودیت‌های پلن «${plan.label_fa}» ذخیره شد`);
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در ذخیره پلن");
    }
  }

  async function handleToggleSetting(item: AdminSetting) {
    const enabled = Boolean(item.value.enabled);
    try {
      await adminApi.updateSetting(item.key, { ...item.value, enabled: !enabled });
      toast.success("تنظیم پلتفرم ذخیره شد");
      await refreshAll();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در ذخیره تنظیم");
    }
  }

  if (loading || !me) {
    return (
      <div className="container py-8">
        <PageSkeleton label="در حال بررسی دسترسی امنیتی..." />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      {/* هدر مستقل پنل امنیتی */}
      <header className="sticky top-0 z-30 border-b border-amber-500/25 bg-card/95 backdrop-blur">
        <div className="container flex min-h-16 flex-wrap items-center justify-between gap-3 py-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-amber-500/40 bg-amber-500/15 text-amber-400">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold sm:text-base">پنل امنیتی مدیریت سامانه</h1>
              <p className="text-[11px] text-muted-foreground">
                واردشده به‌عنوان <bdi dir="ltr">@{me.username}</bdi> ·{" "}
                {isSuper ? "سوپرادمین (اختیار کامل)" : "ادمین پشتیبانی"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Badge
              variant="outline"
              className={
                isSuper
                  ? "gap-1 border-amber-500/50 bg-amber-500/15 text-amber-300"
                  : "gap-1 border-sky-500/40 bg-sky-500/10 text-sky-300"
              }
            >
              {isSuper ? <Crown className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}
              {isSuper ? "Super Admin" : "Admin"}
            </Badge>
            <Button variant="outline" size="sm" onClick={refreshAll} className="gap-1.5">
              <RefreshCw className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">بروزرسانی</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={handleAdminLogout}
              className="gap-1.5 text-muted-foreground hover:text-destructive"
            >
              <LogOut className="h-4 w-4" />
              خروج
            </Button>
          </div>
        </div>
      </header>

      <main className="container py-6">
        <Tabs defaultValue="overview" dir="rtl" className="space-y-4">
          <TabsList className="flex w-full flex-wrap justify-start gap-1 sm:w-fit">
            <TabsTrigger value="overview" className="gap-1.5">
              <Activity className="h-3.5 w-3.5" />
              نمای کلی
            </TabsTrigger>
            <TabsTrigger value="users" className="gap-1.5">
              <Users className="h-3.5 w-3.5" />
              کاربران و پشتیبانی
            </TabsTrigger>
            <TabsTrigger value="plans" className="gap-1.5">
              <Wallet className="h-3.5 w-3.5" />
              قیمت و پلن‌ها
            </TabsTrigger>
            <TabsTrigger value="settings" className="gap-1.5">
              <Settings2 className="h-3.5 w-3.5" />
              تنظیمات سیستم
            </TabsTrigger>
            <TabsTrigger value="audit" className="gap-1.5">
              <ScrollText className="h-3.5 w-3.5" />
              لاگ امنیتی
            </TabsTrigger>
          </TabsList>

          {/* ۱. نمای کلی */}
          <TabsContent value="overview" className="space-y-4">
            {overview && (
              <>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                  {[
                    { label: "کل کاربران", val: overview.total_users, tone: "border-primary/30" },
                    { label: "معلمان", val: overview.teachers_count, tone: "border-emerald-500/30" },
                    { label: "دانش‌آموزان", val: overview.students_count, tone: "border-sky-500/30" },
                    { label: "ادمین / سوپرادمین", val: `${formatFaNumber(overview.admins_count)} / ${formatFaNumber(overview.super_admins_count)}`, tone: "border-amber-500/35" },
                    { label: "حساب مسدود", val: overview.suspended_count, tone: overview.suspended_count > 0 ? "border-rose-500/45 bg-rose-500/[0.06]" : "border-border" },
                    { label: "آزمون‌ها", val: overview.exams_count, tone: "border-border" },
                    { label: "کلاس‌ها", val: overview.classes_count, tone: "border-border" },
                    { label: "نتایج تصحیح", val: overview.graded_results_count, tone: "border-border" },
                    { label: "در صف بازبینی", val: overview.needs_review_count, tone: "border-amber-500/30" },
                  ].map((item) => (
                    <Card key={item.label} className={item.tone}>
                      <CardContent className="p-4">
                        <p className="text-xs text-muted-foreground">{item.label}</p>
                        <p className="mt-1.5 text-2xl font-extrabold">
                          {typeof item.val === "number" ? formatFaNumber(item.val) : item.val}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">توزیع معلمان روی پلن‌ها</CardTitle>
                  </CardHeader>
                  <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    {overview.plans_summary.map((p) => (
                      <div
                        key={p.id}
                        className="rounded-lg border bg-secondary/40 p-4"
                      >
                        <p className="text-sm font-bold">{p.label_fa}</p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          قیمت ماهانه:{" "}
                          {p.monthly_price_toman === 0
                            ? "رایگان"
                            : `${formatFaNumber(p.monthly_price_toman)} تومان`}
                        </p>
                        <p className="mt-2 text-lg font-extrabold text-primary">
                          {formatFaNumber(p.users_count)} معلم
                        </p>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              </>
            )}
          </TabsContent>

          {/* ۲. کاربران و پشتیبانی */}
          <TabsContent value="users" className="space-y-4">
            <Card>
              <CardContent className="flex flex-wrap items-center gap-3 p-3.5">
                <div className="relative w-full sm:max-w-xs">
                  <Search className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    className="ps-9"
                    placeholder="جست‌وجوی نام، @username یا کد..."
                    value={userSearch}
                    onChange={(e) => setUserSearch(e.target.value)}
                  />
                </div>
                <select
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  className="h-10 rounded-md border border-input bg-background px-3 text-sm"
                >
                  <option value="">همه نقش‌ها</option>
                  <option value="teacher">معلم</option>
                  <option value="student">دانش‌آموز</option>
                </select>
                <Button size="sm" variant="outline" onClick={refreshAll}>
                  اعمال فیلتر
                </Button>
              </CardContent>
            </Card>

            <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>کاربر</TableHead>
                    <TableHead>نقش / دسترسی</TableHead>
                    <TableHead>پلن</TableHead>
                    <TableHead>وضعیت</TableHead>
                    <TableHead>عملیات</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {users.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell>
                        <div className="space-y-0.5">
                          <p className="font-semibold">{u.full_name}</p>
                          <p className="text-xs text-muted-foreground">
                            <bdi dir="ltr">@{u.username}</bdi> · <bdi dir="ltr">{u.user_code}</bdi>
                          </p>
                        </div>
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1">
                          <Badge variant={u.role === "teacher" ? "default" : "secondary"}>
                            {u.role === "teacher" ? "معلم" : "دانش‌آموز"}
                          </Badge>
                          {u.admin_role === "super_admin" && (
                            <Badge variant="outline" className="border-amber-500/50 text-amber-300">
                              سوپرادمین
                            </Badge>
                          )}
                          {u.admin_role === "admin" && (
                            <Badge variant="outline" className="border-sky-500/40 text-sky-300">
                              ادمین
                            </Badge>
                          )}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline">{u.plan}</Badge>
                      </TableCell>
                      <TableCell>
                        {u.is_suspended ? (
                          <Badge variant="destructive">مسدود</Badge>
                        ) : (
                          <Badge variant="success">فعال</Badge>
                        )}
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap items-center gap-1">
                          {u.id !== me.id && u.admin_role !== "super_admin" && (
                            <Button
                              size="sm"
                              variant="outline"
                              className="h-7 gap-1 px-2 text-xs"
                              onClick={() => {
                                setImpTarget(u);
                                setImpReason("بررسی و رفع مشکل حساب کاربر");
                              }}
                            >
                              <LogIn className="h-3 w-3" />
                              پشتیبانی
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 px-2 text-xs"
                            title="بستن نشست‌های فعال"
                            onClick={() => handleRevokeSessions(u)}
                          >
                            خروج اجباری
                          </Button>
                          {u.id !== me.id && u.admin_role !== "super_admin" && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="h-7 gap-1 px-2 text-xs text-destructive"
                              onClick={() => handleToggleSuspend(u)}
                            >
                              <Ban className="h-3 w-3" />
                              {u.is_suspended ? "رفع مسدودی" : "مسدود"}
                            </Button>
                          )}
                          {isSuper && (
                            <>
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-7 gap-1 px-2 text-xs"
                                onClick={() => {
                                  setPlanTarget(u);
                                  setPlanChoice(u.plan || "pro");
                                  setPlanDays("30");
                                }}
                              >
                                <Wallet className="h-3 w-3" />
                                پلن
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                className="h-7 gap-1 px-2 text-xs"
                                onClick={() => {
                                  setPwdTarget(u);
                                  setNewPwd("");
                                }}
                              >
                                <KeyRound className="h-3 w-3" />
                                رمز
                              </Button>
                              {u.id !== me.id && (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  className="h-7 gap-1 px-2 text-xs text-amber-400"
                                  onClick={() =>
                                    handleChangeAdminRole(
                                      u,
                                      u.admin_role === "admin" ? null : "admin"
                                    )
                                  }
                                >
                                  <Shield className="h-3 w-3" />
                                  {u.admin_role === "admin" ? "لغو ادمین" : "ادمین کردن"}
                                </Button>
                              )}
                            </>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </TabsContent>

          {/* ۳. قیمت و پلن‌ها */}
          <TabsContent value="plans" className="space-y-4">
            {!isSuper && (
              <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-200">
                فقط <strong>سوپرادمین</strong> می‌تواند قیمت‌ها و محدودیت‌های اشتراک را ویرایش کند (حالت فقط‌خواندنی).
              </div>
            )}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              {plans.map((plan, idx) => (
                <Card key={plan.id}>
                  <CardHeader className="pb-3">
                    <CardTitle className="flex items-center justify-between text-base">
                      <span>{plan.label_fa}</span>
                      <Badge variant="outline" dir="ltr">
                        {plan.id}
                      </Badge>
                    </CardTitle>
                    <CardDescription className="text-xs">{plan.subtitle_fa}</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <div className="space-y-1">
                      <Label className="text-xs">قیمت ماهانه (تومان)</Label>
                      <Input
                        type="number"
                        dir="ltr"
                        disabled={!isSuper}
                        value={plan.monthly_price_toman}
                        onChange={(e) => {
                          const next = [...plans];
                          next[idx] = { ...plan, monthly_price_toman: Number(e.target.value) };
                          setPlans(next);
                        }}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label className="text-xs">قیمت سالانه / معادل ماهانه (تومان)</Label>
                      <Input
                        type="number"
                        dir="ltr"
                        disabled={!isSuper}
                        value={plan.yearly_price_toman}
                        onChange={(e) => {
                          const next = [...plans];
                          next[idx] = { ...plan, yearly_price_toman: Number(e.target.value) };
                          setPlans(next);
                        }}
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div className="space-y-1">
                        <Label className="text-[11px]">سقف کلاس (خالی=نامحدود)</Label>
                        <Input
                          type="number"
                          dir="ltr"
                          disabled={!isSuper}
                          value={plan.max_classes ?? ""}
                          onChange={(e) => {
                            const next = [...plans];
                            next[idx] = {
                              ...plan,
                              max_classes: e.target.value === "" ? null : Number(e.target.value),
                            };
                            setPlans(next);
                          }}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-[11px]">سقف دانش‌آموز</Label>
                        <Input
                          type="number"
                          dir="ltr"
                          disabled={!isSuper}
                          value={plan.max_students ?? ""}
                          onChange={(e) => {
                            const next = [...plans];
                            next[idx] = {
                              ...plan,
                              max_students: e.target.value === "" ? null : Number(e.target.value),
                            };
                            setPlans(next);
                          }}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-[11px]">سقف آزمون فعال</Label>
                        <Input
                          type="number"
                          dir="ltr"
                          disabled={!isSuper}
                          value={plan.max_active_exams ?? ""}
                          onChange={(e) => {
                            const next = [...plans];
                            next[idx] = {
                              ...plan,
                              max_active_exams: e.target.value === "" ? null : Number(e.target.value),
                            };
                            setPlans(next);
                          }}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label className="text-[11px]">سهمیه AI ماهانه</Label>
                        <Input
                          type="number"
                          dir="ltr"
                          disabled={!isSuper}
                          value={plan.monthly_ai_questions ?? ""}
                          onChange={(e) => {
                            const next = [...plans];
                            next[idx] = {
                              ...plan,
                              monthly_ai_questions:
                                e.target.value === "" ? null : Number(e.target.value),
                            };
                            setPlans(next);
                          }}
                        />
                      </div>
                    </div>
                    {isSuper && (
                      <Button className="w-full" size="sm" onClick={() => handleSavePlan(plan)}>
                        ذخیره تغییرات پلن
                      </Button>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          </TabsContent>

          {/* ۴. تنظیمات سیستم */}
          <TabsContent value="settings" className="space-y-3">
            {!isSuper && (
              <div className="rounded-lg border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-200">
                فقط <strong>سوپرادمین</strong> می‌تواند تنظیمات کلی سیستم را تغییر دهد.
              </div>
            )}
            {settingsList.map((item) => {
              const enabled = Boolean(item.value.enabled);
              return (
                <Card key={item.key}>
                  <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                    <div>
                      <p className="font-mono text-sm font-semibold" dir="ltr">
                        {item.key}
                      </p>
                      <p className="mt-0.5 text-xs text-muted-foreground">{item.description}</p>
                    </div>
                    <Button
                      size="sm"
                      variant={enabled ? "default" : "outline"}
                      disabled={!isSuper}
                      onClick={() => handleToggleSetting(item)}
                    >
                      {enabled ? "فعال" : "غیرفعال"}
                    </Button>
                  </CardContent>
                </Card>
              );
            })}
          </TabsContent>

          {/* ۵. لاگ امنیتی */}
          <TabsContent value="audit" className="space-y-3">
            <div className="flex max-w-sm gap-2">
              <Input
                placeholder="فیلتر بر اساس action (مثلاً plan یا impersonate)"
                value={actionFilter}
                onChange={(e) => setActionFilter(e.target.value)}
              />
              <Button size="sm" variant="outline" onClick={refreshAll}>
                جست‌وجو
              </Button>
            </div>
            <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>زمان</TableHead>
                    <TableHead>انجام‌دهنده</TableHead>
                    <TableHead>عملیات</TableHead>
                    <TableHead>دلیل</TableHead>
                    <TableHead>IP</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {logs.map((log) => (
                    <TableRow key={log.id}>
                      <TableCell className="text-xs whitespace-nowrap">
                        {new Date(log.created_at).toLocaleString("fa-IR")}
                      </TableCell>
                      <TableCell className="text-xs">
                        <bdi dir="ltr">@{log.actor_username}</bdi>{" "}
                        <Badge variant="outline" className="ms-1 text-[10px]">
                          {log.actor_role}
                        </Badge>
                      </TableCell>
                      <TableCell className="font-mono text-xs" dir="ltr">
                        {log.action}
                      </TableCell>
                      <TableCell className="max-w-xs truncate text-xs text-muted-foreground">
                        {log.reason || "—"}
                      </TableCell>
                      <TableCell className="font-mono text-xs" dir="ltr">
                        {log.ip_address || "—"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </TabsContent>
        </Tabs>
      </main>

      {/* Dialog: Impersonate */}
      <Dialog open={Boolean(impTarget)} onOpenChange={(o) => !o && setImpTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>ورود پشتیبانی به حساب @{impTarget?.username}</DialogTitle>
            <DialogDescription>
              یک نشست موقت ۳۰ دقیقه‌ای ایجاد می‌شود و این ورود در لاگ امنیتی ثبت خواهد شد.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label>دلیل ورود پشتیبانی (الزامی)</Label>
            <Textarea value={impReason} onChange={(e) => setImpReason(e.target.value)} rows={3} />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setImpTarget(null)}>
              انصراف
            </Button>
            <Button onClick={handleImpersonateConfirm} disabled={impReason.trim().length < 3}>
              ورود به حساب کاربر
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Dialog: Plan override */}
      <Dialog open={Boolean(planTarget)} onOpenChange={(o) => !o && setPlanTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>تغییر پلن @{planTarget?.username}</DialogTitle>
            <DialogDescription>فقط سوپرادمین مجاز به تغییر مستقیم اشتراک کاربران است.</DialogDescription>
          </DialogHeader>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <Label>پلن</Label>
              <select
                value={planChoice}
                onChange={(e) => setPlanChoice(e.target.value)}
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="free">پایه (رایگان)</option>
                <option value="pro">حرفه‌ای (Pro)</option>
                <option value="school">مدرسه / آموزشگاه</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label>اعتبار (روز)</Label>
              <Input type="number" min={1} max={3650} value={planDays} onChange={(e) => setPlanDays(e.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPlanTarget(null)}>
              انصراف
            </Button>
            <Button onClick={handleSaveUserPlan}>ذخیره پلن</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Dialog: Reset Password */}
      <Dialog open={Boolean(pwdTarget)} onOpenChange={(o) => !o && setPwdTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>بازنشانی رمز عبور @{pwdTarget?.username}</DialogTitle>
            <DialogDescription>
              پس از ذخیره، تمام نشست‌های فعال این کاربر فوراً بسته می‌شوند.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="space-y-1">
              <Label>رمز عبور جدید (حداقل ۶ کاراکتر)</Label>
              <Input
                type="password"
                dir="ltr"
                value={newPwd}
                onChange={(e) => setNewPwd(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label>دلیل بازنشانی</Label>
              <Input value={pwdReason} onChange={(e) => setPwdReason(e.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setPwdTarget(null)}>
              انصراف
            </Button>
            <Button onClick={handleResetPasswordConfirm} disabled={newPwd.length < 6}>
              ثبت رمز جدید
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
