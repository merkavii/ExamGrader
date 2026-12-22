// * ==============================================================================
// *                              Profile Page
// * ==============================================================================

import { useEffect, useState } from "react";
import { Check, Copy, Save, UserCircle } from "lucide-react";
import { toast } from "sonner";
import { authApi } from "@/api/auth";
import { ApiError } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/contexts/AuthContext";

export function ProfilePage() {
  const { user, setUserProfile } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [bio, setBio] = useState(user?.bio ?? "");
  const [saving, setSaving] = useState(false);
  const [copiedField, setCopiedField] = useState<"username" | "code" | null>(null);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setBio(user.bio ?? "");
    }
  }, [user]);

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

  async function handleSave(event: React.FormEvent) {
    event.preventDefault();
    if (!fullName.trim()) return;
    setSaving(true);
    try {
      const updated = await authApi.updateProfile({
        full_name: fullName.trim(),
        bio: bio.trim() || null,
      });
      setUserProfile(updated);
      toast.success("پروفایل با موفقیت به‌روزرسانی شد");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.detail : "خطا در ذخیره پروفایل");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="پروفایل کاربری"
        description="مشخصات حساب، آیدی یکتا و کد شناسایی شما برای برقراری ارتباط"
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-base">
                <UserCircle className="h-5 w-5 text-primary" />
                شناسه یکتای شما
              </CardTitle>
              <Badge variant={user.role === "teacher" ? "default" : "secondary"}>
                {user.role === "teacher" ? "معلم" : "دانش‌آموز"}
              </Badge>
            </div>
            <CardDescription>
              معلم‌ها و دانش‌آموزان می‌توانند با یکی از این دو شناسه برای شما درخواست ارتباط بفرستند.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded-lg border bg-muted/40 p-3">
              <p className="text-xs text-muted-foreground">آیدی یکتا (@username)</p>
              <div className="mt-1 flex items-center justify-between gap-2">
                <code dir="ltr" className="text-sm font-semibold">
                  @{user.username}
                </code>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => copyValue(`@${user.username}`, "username")}
                >
                  {copiedField === "username" ? (
                    <Check className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
            </div>

            <div className="rounded-lg border bg-muted/40 p-3">
              <p className="text-xs text-muted-foreground">کد اختصاصی ۸ رقمی</p>
              <div className="mt-1 flex items-center justify-between gap-2">
                <code dir="ltr" className="text-base font-bold tracking-widest text-primary">
                  {user.user_code}
                </code>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => copyValue(user.user_code, "code")}
                >
                  {copiedField === "code" ? (
                    <Check className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">ویرایش اطلاعات پروفایل</CardTitle>
            <CardDescription>
              نام نمایشی می‌تواند مشابه نام کاربران دیگر باشد، اما آیدی (@username) و کد یکتا ثابت هستند.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSave} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="profile-name">نام و نام خانوادگی</Label>
                <Input
                  id="profile-name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="profile-bio">درباره من / توضیحات</Label>
                <Textarea
                  id="profile-bio"
                  rows={3}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  placeholder="رشته، درس یا معرفی کوتاه..."
                />
              </div>

              <Button type="submit" disabled={saving} className="gap-2">
                <Save className="h-4 w-4" />
                {saving ? "در حال ذخیره..." : "ذخیره تغییرات پروفایل"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
