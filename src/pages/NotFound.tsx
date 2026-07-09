import { Link, useLocation } from "react-router-dom";
import { useEffect } from "react";
import { AlertTriangle, ArrowLeft, Home } from "lucide-react";

const NotFound = () => {
  const location = useLocation();

  useEffect(() => {
    console.error("404 Error: User attempted to access non-existent route:", location.pathname);
  }, [location.pathname]);

  return (
    <div className="relative flex min-h-screen items-center justify-center overflow-hidden bg-gradient-to-br from-background via-muted/40 to-primary/10 px-4">
      <div className="pointer-events-none absolute -left-24 top-12 h-72 w-72 rounded-full bg-primary/10 blur-3xl" />
      <div className="pointer-events-none absolute -right-16 bottom-8 h-64 w-64 rounded-full bg-emerald-500/10 blur-3xl" />

      <div className="relative w-full max-w-xl rounded-3xl border border-border/60 bg-card/90 p-8 shadow-xl backdrop-blur">
        <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-amber-500/20 bg-amber-500/10 px-3 py-1 text-sm font-medium text-amber-600">
          <AlertTriangle className="h-4 w-4" />
          404 - Page Not Found
        </div>

        <h1 className="text-4xl font-bold tracking-tight text-foreground sm:text-5xl">Looks like this page moved.</h1>
        <p className="mt-3 text-base text-muted-foreground">
          We could not find <span className="font-medium text-foreground">{location.pathname}</span>.
          Try going back to a known page.
        </p>

        <div className="mt-7 flex flex-wrap gap-3">
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition hover:bg-primary/90"
          >
            <ArrowLeft className="h-4 w-4" />
            Go to Dashboard
          </Link>
          <Link
            to="/"
            className="inline-flex items-center gap-2 rounded-xl border border-border bg-background px-4 py-2.5 text-sm font-semibold text-foreground transition hover:bg-muted"
          >
            <Home className="h-4 w-4" />
            Go to Home
          </Link>
        </div>
      </div>
    </div>
  );
};

export default NotFound;
