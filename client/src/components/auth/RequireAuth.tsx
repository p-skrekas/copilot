import { PropsWithChildren, useEffect, useState } from "react"
import { useNavigate } from "react-router"
import { useAppDispatch, useAppSelector } from "@/store/hooks"
import { signInSuccess, signInStart, setImpersonation } from "@/store/authSlice"

export default function RequireAuth({ children }: PropsWithChildren) {
  const navigate = useNavigate()
  const dispatch = useAppDispatch()
  const isAuthenticated = useAppSelector((s) => s.auth.isAuthenticated)
  const status = useAppSelector((s) => s.auth.status)
  const [hasChecked, setHasChecked] = useState(false)

  useEffect(() => {
    let isMounted = true
    async function verifySession() {
      if (isAuthenticated) {
        setHasChecked(true)
        return
      }
      try {
        dispatch(signInStart())
        const backendUrl = import.meta.env.VITE_BACKEND_URL
        const res = await fetch(`${backendUrl}/me`, {
          method: "GET",
          credentials: "include",
        })
        if (res.ok) {
          const data = await res.json()
          const user = data
          if (user && isMounted) {
          dispatch(
            signInSuccess({
              email: user.email,
              name: user.name,
              picture: user.picture,
              role: user.role,
            }),
          )
          dispatch(
            setImpersonation({
              impersonating: Boolean(user.impersonating),
              realUserEmail: user.real_user_email ?? null,
              realUserRole: user.real_user_role ?? null,
            }),
          )
          setHasChecked(true)
          return
        }
        }
      } catch {
        // ignore
      }
      if (isMounted) {
        setHasChecked(true)
        navigate("/", { replace: true })
      }
    }
    verifySession()
    return () => {
      isMounted = false
    }
  }, [dispatch, isAuthenticated, navigate])

  if (!hasChecked || status === "loading") {
    return (
      <div className="min-h-screen w-full grid place-items-center text-sm text-muted-foreground">
        Checking session...
      </div>
    )
  }

  if (!isAuthenticated) {
    return null
  }

  return children
}


