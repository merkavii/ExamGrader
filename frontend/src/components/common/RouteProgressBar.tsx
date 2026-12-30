// * ==============================================================================
// *                    RouteProgressBar (Instant Mobile Feedback)
// * ==============================================================================
// ? نوار پیشرفت فوق‌العاده سبک (فقط transform GPU) هنگام تغییر صفحه یا دریافت
// ? داده در React Query، تا کاربر موبایل بلافاصله بازخورد بارگذاری ببیند.

import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { useIsFetching } from "@tanstack/react-query";
import { cn } from "@/lib/utils";

export function RouteProgressBar() {
  const { pathname } = useLocation();
  const fetchingCount = useIsFetching();
  const [navPulse, setNavPulse] = useState(false);

  useEffect(() => {
    setNavPulse(true);
    const timer = window.setTimeout(() => setNavPulse(false), 320);
    return () => window.clearTimeout(timer);
  }, [pathname]);

  const active = navPulse || fetchingCount > 0;

  return (
    <div
      aria-hidden="true"
      className={cn(
        "pointer-events-none fixed inset-x-0 top-0 z-50 h-0.5 overflow-hidden transition-opacity duration-200",
        active ? "opacity-100" : "opacity-0"
      )}
    >
      <div className="h-full w-full origin-right animate-[route-progress_1.1s_ease-in-out_infinite] bg-gradient-to-l from-primary via-emerald-300 to-primary" />
    </div>
  );
}
