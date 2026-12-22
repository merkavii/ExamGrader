// * ==============================================================================
// *                              Connections Page
// * ==============================================================================

import { useState } from "react";
import { Check, Link2, Search, UserPlus, X } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/contexts/AuthContext";
import {
  useConnections,
  useRequestConnection,
  useRespondConnection,
  useUserSearch,
} from "@/hooks/useConnections";

export function ConnectionsPage() {
  const { user } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const { data: connections, isLoading, isError, error } = useConnections(Boolean(user));
  const targetSearchRole = user?.role === "student" ? "teacher" : "student";
  const { data: searchResults, isFetching: searching } = useUserSearch(
    searchQuery,
    targetSearchRole,
    Boolean(user)
  );
  const requestConnection = useRequestConnection();
  const respondConnection = useRespondConnection();

  if (!user) return null;

  async function sendRequest(targetIdentifier: string) {
    if (!targetIdentifier.trim()) return;
    try {
      await requestConnection.mutateAsync(targetIdentifier.trim());
      toast.success("درخواست ارتباط ارسال شد");
      setIdentifier("");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "ارسال درخواست ناموفق بود");
    }
  }

  async function handleRespond(connectionId: string, accept: boolean) {
    try {
      await respondConnection.mutateAsync({ connectionId, accept });
      toast.success(accept ? "ارتباط تأیید شد" : "درخواست رد شد");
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
        title={user.role === "student" ? "معلمان و ارتباطات من" : "ارتباط با دانش‌آموزان"}
        description={
          user.role === "student"
            ? "برای شرکت در آزمون‌های یک معلم، ابتدا باید با @username یا کد ۸ رقمی او ارتباط برقرار کنید (دانش‌آموز با دانش‌آموز مجاز نیست)."
            : "دانش‌آموزان متصل‌شده به شما می‌توانند آزمون‌هایتان را ببینند و در کلاس‌های شما عضو شوند."
        }
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <UserPlus className="h-5 w-5 text-primary" />
              ارسال درخواست ارتباط با @username یا کد
            </CardTitle>
            <CardDescription>
              آیدی یا کد ۸ رقمی خودتان:{" "}
              <code dir="ltr" className="font-semibold text-foreground">
                @{user.username}
              </code>{" "}
              |{" "}
              <code dir="ltr" className="font-semibold text-primary">
                {user.user_code}
              </code>
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendRequest(identifier);
              }}
              className="flex gap-2"
            >
              <Input
                dir="ltr"
                placeholder={
                  user.role === "student"
                    ? "@teacher_username یا کد ۸ رقمی معلم"
                    : "@student_username یا کد ۸ رقمی دانش‌آموز"
                }
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
              />
              <Button type="submit" disabled={requestConnection.isPending || !identifier.trim()}>
                ارسال
              </Button>
            </form>

            <div className="space-y-2 border-t pt-4">
              <Label htmlFor="user-search-input" className="flex items-center gap-1.5">
                <Search className="h-4 w-4 text-muted-foreground" />
                {user.role === "student"
                  ? "جست‌وجوی معلم (نام، @username یا کد)"
                  : "جست‌وجوی دانش‌آموز (نام، @username یا کد)"}
              </Label>
              <Input
                id="user-search-input"
                placeholder="حداقل یک حرف یا کد وارد کنید..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
              {searching && (
                <p className="text-xs text-muted-foreground">در حال جست‌وجو...</p>
              )}
              {searchResults && searchResults.length > 0 && (
                <div className="max-h-56 space-y-2 overflow-y-auto pt-1">
                  {searchResults.map((candidate) => {
                    const linkStatus = connectionStatusByUserId.get(candidate.id);
                    const alreadyLinked = Boolean(linkStatus);
                    return (
                      <div
                        key={candidate.id}
                        className="flex items-center justify-between rounded-md border p-2.5 text-sm"
                      >
                        <div>
                          <p className="font-medium">{candidate.full_name}</p>
                          <p className="text-xs text-muted-foreground" dir="ltr">
                            @{candidate.username} • {candidate.user_code}
                          </p>
                        </div>
                        <Button
                          size="sm"
                          variant={alreadyLinked ? "secondary" : "outline"}
                          disabled={alreadyLinked || requestConnection.isPending}
                          onClick={() => sendRequest(`@${candidate.username}`)}
                        >
                          {linkStatus === "accepted"
                            ? "متصل"
                            : linkStatus === "pending"
                              ? "در انتظار تأیید"
                              : "افزودن"}
                        </Button>
                      </div>
                    );
                  })}
                </div>
              )}
              {searchQuery.trim() && !searching && searchResults?.length === 0 && (
                <p className="text-xs text-muted-foreground">کاربری یافت نشد.</p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Link2 className="h-5 w-5 text-primary" />
              درخواست‌های در انتظار ({incomingPending.length + outgoingPending.length})
            </CardTitle>
            <CardDescription>
              درخواست‌های دریافتی را تأیید یا رد کنید.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoading && <LoadingState label="در حال دریافت درخواست‌ها..." />}
            {isError && <ErrorState error={error} />}

            {!isLoading && incomingPending.length === 0 && outgoingPending.length === 0 && (
              <EmptyState title="درخواست در انتظاری وجود ندارد." />
            )}

            {incomingPending.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-muted-foreground">درخواست‌های دریافتی</p>
                {incomingPending.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-2 rounded-md border p-3"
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
                        تأیید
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
              </div>
            )}

            {outgoingPending.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-muted-foreground">درخواست‌های ارسالی</p>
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
                    <Badge variant="outline">در انتظار تأیید</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {user.role === "student"
              ? `معلمان تأییدشده من (${accepted.length})`
              : `دانش‌آموزان متصل‌شده به من (${accepted.length})`}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {accepted.length === 0 ? (
            <EmptyState
              title={
                user.role === "student"
                  ? "هنوز با هیچ معلمی ارتباط برقرار نکرده‌اید."
                  : "هنوز دانش‌آموزی به حساب شما متصل نشده است."
              }
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {accepted.map((conn) => (
                <div key={conn.id} className="rounded-lg border p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold">{conn.peer.full_name}</p>
                    <Badge variant="secondary">
                      {conn.peer.role === "teacher" ? "معلم" : "دانش‌آموز"}
                    </Badge>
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
