// * ==============================================================================
// *                              Login / Register Page
// * ==============================================================================

import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { GraduationCap, LogIn, ShieldCheck, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/contexts/AuthContext";
import { cn } from "@/lib/utils";
import type { UserRole } from "@/types/domain";

export function LoginPage() {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = (location.state as { from?: string } | null)?.from;

  const [loginIdentifier, setLoginIdentifier] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginBusy, setLoginBusy] = useState(false);

  const [role, setRole] = useState<UserRole>("student");
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [bio, setBio] = useState("");
  const [regBusy, setRegBusy] = useState(false);

  if (user) {
    if (redirectTarget) return <Navigate to={redirectTarget} replace />;
    return <Navigate to={user.role === "teacher" ? "/" : "/student"} replace />;
  }

  async function handleLogin(event: React.FormEvent) {
    event.preventDefault();
    if (!loginIdentifier.trim() || !loginPassword) return;
    setLoginBusy(true);
    try {
      const loggedIn = await login({
        identifier: loginIdentifier.trim(),
        password: loginPassword,
      });
      toast.success(`خوش آمدید، ${loggedIn.full_name}`);
      if (redirectTarget) {
        navigate(redirectTarget, { replace: true });
      } else {
        navigate(loggedIn.role === "teacher" ? "/" : "/student", { replace: true });
      }
    } catch (error) {
      toast.error(error instanceof ApiError ? error.detail : "خطا در ورود به حساب");
    } finally {
      setLoginBusy(false);
    }
  }

  async function handleRegister(event: React.FormEvent) {
    event.preventDefault();
    if (!username.trim() || !fullName.trim() || !password) return;
    setRegBusy(true);
    try {
      const created = await register({
        username: username.trim(),
        full_name: fullName.trim(),
        password,
        role,
        bio: bio.trim() || null,
      });
      toast.success(`حساب ساخته شد! کد یکتای شما: ${created.user_code}`);
      if (redirectTarget) {
        navigate(redirectTarget, { replace: true });
      } else {
        navigate(created.role === "teacher" ? "/" : "/student", { replace: true });
      }
    } catch (error) {
      toast.error(error instanceof ApiError ? error.detail : "خطا در ثبت‌نام");
    } finally {
      setRegBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-muted/30 p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center gap-2 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
            <GraduationCap className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">سامانه هوشمند تصحیح و برگزاری آزمون</h1>
          <p className="text-sm text-muted-foreground">
            با نقش معلم یا دانش‌آموز وارد شوید یا حساب کاربری جدید بسازید
          </p>
        </div>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-lg">
              <ShieldCheck className="h-5 w-5 text-primary" />
              ورود / ثبت‌نام
            </CardTitle>
            <CardDescription>
              برای دسترسی به آزمون‌های محافظت‌شده و تاریخچه دائمی وارد حساب خود شوید.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Tabs defaultValue="login" dir="rtl">
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="login">ورود</TabsTrigger>
                <TabsTrigger value="register">ثبت‌نام جدید</TabsTrigger>
              </TabsList>

              <TabsContent value="login" className="pt-4">
                <form onSubmit={handleLogin} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="login-identifier">نام کاربری (@username) یا کد یکتای ۸ رقمی</Label>
                    <Input
                      id="login-identifier"
                      dir="ltr"
                      autoComplete="username"
                      placeholder="@sara_mohammadi یا 48291034"
                      value={loginIdentifier}
                      onChange={(e) => setLoginIdentifier(e.target.value)}
                      required
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="login-password">رمز عبور</Label>
                    <Input
                      id="login-password"
                      type="password"
                      dir="ltr"
                      autoComplete="current-password"
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      required
                    />
                  </div>
                  <Button type="submit" className="w-full gap-2" disabled={loginBusy}>
                    <LogIn className="h-4 w-4" />
                    {loginBusy ? "در حال ورود..." : "ورود به سامانه"}
                  </Button>
                </form>
              </TabsContent>

              <TabsContent value="register" className="pt-4">
                <form onSubmit={handleRegister} className="space-y-4">
                  <div className="space-y-2">
                    <Label>نقش کاربری</Label>
                    <div className="grid grid-cols-2 gap-2" role="group" aria-label="انتخاب نقش کاربری">
                      <button
                        type="button"
                        aria-pressed={role === "student"}
                        onClick={() => setRole("student")}
                        className={cn(
                          "rounded-md border px-3 py-2.5 text-sm font-medium transition-colors",
                          role === "student"
                            ? "border-primary bg-primary/10 text-primary"
                            : "border-input hover:bg-accent"
                        )}
                      >
                        دانش‌آموز
                      </button>
                      <button
                        type="button"
                        aria-pressed={role === "teacher"}
                        onClick={() => setRole("teacher")}
                        className={cn(
                          "rounded-md border px-3 py-2.5 text-sm font-medium transition-colors",
                          role === "teacher"
                            ? "border-primary bg-primary/10 text-primary"
                            : "border-input hover:bg-accent"
                        )}
                      >
                        معلم
                      </button>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="reg-fullname">نام و نام خانوادگی (قابل تکرار است)</Label>
                    <Input
                      id="reg-fullname"
                      autoComplete="name"
                      placeholder="مثلاً سارا محمدی"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      required
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="reg-username">آیدی یکتا (@username)</Label>
                    <Input
                      id="reg-username"
                      dir="ltr"
                      autoComplete="username"
                      placeholder="sara_1405"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      required
                    />
                    <p className="text-xs text-muted-foreground">
                      فقط حروف انگلیسی، عدد و خط زیر (حداقل ۳ کاراکتر). پس از ثبت‌نام یک کد ۸ رقمی هم دریافت می‌کنید.
                    </p>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="reg-password">رمز عبور (حداقل ۴ کاراکتر)</Label>
                    <Input
                      id="reg-password"
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      minLength={4}
                      required
                    />
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="reg-bio">معرفی کوتاه (اختیاری)</Label>
                    <Textarea
                      id="reg-bio"
                      rows={2}
                      placeholder={
                        role === "teacher" ? "مثلاً دبیر ریاضی و فیزیک" : "مثلاً دانش‌آموز پایه نهم"
                      }
                      value={bio}
                      onChange={(e) => setBio(e.target.value)}
                    />
                  </div>

                  <Button type="submit" className="w-full gap-2" disabled={regBusy}>
                    <UserPlus className="h-4 w-4" />
                    {regBusy ? "در حال ساخت حساب..." : "ثبت‌نام و ورود"}
                  </Button>
                </form>
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
