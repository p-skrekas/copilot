import { Button } from "@/components/ui/button"
import { SidebarTrigger } from "@/components/ui/sidebar"
import { useAppDispatch, useAppSelector } from "@/store/hooks"
import { signOut, setImpersonation, signInSuccess } from "@/store/authSlice"
import { LogOut } from "lucide-react"

export default function DashboardNavbar() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL
  const dispatch = useAppDispatch()
  const impersonating = useAppSelector((s) => s.auth.impersonating)
  const user = useAppSelector((s) => s.auth.user)
  const realUserEmail = useAppSelector((s) => s.auth.realUserEmail)

  async function stopImpersonation() {
    try {
      await fetch(`${backendUrl}/admin/impersonate/stop`, {
        method: "POST",
        credentials: "include",
      })
      const meRes = await fetch(`${backendUrl}/me`, { credentials: "include" })
      if (!meRes.ok) return
      const me = await meRes.json()
      dispatch(
        signInSuccess({ email: me.email, name: me.name, picture: me.picture, role: me.role })
      )
      dispatch(
        setImpersonation({
          impersonating: Boolean(me.impersonating),
          realUserEmail: me.real_user_email ?? null,
          realUserRole: me.real_user_role ?? null,
        })
      )
    } catch {
      // ignore
    }
  }

  return (
    <div className="flex items-center justify-between border-b border-gray-200 p-3">
      <div className="flex items-center gap-2">
        <SidebarTrigger />
      </div>
      <div className="flex items-center gap-3">
        {impersonating && (
          <div className="flex items-center gap-2">
            <div className="text-xs text-amber-700 bg-amber-100 border border-amber-200 rounded px-2 py-1">
              Impersonating {user?.email} (you: {realUserEmail})
            </div>
            <Button variant="outline" size="sm" onClick={stopImpersonation}>
              Stop impersonation
            </Button>
          </div>
        )}
        <Button
        variant="ghost"
        size="icon"
        onClick={() => {
          dispatch(signOut())
          window.location.href = `${backendUrl}/logout`
        }}
      >
        <LogOut className="h-4 w-4" />
        <span className="sr-only">Log out</span>
        </Button>
      </div>
    </div>
  )
}


