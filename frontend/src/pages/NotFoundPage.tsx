import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";

export function NotFoundPage() {
  const { user } = useAuth();
  const homePath = !user ? "/login" : user.role === "student" ? "/student" : "/";
  const homeLabel = !user ? "صفحه ورود" : "بازگشت به داشبورد";

  return (
    <main className="flex flex-col items-center justify-center gap-4 py-24 text-center">
      <p className="text-6xl font-bold text-muted-foreground" aria-hidden="true">
        ۴۰۴
      </p>
      <h1 className="text-lg font-medium">صفحه موردنظر پیدا نشد</h1>
      <Button asChild>
        <Link to={homePath}>{homeLabel}</Link>
      </Button>
    </main>
  );
}
