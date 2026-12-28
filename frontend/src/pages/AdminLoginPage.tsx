// * ==============================================================================
// *                           AdminLoginPage
// * ==============================================================================

import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Lock, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { adminApi, setStoredAdminToken } from "@/api/admin";
import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function AdminLoginPage() {
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await adminApi.login(identifier.trim(), password);
      setStoredAdminToken(res.access_token);
      toast.success(
        `ورود موفق به پنل ${res.admin_role === "super_admin" ? "سوپرادمین" : "ادمین"}`
      );
      navigate("/admin", { replace: true });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "ورود ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-4">
      <div className="w-full max-w-md space-y-5">
        <div className="flex flex-col items-center gap-2 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-amber-500/40 bg-amber-500/15 text-amber-400 shadow-sm">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold tracking-tight">پنل امنیتی مدیریت سامانه</h1>
          <p className="text-xs text-muted-foreground">
            دسترسی فقط برای حساب‌های دارای مجوز ادمین / سوپرادمین — تمام عملیات ثبت و ممیزی می‌شوند.
          </p>
        </div>

        <Card className="border-amber-500/30">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <Lock className="h-4 w-4 text-amber-400" />
              احراز هویت مستقل مدیران
            </CardTitle>
            <CardDescription className="text-xs">
              این نشست از نشست عادی کاربران کاملاً مجزا است و پس از ۸ ساعت منقضی می‌شود.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="admin-id">نام کاربری (@username) یا کد</Label>
                <Input
                  id="admin-id"
                  dir="ltr"
                  autoComplete="username"
                  placeholder="@alireza"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="admin-pwd">رمز عبور</Label>
                <Input
                  id="admin-pwd"
                  type="password"
                  dir="ltr"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
              <Button type="submit" className="w-full" disabled={busy}>
                {busy ? "در حال بررسی مجوز..." : "ورود امن به پنل مدیریت"}
              </Button>
            </form>
          </CardContent>
        </Card>

        <div className="text-center">
          <Button variant="ghost" size="sm" asChild className="text-xs text-muted-foreground">
            <Link to="/login">
              <ArrowRight className="h-3.5 w-3.5" />
              بازگشت به صفحه ورود کاربران
            </Link>
          </Button>
        </div>
      </div>
    </main>
  );
}
