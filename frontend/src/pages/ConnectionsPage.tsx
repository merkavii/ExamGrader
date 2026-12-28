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
  Inbox,
  Search,
  Send,
  UserCheck,
  UserPlus,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/contexts/AuthContext";
import {
  useConnections,
  useRequestConnection,
  useRespondConnection,
  useUserSearch,
} from "@/hooks/useConnections";
import { formatFaNumber } from "@/lib/formatNumber";

function InitialAvatar({ name, accent = false }: { name: string; accent?: boolean }) {
  const initial = name.trim().charAt(0) || "؟";
  return (
    <div
      className={
        accent
          ? "flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/15 text-sm font-bold text-primary"
          : "flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-secondary text-sm font-bold text-muted-foreground"
      }
    >
      {initial}
    </div>
  );
}

export function ConnectionsPage() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const [activeTab, setActiveTab] = useState<"accepted" | "incoming" | "outgoing">("accepted");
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
      setActiveTab("outgoing");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "ارسال درخواست ناموفق بود");
    }
  }

  function handleSmartSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;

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
    <div className="space-y-5">
      <PageHeader
        title={isStudent ? "معلمان و ارتباطات من" : "دانش‌آموزان و ارتباطات من"}
        description={
          isStudent
            ? "برای دیدن آزمون‌های یک معلم، نام، @آیدی یا کد ۸ رقمی او را جست‌وجو کنید (ارتباط دانش‌آموز با دانش‌آموز مجاز نیست)."
            : "دانش‌آموزان خود را با نام، @آیدی یا کد ۸ رقمی اضافه کنید تا به کلاس‌ها و آزمون‌ها دسترسی داشته باشند."
        }
      />

      {/* نوار فشرده شناسه یکتای کاربر */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card px-4 py-3">
        <div className="min-w-0">
          <p className="text-sm font-medium">
            شناسه یکتای شما ({isStudent ? "دانش‌آموز" : "معلم"})
          </p>
          <p className="text-xs text-muted-foreground">
            {isStudent
              ? "برای اتصال، این آیدی یا کد را به معلم خود بدهید."
              : "این آیدی یا کد را به دانش‌آموزان بدهید تا درخواست بفرستند."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 gap-1.5"
            onClick={() => copyValue(`@${user.username}`, "username")}
          >
            <code dir="ltr" className="text-xs font-semibold">
              @{user.username}
            </code>
            {copiedField === "username" ? (
              <Check className="h-3.5 w-3.5 text-primary" />
            ) : (
              <Copy className="h-3.5 w-3.5 text-muted-foreground" />
            )}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 gap-1.5"
            onClick={() => copyValue(user.user_code, "code")}
          >
            <span className="text-xs text-muted-foreground">کد:</span>
            <code dir="ltr" className="text-xs font-bold tracking-wider text-primary">
              {user.user_code}
            </code>
            {copiedField === "code" ? (
              <Check className="h-3.5 w-3.5 text-primary" />
            ) : (
              <Copy className="h-3.5 w-3.5 text-muted-foreground" />
            )}
          </Button>
        </div>
      </div>

      {/* افزودن ارتباط جدید */}
      <Card>
        <CardHeader className="pb-3 pt-4">
          <CardTitle className="flex items-center gap-2 text-sm font-semibold">
            <UserPlus className="h-4 w-4 text-primary" />
            {isStudent ? "افزودن معلم جدید" : "افزودن دانش‌آموز جدید"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 pb-4">
          <form onSubmit={handleSmartSubmit} className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                className="pr-9"
                placeholder={
                  isStudent
                    ? "نام، @username یا کد ۸ رقمی معلم..."
                    : "نام، @username یا کد ۸ رقمی دانش‌آموز..."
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

          {searching && <p className="text-xs text-muted-foreground">در حال جست‌وجو...</p>}

          {searchResults && searchResults.length > 0 && (
            <div className="grid gap-2 pt-1 sm:grid-cols-2">
              {searchResults.map((candidate) => {
                const linkStatus = connectionStatusByUserId.get(candidate.id);
                const alreadyLinked = Boolean(linkStatus);
                return (
                  <div
                    key={candidate.id}
                    className="flex items-center justify-between gap-3 rounded-lg border bg-secondary/40 px-3 py-2 text-sm"
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <InitialAvatar name={candidate.full_name} accent={!alreadyLinked} />
                      <div className="min-w-0">
                        <p className="truncate font-medium">{candidate.full_name}</p>
                        <p className="truncate text-xs text-muted-foreground" dir="ltr">
                          @{candidate.username} • {candidate.user_code}
                        </p>
                      </div>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant={alreadyLinked ? "secondary" : "default"}
                      className="h-8 shrink-0"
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
          )}

          {query.trim() && !searching && searchResults?.length === 0 && (
            <p className="text-xs text-muted-foreground">
              نتیجه‌ای پیدا نشد؛ اگر @username یا کد دقیق را می‌دانید، دکمه «ارسال درخواست» را بزنید.
            </p>
          )}
        </CardContent>
      </Card>

      {/* پنل واحد و فشرده ارتباطات و درخواست‌ها */}
      <Card>
        <Tabs
          value={activeTab}
          dir="rtl"
          onValueChange={(v) => setActiveTab(v as "accepted" | "incoming" | "outgoing")}
        >
          <CardHeader className="flex flex-col gap-3 border-b pb-3">
            <TabsList className="flex w-full flex-wrap justify-start gap-1 sm:w-fit">
              <TabsTrigger value="accepted" className="gap-1.5 text-xs sm:text-sm">
                <UserCheck className="h-3.5 w-3.5" />
                {isStudent ? "معلمان من" : "دانش‌آموزان متصل"}
                <span className="rounded-full bg-secondary px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground">
                  {formatFaNumber(accepted.length)}
                </span>
              </TabsTrigger>

              <TabsTrigger value="incoming" className="gap-1.5 text-xs sm:text-sm">
                <Inbox className="h-3.5 w-3.5" />
                دریافتی
                {incomingPending.length > 0 ? (
                  <span
                    className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-destructive px-1.5 text-[11px] font-bold leading-none text-destructive-foreground"
                    aria-label={`${formatFaNumber(incomingPending.length)} درخواست دریافتی جدید`}
                  >
                    {formatFaNumber(incomingPending.length)}
                  </span>
                ) : (
                  <span className="text-[11px] text-muted-foreground">
                    ({formatFaNumber(0)})
                  </span>
                )}
              </TabsTrigger>

              <TabsTrigger value="outgoing" className="gap-1.5 text-xs sm:text-sm">
                <Clock className="h-3.5 w-3.5" />
                ارسالی
                <span className="text-[11px] text-muted-foreground">
                  ({formatFaNumber(outgoingPending.length)})
                </span>
              </TabsTrigger>
            </TabsList>

            {accepted.length > 0 && activeTab === "accepted" && (
              <Button variant="ghost" size="sm" asChild className="h-8 w-fit gap-1.5 text-xs">
                <Link to={isStudent ? "/student/exams" : "/classes"}>
                  {isStudent ? "آزمون‌های من" : "مدیریت کلاس‌ها"}
                  <ArrowLeft className="h-3.5 w-3.5" />
                </Link>
              </Button>
            )}
          </CardHeader>

          <CardContent className="pt-4">
            {isLoading && <LoadingState label="در حال بارگذاری ارتباطات..." />}
            {isError && <ErrorState error={error} />}

            {!isLoading && !isError && (
              <>
                {/* تب ۱: افراد متصل‌شده */}
                <TabsContent value="accepted" className="mt-0">
                  {accepted.length === 0 ? (
                    <div className="py-6 text-center text-sm text-muted-foreground">
                      {isStudent
                        ? "هنوز معلمی متصل نیست. از کادر بالا درخواست بفرستید یا تب «دریافتی» را بررسی کنید."
                        : "هنوز دانش‌آموزی متصل نیست. از کادر بالا درخواست بفرستید یا تب «دریافتی» را بررسی کنید."}
                    </div>
                  ) : (
                    <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                      {accepted.map((conn) => (
                        <div
                          key={conn.id}
                          className="flex items-start justify-between gap-2 rounded-lg border bg-secondary/30 p-3"
                        >
                          <div className="flex min-w-0 items-center gap-2.5">
                            <InitialAvatar name={conn.peer.full_name} accent />
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold">{conn.peer.full_name}</p>
                              <p className="truncate text-xs text-muted-foreground" dir="ltr">
                                @{conn.peer.username} • {conn.peer.user_code}
                              </p>
                              {conn.peer.bio && (
                                <p className="mt-1 line-clamp-1 text-xs text-muted-foreground">
                                  {conn.peer.bio}
                                </p>
                              )}
                            </div>
                          </div>
                          <Badge variant="success" className="shrink-0 text-[10px]">
                            متصل
                          </Badge>
                        </div>
                      ))}
                    </div>
                  )}
                </TabsContent>

                {/* تب ۲: درخواست‌های دریافتی */}
                <TabsContent value="incoming" className="mt-0 space-y-2">
                  {incomingPending.length === 0 ? (
                    <div className="py-6 text-center text-sm text-muted-foreground">
                      درخواست دریافتی جدیدی ندارید.
                    </div>
                  ) : (
                    incomingPending.map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2.5"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <div className="relative">
                            <InitialAvatar name={item.peer.full_name} />
                            <span
                              className="absolute -left-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-destructive ring-2 ring-card"
                              aria-hidden="true"
                            />
                          </div>
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium">{item.peer.full_name}</p>
                            <p className="truncate text-xs text-muted-foreground" dir="ltr">
                              @{item.peer.username} • {item.peer.user_code}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-1.5">
                          <Button
                            size="sm"
                            className="h-8 gap-1"
                            onClick={() => handleRespond(item.id, true)}
                            disabled={respondConnection.isPending}
                          >
                            <Check className="h-3.5 w-3.5" />
                            تأیید
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-8 gap-1 text-muted-foreground hover:border-destructive/50 hover:text-destructive"
                            onClick={() => handleRespond(item.id, false)}
                            disabled={respondConnection.isPending}
                          >
                            <X className="h-3.5 w-3.5" />
                            رد
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                </TabsContent>

                {/* تب ۳: درخواست‌های ارسالی */}
                <TabsContent value="outgoing" className="mt-0 space-y-2">
                  {outgoingPending.length === 0 ? (
                    <div className="py-6 text-center text-sm text-muted-foreground">
                      درخواست ارسالی در انتظاری وجود ندارد.
                    </div>
                  ) : (
                    outgoingPending.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between gap-3 rounded-lg border px-3 py-2.5"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <InitialAvatar name={item.peer.full_name} />
                          <div className="min-w-0">
                            <p className="truncate text-sm font-medium">{item.peer.full_name}</p>
                            <p className="truncate text-xs text-muted-foreground" dir="ltr">
                              @{item.peer.username} • {item.peer.user_code}
                            </p>
                          </div>
                        </div>
                        <Badge variant="outline" className="shrink-0 text-[11px]">
                          منتظر تأیید
                        </Badge>
                      </div>
                    ))
                  )}
                </TabsContent>
              </>
            )}
          </CardContent>
        </Tabs>
      </Card>
    </div>
  );
}
