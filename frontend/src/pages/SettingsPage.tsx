// * ==============================================================================
// *                             SettingsPage
// * ==============================================================================
// ? تنظیمات جامع ظاهر و حساب کاربری:
// ? - تم پویا از روی عکس (شبیه Material You گوگل) + پالت‌های آماده
// ? - انتخاب فونت فارسی محلی (وزیرمتن، استعداد، IBM Plex، نوتو نسخ، سیستم)
// ? - اندازه متن، انحنای کادرها، کاهش انیمیشن
// ? - تغییر رمز عبور واقعی (متصل به POST /auth/change-password) + پاکسازی پیش‌نویس‌ها

import { useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import {
  Check,
  ImagePlus,
  KeyRound,
  Moon,
  Palette,
  RotateCcw,
  Sparkles,
  Sun,
  Trash2,
  Type,
  SlidersHorizontal,
} from "lucide-react";
import { toast } from "sonner";
import { authApi } from "@/api/auth";
import { ApiError, setStoredAuthToken } from "@/api/client";
import { PageHeader } from "@/components/common/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/contexts/AuthContext";
import { useUiSettings } from "@/contexts/UiSettingsContext";
import {
  extractPaletteFromImage,
  FONT_OPTIONS,
  loadWallpaperDataUrl,
  PRESET_THEMES,
  saveWallpaperDataUrl,
  type FontScaleId,
  type RadiusId,
} from "@/lib/themeEngine";
import { cn } from "@/lib/utils";

export function SettingsPage() {
  const { settings, updateSettings, resetSettings } = useUiSettings();
  const { user, setUserProfile } = useAuth();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [hasWallpaper, setHasWallpaper] = useState<boolean>(() => Boolean(loadWallpaperDataUrl()));

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwdBusy, setPwdBusy] = useState(false);

  async function handleImageUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setExtracting(true);
    try {
      const palette = await extractPaletteFromImage(file);
      let wpSaved = false;
      if (palette.wallpaperDataUrl) {
        wpSaved = saveWallpaperDataUrl(palette.wallpaperDataUrl);
        setHasWallpaper(wpSaved);
      }
      updateSettings({
        preset: "custom",
        customSeedHex: palette.dominantHex,
        extractedSwatches: palette.swatches,
        extractedImageName: palette.imageName ?? file.name,
        useWallpaper: wpSaved ? true : settings.useWallpaper,
      });
      toast.success(
        wpSaved
          ? "پالت رنگی و تصویر پس‌زمینه روی کل سایت اعمال شدند"
          : "پالت رنگی تصویر استخراج و روی کل سایت اعمال شد"
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "خطا در تشخیص رنگ تصویر");
    } finally {
      setExtracting(false);
    }
  }

  function handleClearDrafts() {
    let removed = 0;
    try {
      const keysToRemove: string[] = [];
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key && key.startsWith("exam_draft_")) {
          keysToRemove.push(key);
        }
      }
      keysToRemove.forEach((k) => {
        localStorage.removeItem(k);
        removed += 1;
      });
      toast.success(
        removed > 0
          ? `${removed} پیش‌نویس آزمون پاک شد`
          : "پیش‌نویس ذخیره‌شده‌ای برای پاک‌کردن نبود"
      );
    } catch {
      toast.error("دسترسی به حافظه مرورگر ممکن نشد");
    }
  }

  async function handleChangePassword(e: FormEvent) {
    e.preventDefault();
    if (newPassword.length < 6) {
      toast.error("رمز عبور جدید باید حداقل ۶ کاراکتر باشد");
      return;
    }
    if (newPassword !== confirmPassword) {
      toast.error("تکرار رمز عبور جدید مطابقت ندارد");
      return;
    }
    setPwdBusy(true);
    try {
      const res = await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setStoredAuthToken(res.access_token);
      setUserProfile(res.user);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      toast.success("رمز عبور با موفقیت تغییر کرد و نشست‌های قبلی خارج شدند");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.detail : "خطا در تغییر رمز عبور");
    } finally {
      setPwdBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        title="تنظیمات سامانه"
        description="شخصی‌سازی کامل رنگ تم از روی عکس، فونت فارسی، خوانایی، انیمیشن و امنیت حساب"
        actions={
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-1.5"
            onClick={() => {
              saveWallpaperDataUrl(null);
              setHasWallpaper(false);
              resetSettings();
              toast.success("تمام تنظیمات ظاهری و پس‌زمینه به حالت پیش‌فرض بازگشت");
            }}
          >
            <RotateCcw className="h-4 w-4" />
            بازگشت به پیش‌فرض
          </Button>
        }
      />

      {/* ۱. تم پویا از روی عکس (Material You) */}
      <Card className="overflow-hidden border-primary/25">
        <CardHeader className="border-b bg-primary/[0.05] pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Palette className="h-5 w-5 text-primary" />
                پالت رنگی پویا (الهام‌گرفته از Material You)
              </CardTitle>
              <CardDescription className="mt-1">
                یک عکس دلخواه آپلود کنید تا رنگ اصلی و پس‌زمینه کل سایت به‌طور خودکار (بدون ارسال به سرور) هماهنگ شود.
              </CardDescription>
            </div>
            <div className="flex items-center gap-1 rounded-lg border bg-background p-1">
              <button
                type="button"
                aria-pressed={settings.mode === "dark"}
                onClick={() => updateSettings({ mode: "dark" })}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                  settings.mode === "dark"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Moon className="h-3.5 w-3.5" />
                تیره
              </button>
              <button
                type="button"
                aria-pressed={settings.mode === "light"}
                onClick={() => updateSettings({ mode: "light" })}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors",
                  settings.mode === "light"
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Sun className="h-3.5 w-3.5" />
                روشن
              </button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-5 pt-5">
          {/* دکمه آپلود تصویر برای استخراج پالت */}
          <div className="flex flex-col items-start justify-between gap-4 rounded-xl border border-dashed border-primary/45 bg-secondary/40 p-4 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <p className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                <Sparkles className="h-4 w-4 text-primary" />
                ساخت تم از روی تصویر دلخواه
              </p>
              <p className="text-xs text-muted-foreground">
                {settings.extractedImageName
                  ? `آخرین تصویر استفاده‌شده: ${settings.extractedImageName}`
                  : "عکس منظره، والپیپر یا لوگوی مدرسه را انتخاب کنید (پردازش کاملاً روی مرورگر شما انجام می‌شود)."}
              </p>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={handleImageUpload}
            />
            <Button
              type="button"
              disabled={extracting}
              onClick={() => fileInputRef.current?.click()}
              className="shrink-0 gap-2"
            >
              <ImagePlus className="h-4 w-4" />
              {extracting ? "در حال تشخیص رنگ..." : "انتخاب عکس برای تم"}
            </Button>
          </div>

          {/* کنترل‌های استفاده از همان تصویر به‌عنوان پس‌زمینه سایت */}
          {hasWallpaper && (
            <div className="space-y-4 rounded-xl border border-primary/30 bg-secondary/40 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-foreground">
                    استفاده از همین تصویر به‌عنوان پس‌زمینه کل سایت
                  </p>
                  <p className="text-xs text-muted-foreground">
                    کارت‌ها به‌صورت شیشه‌ای نیمه‌شفاف رندر می‌شوند تا خوانایی متن کاملاً حفظ شود.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    role="switch"
                    aria-checked={settings.useWallpaper}
                    aria-label="فعال‌سازی تصویر پس‌زمینه"
                    onClick={() => updateSettings({ useWallpaper: !settings.useWallpaper })}
                    className={cn(
                      "relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors",
                      settings.useWallpaper ? "bg-primary" : "bg-muted"
                    )}
                  >
                    <span
                      className={cn(
                        "pointer-events-none inline-block h-5 w-5 rounded-full bg-background shadow transition-transform",
                        settings.useWallpaper ? "-translate-x-5" : "translate-x-0"
                      )}
                    />
                  </button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8 text-muted-foreground hover:text-destructive"
                    title="حذف تصویر پس‌زمینه"
                    aria-label="حذف تصویر پس‌زمینه"
                    onClick={() => {
                      saveWallpaperDataUrl(null);
                      setHasWallpaper(false);
                      updateSettings({ useWallpaper: false });
                      toast.success("تصویر پس‌زمینه حذف شد");
                    }}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>

              {settings.useWallpaper && (
                <div className="grid grid-cols-1 gap-4 border-t border-border/70 pt-3 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <Label htmlFor="wp-opacity" className="text-muted-foreground">
                        شفافیت و شدت تصویر
                      </Label>
                      <span className="font-semibold text-foreground">
                        {settings.wallpaperOpacity}٪
                      </span>
                    </div>
                    <input
                      id="wp-opacity"
                      type="range"
                      min={10}
                      max={65}
                      step={1}
                      value={settings.wallpaperOpacity}
                      onChange={(e) =>
                        updateSettings({ wallpaperOpacity: Number(e.target.value) })
                      }
                      className="h-2 w-full cursor-pointer accent-primary"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <Label htmlFor="wp-blur" className="text-muted-foreground">
                        میزان تاری (Blur)
                      </Label>
                      <span className="font-semibold text-foreground">
                        {settings.wallpaperBlur}px
                      </span>
                    </div>
                    <input
                      id="wp-blur"
                      type="range"
                      min={0}
                      max={24}
                      step={1}
                      value={settings.wallpaperBlur}
                      onChange={(e) =>
                        updateSettings({ wallpaperBlur: Number(e.target.value) })
                      }
                      className="h-2 w-full cursor-pointer accent-primary"
                    />
                  </div>
                </div>
              )}
            </div>
          )}

          {/* رنگ‌های استخراج‌شده از تصویر */}
          {settings.extractedSwatches.length > 0 && (
            <div className="space-y-2">
              <Label className="text-xs text-muted-foreground">
                رنگ‌های تشخیص‌داده‌شده از تصویر (برای تغییر رنگ اصلی کلیک کنید):
              </Label>
              <div className="flex flex-wrap items-center gap-2.5">
                {settings.extractedSwatches.map((hex) => {
                  const selected =
                    settings.preset === "custom" &&
                    settings.customSeedHex?.toUpperCase() === hex.toUpperCase();
                  return (
                    <button
                      key={hex}
                      type="button"
                      onClick={() =>
                        updateSettings({ preset: "custom", customSeedHex: hex })
                      }
                      className={cn(
                        "flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-all",
                        selected
                          ? "border-foreground bg-accent shadow-sm ring-2 ring-ring"
                          : "border-border bg-card hover:bg-accent"
                      )}
                    >
                      <span
                        className="flex h-4 w-4 items-center justify-center rounded-full border border-white/25"
                        style={{ backgroundColor: hex }}
                      >
                        {selected && <Check className="h-2.5 w-2.5 text-white drop-shadow" />}
                      </span>
                      <span dir="ltr">{hex}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* پالت‌های آماده */}
          <div className="space-y-2">
            <Label className="text-xs text-muted-foreground">پالت‌های آماده:</Label>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              {PRESET_THEMES.map((preset) => {
                const active = settings.preset === preset.id;
                return (
                  <button
                    key={preset.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => updateSettings({ preset: preset.id })}
                    className={cn(
                      "flex flex-col items-start gap-2 rounded-lg border p-3 text-start transition-all",
                      active
                        ? "border-primary bg-primary/10 ring-1 ring-primary"
                        : "border-border bg-secondary/40 hover:bg-accent"
                    )}
                  >
                    <div className="flex w-full items-center justify-between">
                      <span
                        className="h-5 w-5 rounded-full border border-white/20 shadow-sm"
                        style={{ backgroundColor: preset.seedHex }}
                      />
                      {active && <Check className="h-4 w-4 text-primary" />}
                    </div>
                    <div>
                      <p className="text-xs font-bold text-foreground">{preset.label}</p>
                      <p className="text-[10px] text-muted-foreground">{preset.description}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* انتخاب دستی رنگ پایه */}
          <div className="flex flex-wrap items-center gap-3 border-t pt-4">
            <Label htmlFor="custom-seed-color" className="text-xs text-muted-foreground">
              یا انتخاب دستی رنگ پایه:
            </Label>
            <input
              id="custom-seed-color"
              type="color"
              value={
                settings.preset === "custom" && settings.customSeedHex
                  ? settings.customSeedHex
                  : PRESET_THEMES.find((p) => p.id === settings.preset)?.seedHex ?? "#10B981"
              }
              onChange={(e) =>
                updateSettings({
                  preset: "custom",
                  customSeedHex: e.target.value.toUpperCase(),
                })
              }
              className="h-9 w-14 cursor-pointer rounded-md border border-border bg-transparent p-1"
            />
            {settings.preset === "custom" && settings.customSeedHex && (
              <Badge variant="outline" dir="ltr">
                {settings.customSeedHex}
              </Badge>
            )}
          </div>
        </CardContent>
      </Card>

      {/* ۲. انتخاب فونت فارسی (self-hosted محلی) */}
      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <Type className="h-5 w-5 text-primary" />
            فونت فارسی سامانه
          </CardTitle>
          <CardDescription>
            تمام فونت‌ها به‌صورت محلی داخل سایت میزبانی می‌شوند تا بدون نیاز به اینترنت خارجی سریع لود شوند.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {FONT_OPTIONS.map((font) => {
              const active = settings.font === font.id;
              return (
                <button
                  key={font.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => updateSettings({ font: font.id })}
                  className={cn(
                    "space-y-1.5 rounded-xl border p-4 text-start transition-all",
                    active
                      ? "border-primary bg-primary/10 ring-1 ring-primary"
                      : "border-border bg-secondary/40 hover:bg-accent"
                  )}
                  style={{ fontFamily: font.cssFamily }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-foreground">{font.label}</span>
                    {active && <Check className="h-4 w-4 text-primary" />}
                  </div>
                  <p className="text-xs text-muted-foreground">{font.subtitle}</p>
                  <p className="border-t border-border/60 pt-2 text-sm text-foreground/90">
                    نمونه متن آزمون: نمره کل ۱۸.۵ از ۲۰ · پاسخ صحیح ثبت شد.
                  </p>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* ۳. خوانایی، ظاهر کادرها و انیمیشن */}
      <Card>
        <CardHeader className="pb-4">
          <CardTitle className="flex items-center gap-2 text-base">
            <SlidersHorizontal className="h-5 w-5 text-primary" />
            تنظیمات خوانایی و ظاهر
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label className="text-xs text-muted-foreground">اندازه نوشته</Label>
              <div className="grid grid-cols-3 gap-2">
                {(
                  [
                    { id: "compact", label: "فشرده" },
                    { id: "normal", label: "استاندارد" },
                    { id: "large", label: "درشت" },
                  ] as Array<{ id: FontScaleId; label: string }>
                ).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={settings.fontScale === item.id}
                    onClick={() => updateSettings({ fontScale: item.id })}
                    className={cn(
                      "rounded-md border px-3 py-2 text-xs font-medium transition-colors",
                      settings.fontScale === item.id
                        ? "border-primary bg-primary/15 text-foreground"
                        : "border-border bg-secondary/40 text-muted-foreground hover:bg-accent"
                    )}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <Label className="text-xs text-muted-foreground">انحنای گوشه کادرها</Label>
              <div className="grid grid-cols-3 gap-2">
                {(
                  [
                    { id: "sharp", label: "تیز" },
                    { id: "default", label: "متعادل" },
                    { id: "round", label: "نرم" },
                  ] as Array<{ id: RadiusId; label: string }>
                ).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={settings.radius === item.id}
                    onClick={() => updateSettings({ radius: item.id })}
                    className={cn(
                      "rounded-md border px-3 py-2 text-xs font-medium transition-colors",
                      settings.radius === item.id
                        ? "border-primary bg-primary/15 text-foreground"
                        : "border-border bg-secondary/40 text-muted-foreground hover:bg-accent"
                    )}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-secondary/30 p-3.5">
            <div>
              <p className="text-sm font-medium">کاهش انیمیشن‌ها و افکت‌های حرکتی</p>
              <p className="text-xs text-muted-foreground">
                مناسب سیستم‌ها و گوشی‌های ضعیف‌تر یا تمرکز بیشتر هنگام تصحیح.
              </p>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={settings.reduceMotion}
              onClick={() => updateSettings({ reduceMotion: !settings.reduceMotion })}
              className={cn(
                "relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border-2 border-transparent transition-colors",
                settings.reduceMotion ? "bg-primary" : "bg-muted"
              )}
            >
              <span
                className={cn(
                  "pointer-events-none inline-block h-5 w-5 rounded-full bg-background shadow transition-transform",
                  settings.reduceMotion ? "-translate-x-5" : "translate-x-0"
                )}
              />
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-secondary/30 p-3.5">
            <div>
              <p className="text-sm font-medium">پاکسازی پیش‌نویس‌های محلی آزمون</p>
              <p className="text-xs text-muted-foreground">
                حذف پیش‌نویس‌های موقت ذخیره‌شده در حافظه مرورگر (روی تاریخچه سرور اثری ندارد).
              </p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={handleClearDrafts} className="gap-1.5">
              <Trash2 className="h-3.5 w-3.5" />
              پاکسازی کش پیش‌نویس
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* ۴. امنیت حساب: تغییر رمز عبور */}
      {user && (
        <Card>
          <CardHeader className="pb-4">
            <CardTitle className="flex items-center gap-2 text-base">
              <KeyRound className="h-5 w-5 text-primary" />
              تغییر رمز عبور
            </CardTitle>
            <CardDescription>
              پس از تغییر رمز عبور، تمام نشست‌های قبلی روی سایر دستگاه‌ها به‌طور خودکار خارج می‌شوند.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleChangePassword} className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="settings-cur-pwd">رمز عبور فعلی</Label>
                <Input
                  id="settings-cur-pwd"
                  type="password"
                  dir="ltr"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="settings-new-pwd">رمز عبور جدید (حداقل ۶)</Label>
                <Input
                  id="settings-new-pwd"
                  type="password"
                  dir="ltr"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="settings-confirm-pwd">تکرار رمز جدید</Label>
                <Input
                  id="settings-confirm-pwd"
                  type="password"
                  dir="ltr"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                />
              </div>
              <div className="sm:col-span-3">
                <Button type="submit" disabled={pwdBusy} className="gap-2">
                  <KeyRound className="h-4 w-4" />
                  {pwdBusy ? "در حال تغییر رمز..." : "ذخیره رمز عبور جدید"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
