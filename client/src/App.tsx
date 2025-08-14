import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { SVGProps } from "react"
import { useEffect } from "react"

function GoogleIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      width="20"
      height="20"
      {...props}
    >
      <path fill="#EA4335" d="M12 10.2v3.88h5.45c-.24 1.25-1.64 3.66-5.45 3.66-3.28 0-5.96-2.71-5.96-6.06S8.72 5.62 12 5.62c1.87 0 3.13.79 3.85 1.47l2.62-2.53C17.04 2.71 14.73 1.8 12 1.8 6.9 1.8 2.76 5.94 2.76 11.06S6.9 20.32 12 20.32c6.29 0 8.73-4.39 8.73-6.64 0-.45-.05-.72-.11-.99H12z"/>
      <path fill="#34A853" d="M3.94 7.36l3.18 2.33c.86-2.27 3.15-4.07 4.88-4.07 1.87 0 3.13.79 3.85 1.47l2.62-2.53C17.04 2.71 14.73 1.8 12 1.8 8.6 1.8 5.64 3.63 3.94 7.36z" opacity=".2"/>
      <path fill="#4285F4" d="M21.27 13.68c0-.45-.05-.72-.11-.99H12v3.88h5.45c-.24 1.25-1.64 3.66-5.45 3.66-2.41 0-4.45-1.12-5.63-2.85l-3.21 2.48C5.64 20.32 8.6 22.14 12 22.14c6.29 0 9.27-4.39 9.27-8.46z"/>
      <path fill="#FBBC05" d="M6.82 14.38a5.97 5.97 0 0 1-.37-2.14c0-.74.13-1.46.35-2.14L3.62 7.36a10.24 10.24 0 0 0-1.02 4.31c0 1.61.38 3.13 1.02 4.46l3.2-2.75z"/>
      <path fill="#34A853" d="M12 22.14c2.73 0 5.04-.9 6.75-2.43l-3.2-2.48c-.88.61-2.05 1.05-3.55 1.05-2.41 0-4.45-1.12-5.63-2.85l-3.21 2.48C5.64 20.32 8.6 22.14 12 22.14z"/>
      <path fill="#EA4335" d="M12 1.8c-3.4 0-6.36 1.83-8.06 5.56l3.18 2.33c.86-2.27 3.15-4.07 4.88-4.07 1.87 0 3.13.79 3.85 1.47l2.62-2.53C17.04 2.71 14.73 1.8 12 1.8z"/>
    </svg>
  )
}

function App() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL

  useEffect(() => {
    document.title = "Reborrn CoPilot – Sign In"
  }, [])

  return (
    <div className="min-h-screen w-full bg-gradient-to-br from-slate-50 to-slate-200 dark:from-slate-950 dark:to-slate-900 flex items-center justify-center p-6">
      <Card className="w-full max-w-md border border-slate-200/70 dark:border-slate-800/60 shadow-xl shadow-slate-200/60 dark:shadow-black/20">
        <CardHeader className="space-y-3">
          <div className="mx-auto mt-2 h-12 w-12 rounded-full bg-gradient-to-br from-rose-500 to-fuchsia-600 text-white grid place-items-center shadow-md">
            <span className="font-semibold text-lg tracking-wide">RC</span>
          </div>
          <div className="text-center space-y-1">
            <CardTitle className="text-2xl tracking-tight">Reborrn CoPilot</CardTitle>
            <p className="text-sm text-slate-500 dark:text-slate-400">Sign in to continue</p>
          </div>
        </CardHeader>
        <CardContent>
          <Button
            variant="outline"
            className="w-full h-11 justify-center gap-2 hover:bg-slate-50 dark:hover:bg-slate-900 transition-transform active:scale-[0.99]"
            type="button"
            aria-label="Continue with Google"
            onClick={() => {
              window.location.href = `${backendUrl}/login`
            }}
          >
            <GoogleIcon className="h-5 w-5" />
            <span>Continue with Google</span>
          </Button>
          <p className="mt-4 text-center text-xs text-slate-500 dark:text-slate-400">
            By continuing, you agree to our Terms and Privacy Policy
          </p>
        </CardContent>
      </Card>
    </div>
  )
}

export default App
