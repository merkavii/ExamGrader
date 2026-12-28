// * ==============================================================================
// *          Material You Dynamic Image Palette & UI Theme Engine
// * ==============================================================================
// ? استخراج پالت رنگی هوشمند از عکس (کاملاً سمت مرورگر با Canvas، بدون آپلود سرور)
// ? و تولید توکن‌های رنگی هماهنگ با کنتراست خوانا برای حالت‌های روشن و تیره.

export type FontOptionId = "vazirmatn" | "estedad" | "ibm-plex" | "noto-naskh" | "system";
export type FontScaleId = "compact" | "normal" | "large";
export type RadiusId = "sharp" | "default" | "round";
export type PresetThemeId = "emerald" | "ocean" | "violet" | "amber" | "rose" | "custom";

export interface FontMeta {
  id: FontOptionId;
  label: string;
  subtitle: string;
  cssFamily: string;
}

export const FONT_OPTIONS: FontMeta[] = [
  {
    id: "vazirmatn",
    label: "وزیرمتن (Vazirmatn)",
    subtitle: "استاندارد، خوانا و مدرن — پیش‌فرض",
    cssFamily: '"Vazirmatn", system-ui, sans-serif',
  },
  {
    id: "estedad",
    label: "استعداد (Estedad)",
    subtitle: "هندسی، تمیز و مدرن برای داشبورد",
    cssFamily: '"Estedad", "Vazirmatn", system-ui, sans-serif',
  },
  {
    id: "ibm-plex",
    label: "IBM Plex Arabic",
    subtitle: "مهندسی و دقیق برای اعداد، کد و آزمون",
    cssFamily: '"IBM Plex Sans Arabic", "Vazirmatn", system-ui, sans-serif',
  },
  {
    id: "noto-naskh",
    label: "نوتو نسخ (Noto Naskh)",
    subtitle: "رسمی و کتابی، مناسب خواندن متن‌های طولانی",
    cssFamily: '"Noto Naskh Arabic", "Vazirmatn", system-ui, sans-serif',
  },
  {
    id: "system",
    label: "فونت سیستم",
    subtitle: "فوق‌العاده سبک با فونت پیش‌فرض دستگاه",
    cssFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  },
];

export interface PresetThemeMeta {
  id: Exclude<PresetThemeId, "custom">;
  label: string;
  seedHex: string;
  description: string;
}

export const PRESET_THEMES: PresetThemeMeta[] = [
  { id: "emerald", label: "زمردی", seedHex: "#10B981", description: "هویت پیش‌فرض سامانه" },
  { id: "ocean", label: "اقیانوسی", seedHex: "#0EA5E9", description: "آرام و متمرکز" },
  { id: "violet", label: "بنفش نیمه‌شب", seedHex: "#8B5CF6", description: "مدرن و هوش مصنوعی" },
  { id: "amber", label: "کهربایی", seedHex: "#F59E0B", description: "گرم و پرانرژی" },
  { id: "rose", label: "یاقوتی", seedHex: "#F43F5E", description: "پرتضاد و شاخص" },
];

export interface ExtractedPalette {
  dominantHex: string;
  swatches: string[];
  imageName?: string;
  wallpaperDataUrl?: string;
}

export interface UiSettings {
  mode: "dark" | "light";
  preset: PresetThemeId;
  customSeedHex: string | null;
  extractedSwatches: string[];
  extractedImageName: string | null;
  useWallpaper: boolean;
  wallpaperOpacity: number; // 10..65 (%)
  wallpaperBlur: number; // 0..24 (px)
  font: FontOptionId;
  fontScale: FontScaleId;
  radius: RadiusId;
  reduceMotion: boolean;
}

export const DEFAULT_UI_SETTINGS: UiSettings = {
  mode: "dark",
  preset: "emerald",
  customSeedHex: null,
  extractedSwatches: [],
  extractedImageName: null,
  useWallpaper: false,
  wallpaperOpacity: 28,
  wallpaperBlur: 8,
  font: "vazirmatn",
  fontScale: "normal",
  radius: "default",
  reduceMotion: false,
};

export const UI_SETTINGS_STORAGE_KEY = "exam_grader_ui_settings_v1";
export const WALLPAPER_STORAGE_KEY = "exam_grader_wallpaper_v1";

export function loadWallpaperDataUrl(): string | null {
  try {
    return localStorage.getItem(WALLPAPER_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function saveWallpaperDataUrl(dataUrl: string | null): boolean {
  try {
    if (!dataUrl) {
      localStorage.removeItem(WALLPAPER_STORAGE_KEY);
      return true;
    }
    localStorage.setItem(WALLPAPER_STORAGE_KEY, dataUrl);
    return true;
  } catch {
    return false;
  }
}

const FONT_SCALE_PX: Record<FontScaleId, string> = {
  compact: "14.5px",
  normal: "16px",
  large: "17.5px",
};

const RADIUS_VALUES: Record<RadiusId, string> = {
  sharp: "0.35rem",
  default: "0.65rem",
  round: "1rem",
};

const THEME_TOKEN_KEYS = [
  "--background",
  "--foreground",
  "--card",
  "--card-foreground",
  "--popover",
  "--popover-foreground",
  "--primary",
  "--primary-foreground",
  "--secondary",
  "--secondary-foreground",
  "--muted",
  "--muted-foreground",
  "--accent",
  "--accent-foreground",
  "--border",
  "--input",
  "--ring",
  "--success",
] as const;

export function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (n: number) => Math.max(0, Math.min(255, Math.round(n)));
  return (
    "#" +
    [clamp(r), clamp(g), clamp(b)]
      .map((x) => x.toString(16).padStart(2, "0"))
      .join("")
      .toUpperCase()
  );
}

export function hexToRgb(hex: string): { r: number; g: number; b: number } | null {
  const clean = hex.trim().replace(/^#/, "");
  if (!/^[0-9a-fA-F]{6}$/.test(clean)) return null;
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  };
}

export function rgbToHsl(r: number, g: number, b: number): { h: number; s: number; l: number } {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  let h = 0;
  let s = 0;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    switch (max) {
      case rn:
        h = (gn - bn) / d + (gn < bn ? 6 : 0);
        break;
      case gn:
        h = (bn - rn) / d + 2;
        break;
      default:
        h = (rn - gn) / d + 4;
    }
    h /= 6;
  }
  return { h: Math.round(h * 360), s: Math.round(s * 100), l: Math.round(l * 100) };
}

function hslToRgb(h: number, s: number, l: number): { r: number; g: number; b: number } {
  const hn = ((h % 360) + 360) % 360 / 360;
  const sn = Math.max(0, Math.min(100, s)) / 100;
  const ln = Math.max(0, Math.min(100, l)) / 100;
  if (sn === 0) {
    const v = Math.round(ln * 255);
    return { r: v, g: v, b: v };
  }
  const q = ln < 0.5 ? ln * (1 + sn) : ln + sn - ln * sn;
  const p = 2 * ln - q;
  const hue2rgb = (t: number) => {
    let tt = t;
    if (tt < 0) tt += 1;
    if (tt > 1) tt -= 1;
    if (tt < 1 / 6) return p + (q - p) * 6 * tt;
    if (tt < 1 / 2) return q;
    if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
    return p;
  };
  return {
    r: Math.round(hue2rgb(hn + 1 / 3) * 255),
    g: Math.round(hue2rgb(hn) * 255),
    b: Math.round(hue2rgb(hn - 1 / 3) * 255),
  };
}

function relativeLuminance(r: number, g: number, b: number): number {
  const channel = (v: number) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

/** تولید پالت کامل Material You با کنتراست خوانا از روی یک رنگ اصلی */
export function buildTokensFromSeed(
  seedHex: string,
  mode: "dark" | "light"
): Record<string, string> {
  const rgb = hexToRgb(seedHex) ?? { r: 16, g: 185, b: 129 };
  const { h, s } = rgbToHsl(rgb.r, rgb.g, rgb.b);

  // اشباع متعادل برای پس‌زمینه (حس مدرن گوگل/Monet، بدون تند شدن پس‌زمینه)
  const bgSat = Math.min(28, Math.max(8, Math.round(s * 0.28)));
  const cardSat = Math.min(26, Math.max(7, Math.round(s * 0.24)));
  const primarySat = Math.min(88, Math.max(46, s));

  if (mode === "dark") {
    const pLight = h >= 42 && h <= 195 ? 46 : 60;
    const pRgb = hslToRgb(h, primarySat, pLight);
    const pLum = relativeLuminance(pRgb.r, pRgb.g, pRgb.b);
    const pFg = pLum > 0.36 ? `${h} 45% 7%` : "0 0% 100%";

    return {
      "--background": `${h} ${bgSat}% 4.5%`,
      "--foreground": `${h} 10% 96%`,
      "--card": `${h} ${cardSat}% 8.5%`,
      "--card-foreground": `${h} 10% 96%`,
      "--popover": `${h} ${cardSat}% 9.5%`,
      "--popover-foreground": `${h} 10% 96%`,
      "--primary": `${h} ${primarySat}% ${pLight}%`,
      "--primary-foreground": pFg,
      "--secondary": `${h} ${Math.round(bgSat * 0.9)}% 12.5%`,
      "--secondary-foreground": `${h} 10% 95%`,
      "--muted": `${h} ${Math.round(bgSat * 0.85)}% 13.5%`,
      "--muted-foreground": `${h} 10% 69%`,
      "--accent": `${h} ${Math.round(bgSat * 1.1)}% 16%`,
      "--accent-foreground": `${h} 10% 96%`,
      "--border": `${h} ${Math.round(bgSat * 0.85)}% 21%`,
      "--input": `${h} ${Math.round(bgSat * 0.85)}% 21%`,
      "--ring": `${h} ${primarySat}% ${pLight}%`,
      "--success": `${h} ${primarySat}% ${pLight}%`,
    };
  }

  const pLight = h >= 42 && h <= 70 ? 38 : 36;
  const pRgb = hslToRgb(h, Math.min(82, Math.max(48, s)), pLight);
  const pLum = relativeLuminance(pRgb.r, pRgb.g, pRgb.b);
  const pFg = pLum > 0.4 ? `${h} 40% 8%` : "0 0% 100%";

  return {
    "--background": `${h} ${Math.min(45, bgSat + 10)}% 97.5%`,
    "--foreground": `${h} 25% 9%`,
    "--card": `${h} 30% 99.5%`,
    "--card-foreground": `${h} 25% 9%`,
    "--popover": `${h} 30% 99.5%`,
    "--popover-foreground": `${h} 25% 9%`,
    "--primary": `${h} ${Math.min(82, Math.max(48, s))}% ${pLight}%`,
    "--primary-foreground": pFg,
    "--secondary": `${h} ${Math.min(35, bgSat + 8)}% 92.5%`,
    "--secondary-foreground": `${h} 25% 12%`,
    "--muted": `${h} ${Math.min(30, bgSat + 6)}% 93%`,
    "--muted-foreground": `${h} 12% 40%`,
    "--accent": `${h} ${Math.min(35, bgSat + 10)}% 89.5%`,
    "--accent-foreground": `${h} 25% 10%`,
    "--border": `${h} ${Math.min(25, bgSat + 4)}% 85%`,
    "--input": `${h} ${Math.min(25, bgSat + 4)}% 85%`,
    "--ring": `${h} ${Math.min(82, Math.max(48, s))}% ${pLight}%`,
    "--success": `${h} ${Math.min(82, Math.max(48, s))}% ${pLight}%`,
  };
}

/** استخراج خودکار پالت رنگی از یک فایل تصویر با Canvas سمت کاربر */
export async function extractPaletteFromImage(file: File): Promise<ExtractedPalette> {
  if (!file.type.startsWith("image/")) {
    throw new Error("فقط فایل تصویری (JPG/PNG/WEBP) مجاز است.");
  }

  const bitmapUrl = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("خطا در خواندن تصویر انتخاب‌شده."));
      el.src = bitmapUrl;
    });

    const size = 96;
    const canvas = document.createElement("canvas");
    canvas.width = size;
    canvas.height = size;
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) throw new Error("مرورگر از پردازش Canvas پشتیبانی نمی‌کند.");

    ctx.drawImage(img, 0, 0, size, size);
    const { data } = ctx.getImageData(0, 0, size, size);

    interface Bucket {
      weight: number;
      rSum: number;
      gSum: number;
      bSum: number;
      hue: number;
    }

    const buckets = new Map<number, Bucket>();
    let fallbackR = 0;
    let fallbackG = 0;
    let fallbackB = 0;
    let fallbackCount = 0;

    for (let i = 0; i < data.length; i += 4) {
      const a = data[i + 3];
      if (a < 180) continue;
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];

      fallbackR += r;
      fallbackG += g;
      fallbackB += b;
      fallbackCount += 1;

      const { h, s, l } = rgbToHsl(r, g, b);
      // نادیده گرفتن سفید/مشکی خالص و پیکسل‌های کاملاً بی‌رنگ
      if (l < 10 || l > 92 || s < 14) continue;

      const bucketId = Math.floor(h / 18); // 20 بازه ۱۸ درجه‌ای
      const vibrancyWeight = (s / 100) * (1 - Math.abs(l - 52) / 68) + 0.15;
      const current = buckets.get(bucketId) ?? {
        weight: 0,
        rSum: 0,
        gSum: 0,
        bSum: 0,
        hue: bucketId * 18 + 9,
      };
      current.weight += vibrancyWeight;
      current.rSum += r * vibrancyWeight;
      current.gSum += g * vibrancyWeight;
      current.bSum += b * vibrancyWeight;
      buckets.set(bucketId, current);
    }

    if (buckets.size === 0) {
      const avgHex =
        fallbackCount > 0
          ? rgbToHex(fallbackR / fallbackCount, fallbackG / fallbackCount, fallbackB / fallbackCount)
          : "#10B981";
      return { dominantHex: avgHex, swatches: [avgHex], imageName: file.name };
    }

    const ranked = Array.from(buckets.values()).sort((a, b) => b.weight - a.weight);
    const distinct: Bucket[] = [];
    for (const candidate of ranked) {
      const tooClose = distinct.some((picked) => {
        const diff = Math.abs(picked.hue - candidate.hue);
        return Math.min(diff, 360 - diff) < 28;
      });
      if (!tooClose) distinct.push(candidate);
      if (distinct.length >= 5) break;
    }

    const swatches = distinct.map((b) =>
      rgbToHex(b.rSum / b.weight, b.gSum / b.weight, b.bSum / b.weight)
    );

    // ساخت نسخه فشرده برای استفاده اختیاری به‌عنوان پس‌زمینه (زیر ~۲۰۰KB)
    let wallpaperDataUrl: string | undefined;
    try {
      const maxDim = 1280;
      const ratio = Math.min(1, maxDim / Math.max(img.naturalWidth || 1, img.naturalHeight || 1));
      const w = Math.max(1, Math.round((img.naturalWidth || maxDim) * ratio));
      const h = Math.max(1, Math.round((img.naturalHeight || maxDim) * ratio));
      const wpCanvas = document.createElement("canvas");
      wpCanvas.width = w;
      wpCanvas.height = h;
      const wpCtx = wpCanvas.getContext("2d");
      if (wpCtx) {
        wpCtx.drawImage(img, 0, 0, w, h);
        wallpaperDataUrl = wpCanvas.toDataURL("image/jpeg", 0.78);
      }
    } catch {
      wallpaperDataUrl = undefined;
    }

    return {
      dominantHex: swatches[0] ?? "#10B981",
      swatches,
      imageName: file.name,
      wallpaperDataUrl,
    };
  } finally {
    URL.revokeObjectURL(bitmapUrl);
  }
}

export function loadUiSettings(): UiSettings {
  try {
    const raw = localStorage.getItem(UI_SETTINGS_STORAGE_KEY);
    if (!raw) return DEFAULT_UI_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<UiSettings>;
    return {
      mode: parsed.mode === "light" ? "light" : "dark",
      preset:
        parsed.preset &&
        ["emerald", "ocean", "violet", "amber", "rose", "custom"].includes(parsed.preset)
          ? parsed.preset
          : "emerald",
      customSeedHex: typeof parsed.customSeedHex === "string" ? parsed.customSeedHex : null,
      extractedSwatches: Array.isArray(parsed.extractedSwatches)
        ? parsed.extractedSwatches.slice(0, 6).filter((x): x is string => typeof x === "string")
        : [],
      extractedImageName:
        typeof parsed.extractedImageName === "string" ? parsed.extractedImageName : null,
      useWallpaper: Boolean(parsed.useWallpaper),
      wallpaperOpacity:
        typeof parsed.wallpaperOpacity === "number" && Number.isFinite(parsed.wallpaperOpacity)
          ? Math.max(10, Math.min(65, Math.round(parsed.wallpaperOpacity)))
          : 28,
      wallpaperBlur:
        typeof parsed.wallpaperBlur === "number" && Number.isFinite(parsed.wallpaperBlur)
          ? Math.max(0, Math.min(24, Math.round(parsed.wallpaperBlur)))
          : 8,
      font:
        parsed.font && FONT_OPTIONS.some((f) => f.id === parsed.font)
          ? parsed.font
          : "vazirmatn",
      fontScale:
        parsed.fontScale && ["compact", "normal", "large"].includes(parsed.fontScale)
          ? parsed.fontScale
          : "normal",
      radius:
        parsed.radius && ["sharp", "default", "round"].includes(parsed.radius)
          ? parsed.radius
          : "default",
      reduceMotion: Boolean(parsed.reduceMotion),
    };
  } catch {
    return DEFAULT_UI_SETTINGS;
  }
}

export function applyUiSettings(settings: UiSettings): void {
  const root = document.documentElement;
  root.classList.toggle("dark", settings.mode === "dark");

  // همگام‌سازی کلید قدیمی حالت روشن/تیره برای سازگاری
  try {
    localStorage.setItem("exam-grader-theme", settings.mode);
    localStorage.setItem(UI_SETTINGS_STORAGE_KEY, JSON.stringify(settings));
  } catch {
    // ignore storage errors
  }

  // اعمال فونت، اندازه متن، انحنای گوشه‌ها و کاهش انیمیشن
  const fontMeta = FONT_OPTIONS.find((f) => f.id === settings.font) ?? FONT_OPTIONS[0];
  root.style.setProperty("--app-font-family", fontMeta.cssFamily);
  root.style.fontSize = FONT_SCALE_PX[settings.fontScale];
  root.style.setProperty("--radius", RADIUS_VALUES[settings.radius]);
  root.dataset.reduceMotion = settings.reduceMotion ? "true" : "false";

  // اعمال تصویر پس‌زمینه اختیاری با کنترل شفافیت و تاری (تنظیم‌کننده خوانایی خودکار)
  const wallpaperUrl = settings.useWallpaper ? loadWallpaperDataUrl() : null;
  if (wallpaperUrl) {
    const safeOpacity = Math.max(0.1, Math.min(0.65, settings.wallpaperOpacity / 100));
    const safeBlur = Math.max(0, Math.min(24, settings.wallpaperBlur));
    root.dataset.hasWallpaper = "true";
    root.style.setProperty("--app-wallpaper-url", `url("${wallpaperUrl}")`);
    root.style.setProperty("--app-wallpaper-opacity", String(safeOpacity));
    root.style.setProperty("--app-wallpaper-blur", `${safeBlur}px`);
  } else {
    root.dataset.hasWallpaper = "false";
    root.style.removeProperty("--app-wallpaper-url");
    root.style.removeProperty("--app-wallpaper-opacity");
    root.style.removeProperty("--app-wallpaper-blur");
  }

  // اعمال پالت رنگی: پیش‌فرض زمردی از index.css می‌آید، بقیه پویا تولید می‌شوند
  if (settings.preset === "emerald") {
    for (const key of THEME_TOKEN_KEYS) {
      root.style.removeProperty(key);
    }
    return;
  }

  const presetMeta = PRESET_THEMES.find((p) => p.id === settings.preset);
  const seedHex =
    settings.preset === "custom"
      ? settings.customSeedHex || "#10B981"
      : presetMeta?.seedHex || "#10B981";

  const tokens = buildTokensFromSeed(seedHex, settings.mode);
  for (const [key, value] of Object.entries(tokens)) {
    root.style.setProperty(key, value);
  }
}
