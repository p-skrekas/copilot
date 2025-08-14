import { PropsWithChildren } from "react"
import { useAppSelector } from "@/store/hooks"

export default function RequireAdmin({ children }: PropsWithChildren) {
  const role = useAppSelector((s) => s.auth.user?.role)
  const impersonating = useAppSelector((s) => s.auth.impersonating)
  const realUserRole = useAppSelector((s) => s.auth.realUserRole)
  const isAdmin = role === "admin" || (impersonating && realUserRole === "admin")
  if (!isAdmin) {
    return (
      <div className="p-6 text-sm text-muted-foreground">
        You do not have access to this page.
      </div>
    )
  }
  return children
}


