// * ==============================================================================
// *                                Header
// * ==============================================================================
import { Link, useNavigate } from "react-router-dom";
import { LogOut, Moon, Settings, Sun, UserCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/contexts/AuthContext";
import { useUiSettings } from "@/contexts/UiSettingsContext";

export function Header() {
  const { settings, toggleMode } = useUiSettings();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <header className="flex h-16 items-center justify-between gap-2 border-b bg-card px-3 sm:gap-3 sm:px-5">
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        {user && (
          <Link
            to="/profile"
            className="flex min-w-0 items-center gap-1.5 rounded-md px-1.5 py-1 text-sm hover:bg-accent sm:gap-2 sm:px-2"
          >
            <UserCircle className="h-4 w-4 shrink-0 text-primary" />
            <span className="truncate font-medium">{user.full_name}</span>
            <span className="hidden text-xs text-muted-foreground sm:inline" dir="ltr">
              @{user.username}
            </span>
            <Badge
              variant={user.role === "teacher" ? "default" : "secondary"}
              className="shrink-0"
            >
              {user.role === "teacher" ? "معلم" : "دانش‌آموز"}
            </Badge>
          </Link>
        )}
      </div>

      <div className="flex items-center gap-1.5">
        {user && (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleLogout}
            className="gap-1.5 text-muted-foreground hover:text-destructive"
          >
            <LogOut className="h-4 w-4" />
            <span className="hidden sm:inline">خروج</span>
          </Button>
        )}
        <Button variant="ghost" size="icon" asChild aria-label="تنظیمات سامانه" title="تنظیمات">
          <Link to="/settings">
            <Settings className="h-4 w-4" />
          </Link>
        </Button>
        <Button
          variant="ghost"
          size="icon"
          onClick={toggleMode}
          aria-label="تغییر حالت روشن/تیره"
          title={settings.mode === "dark" ? "حالت روشن" : "حالت تیره"}
        >
          {settings.mode === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </Button>
      </div>
    </header>
  );
}
