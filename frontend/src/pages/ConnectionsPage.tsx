// * ==============================================================================
// *                              Connections Page
// * ==============================================================================

import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  Clock,
  Copy,
  Link2,
  Search,
  Send,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/contexts/AuthContext";
import {
  useConnections,
  useRequestConnection,
  useRespondConnection,
  useUserSearch,
} from "@/hooks/useConnections";

export function ConnectionsPage() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [copiedField, setCopiedField] = useState<"username" | "code" | null>(null);

  const { data: connections, isLoading, isError, error } = useConnections(Boolean(user));
  const isStudent = user?.role === "student";
  const targetRole = isStudent ? "teacher" : "student";
  const { data: searchResults, isFetching: searching } = useUserSearch(
    query,
    targetRole,
    Boolean(user)
  );
  const requestConnection = useRequestConnection();
  const respondConnection = useRespondConnection();

  if (!user) return null;

  async function copyValue(value: string, field: "username" | "code") {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedField(field);
      toast.success("کپی شد");
      setTimeout(() => setCopiedField(null), 1500);
    } catch {
      toast.error("کپی خودکار پشتیبانی نشد");
    }
  }

  async function sendRequest(targetIdentifier: string) {
    const cleaned = targetIdentifier.trim();
    if (!cleaned) return;
    try {
      await requestConnection.mutateAsync(cleaned);
      toast.success("درخواست ارتباط ارسال شد و منتظر تأیید است");
      setQuery("");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "ارسال درخواست ناموفق بود");
    }
  }

  function handleSmartSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;

    // ? اگر دقیقاً یک نتیجه در جست‌وجو بود و هنوز متصل نشده، مستقیماً به همان درخواست می‌فرستیم
    const exactMatch =
      searchResults?.find(
        (u) =>
          u.username.toLowerCase() === trimmed.replace(/^@/, "").toLowerCase() ||
          u.user_code === trimmed
      ) ?? (searchResults?.length === 1 ? searchResults[0] : undefined);

    if (exactMatch) {
      const existingStatus = connectionStatusByUserId.get(exactMatch.id);
      if (existingStatus === "accepted") {
        toast.info(`شما از قبل با ${exactMatch.full_name} متصل هستید.`);
        return;
      }
      if (existingStatus === "pending") {
        toast.info(`درخواست با ${exactMatch.full_name} از قبل در انتظار تأیید است.`);
        return;
      }
      sendRequest(`@${exactMatch.username}`);
      return;
    }

    sendRequest(trimmed);
  }

  async function handleRespond(connectionId: string, accept: boolean) {
    try {
      await respondConnection.mutateAsync({ connectionId, accept });
      toast.success(accept ? "ارتباط با موفقیت برقرار شد" : "درخواست رد شد");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در ثبت پاسخ");
    }
  }

  const incomingPending = (connections ?? []).filter(
    (c) => c.status === "pending" && c.requester_id !== user.id
  );
  const outgoingPending = (connections ?? []).filter(
    (c) => c.status === "pending" && c.requester_id === user.id
  );
  const accepted = (connections ?? []).filter((c) => c.status === "accepted");
  const connectionStatusByUserId = new Map(
    (connections ?? []).map((c) => [c.peer.id, c.status])
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title={isStudent ? "معلمان و ارتباطات من" : "دانش‌آموزان و ارتباطات من"}
        description={
          isStudent
            ? "برای دیدن آزمون‌های یک معلم، نام، @آیدی یا کد ۸ رقمی او را جست‌وجو کنید و درخواست بفرستید (ارتباط دانش‌آموز با دانش‌آموز مجاز نیست)."
            : "دانش‌آموزان خود را با نام، @آیدی یا کد ۸ رقمی اضافه کنید تا بتوانید آن‌ها را به کلاس‌ها و آزمون‌ها متصل کنید."
        }
      />

      {/* نوار شناسه یکتای خود کاربر برای اشتراک‌گذاری */}
      <Card className="bg-muted/30">
        <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
          <div className="space-y-0.5">
            <p className="text-sm font-semibold">
              شناسه یکتای شما ({isStudent ? "دانش‌آموز" : "معلم"})
            </p>
            <p className="text-xs text-muted-foreground">
              {isStudent
                ? "این آیدی یا کد ۸ رقمی را به معلم خود بدهید تا برایتان درخواست بفرستد."
                : "این آیدی یا کد ۸ رقمی را به دانش‌آموزانتان بدهید تا شما را پیدا کنند."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => copyValue(`@${user.username}`, "username")}
            >
              <code dir="ltr" className="font-semibold">
                @{user.username}
              </code>
              {copiedField === "username" ? (
                <Check className="h-3.5 w-3.5 text-emerald-600" />
              ) : (
                <Copy className="h-3.5 w-3.5 text-muted-foreground" />
              )}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => copyValue(user.user_code, "code")}
            >
              <span className="text-xs text-muted-foreground">کد:</span>
              <code dir="ltr" className="font-bold tracking-wider text-primary">
                {user.user_code}
              </code>
              {copiedField === "code" ? (
                <Check className="h-3.5 w-3.5 text-emerald-600" />
              ) : (
                <Copy className="h-3.5 w-3.5 text-muted-foreground" />
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* بخش واحد: جست‌وجو + ارسال درخواست با یک باکس */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <UserPlus className="h-5 w-5 text-primary" />
            {isStudent ? "افزودن معلم جدید" : "افزودن دانش‌آموز جدید"}
          </CardTitle>
          <CardDescription>
            {isStudent
              ? "نام معلم، @username (مثلاً @alireza) یا کد ۸ رقمی او را در کادر زیر بنویسید:"
              : "نام دانش‌آموز، @username (مثلاً @merkavi) یا کد ۸ رقمی او را در کادر زیر بنویسید:"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleSmartSubmit} className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                className="pr-9"
                placeholder={
                  isStudent
                    ? "جست‌وجو یا وارد کردن @username / کد ۸ رقمی معلم..."
                    : "جست‌وجو یا وارد کردن @username / کد ۸ رقمی دانش‌آموز..."
                }
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <Button
              type="submit"
              className="shrink-0 gap-1.5"
              disabled={requestConnection.isPending || !query.trim()}
            >
              <Send className="h-4 w-4" />
              {requestConnection.isPending ? "در حال ارسال..." : "ارسال درخواست"}
            </Button>
          </form>

          {!query.trim() && (
            <div className="rounded-md border border-dashed p-3 text-xs text-muted-foreground">
              راهنما: با تایپ بخشی از نام یا کد، لیست کاربران پیشنهادی همین‌جا نمایش داده می‌شود و می‌توانید با یک کلیک روی «افزودن» درخواست بفرستید.
            </div>
          )}

          {searching && <p className="text-xs text-muted-foreground">در حال جست‌وجو...</p>}

          {searchResults && searchResults.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-muted-foreground">نتایج پیدا‌شده:</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {searchResults.map((candidate) => {
                  const linkStatus = connectionStatusByUserId.get(candidate.id);
                  const alreadyLinked = Boolean(linkStatus);
                  return (
                    <div
                      key={candidate.id}
                      className="flex items-center justify-between gap-3 rounded-md border p-3 text-sm"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium">{candidate.full_name}</p>
                        <p className="text-xs text-muted-foreground" dir="ltr">
                          @{candidate.username} • {candidate.user_code}
                        </p>
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        variant={alreadyLinked ? "secondary" : "default"}
                        disabled={alreadyLinked || requestConnection.isPending}
                        onClick={() => sendRequest(`@${candidate.username}`)}
                      >
                        {linkStatus === "accepted"
                          ? "متصل"
                          : linkStatus === "pending"
                            ? "در انتظار"
                            : "افزودن"}
                      </Button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {query.trim() && !searching && searchResults?.length === 0 && (
            <p className="text-xs text-muted-foreground">
              کاربر با این نام در سیستم جست‌وجو پیدا نشد؛ اگر @username یا کد دقیق را می‌دانید، دکمه «ارسال درخواست» را بزنید.
            </p>
          )}
        </CardContent>
      </Card>

      {/* درخواست‌های در انتظار (تأیید و پیگیری) */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className={incomingPending.length > 0 ? "border-primary/50" : undefined}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Link2 className="h-5 w-5 text-primary" />
              درخواست‌های دریافتی ({incomingPending.length})
            </CardTitle>
            <CardDescription>
              افرادی که می‌خواهند با شما متصل شوند — برای برقراری ارتباط تأیید کنید.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {isLoading && <LoadingState label="در حال بررسی درخواست‌ها..." />}
            {isError && <ErrorState error={error} />}
            {!isLoading && incomingPending.length === 0 && (
              <EmptyState title="درخواست دریافتی جدیدی ندارید" />
            )}
            {incomingPending.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-card p-3"
              >
                <div>
                  <p className="font-medium">{item.peer.full_name}</p>
                  <p className="text-xs text-muted-foreground" dir="ltr">
                    @{item.peer.username} • {item.peer.user_code}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    onClick={() => handleRespond(item.id, true)}
                    disabled={respondConnection.isPending}
                    className="gap-1"
                  >
                    <Check className="h-3.5 w-3.5" />
                    تأیید ارتباط
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleRespond(item.id, false)}
                    disabled={respondConnection.isPending}
                    className="gap-1"
                  >
                    <X className="h-3.5 w-3.5" />
                    رد
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Clock className="h-5 w-5 text-muted-foreground" />
              درخواست‌های ارسالی من ({outgoingPending.length})
            </CardTitle>
            <CardDescription>
              تا زمانی که طرف مقابل این درخواست را تأیید نکند، ارتباط برقرار نمی‌شود.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {isLoading && <LoadingState label="در حال بارگذاری..." />}
            {!isLoading && outgoingPending.length === 0 && (
              <EmptyState title="درخواست ارسالی در انتظاری وجود ندارد" />
            )}
            {outgoingPending.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between rounded-md border p-3"
              >
                <div>
                  <p className="font-medium">{item.peer.full_name}</p>
                  <p className="text-xs text-muted-foreground" dir="ltr">
                    @{item.peer.username} • {item.peer.user_code}
                  </p>
                </div>
                <Badge variant="outline">منتظر تأیید</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* لیست ارتباط‌های برقرارشده */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <UserCheck className="h-5 w-5 text-emerald-600" />
              {isStudent
                ? `معلمان متصل‌شده من (${accepted.length})`
                : `دانش‌آموزان متصل‌شده به من (${accepted.length})`}
            </CardTitle>
            <CardDescription>
              {isStudent
                ? "اکنون می‌توانید در آزمون‌های این معلمان شرکت کنید."
                : "این دانش‌آموزان می‌توانند در آزمون‌های شما شرکت کنند و در کلاس‌هایتان عضو شوند."}
            </CardDescription>
          </div>
          {accepted.length > 0 && (
            <Button variant="outline" size="sm" asChild className="gap-1.5">
              <Link to={isStudent ? "/student/exams" : "/classes"}>
                {isStudent ? "مشاهده آزمون‌های من" : "مدیریت کلاس‌ها و افزودن دانش‌آموز"}
                <ArrowLeft className="h-3.5 w-3.5" />
              </Link>
            </Button>
          )}
        </CardHeader>
        <CardContent>
          {accepted.length === 0 ? (
            <EmptyState
              title={
                isStudent
                  ? "هنوز معلمی به حساب شما متصل نیست"
                  : "هنوز دانش‌آموزی به حساب شما متصل نیست"
              }
              description="از کادر بالا درخواست ارسال کنید یا درخواست‌های دریافتی را تأیید کنید."
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {accepted.map((conn) => (
                <div key={conn.id} className="rounded-lg border p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold">{conn.peer.full_name}</p>
                    <Badge variant="success">متصل</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground" dir="ltr">
                    @{conn.peer.username} • {conn.peer.user_code}
                  </p>
                  {conn.peer.bio && (
                    <p className="mt-2 text-xs text-muted-foreground">{conn.peer.bio}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
