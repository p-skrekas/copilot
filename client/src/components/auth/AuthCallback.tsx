import { useEffect, useMemo } from "react"
import { useNavigate, useSearchParams } from "react-router"
import { useAppDispatch } from "@/store/hooks"
import { signInFailure, signInStart, signInSuccess, setImpersonation } from "@/store/authSlice"

function AuthCallback() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const dispatch = useAppDispatch()

  const { hasError, errorMessage } = useMemo(() => {
    const error = searchParams.get("error")
    const errorDescription = searchParams.get("error_description")
    return {
      hasError: Boolean(error),
      errorMessage: errorDescription || error || "Authentication failed",
    }
  }, [searchParams])

  useEffect(() => {
    let isMounted = true
    async function finalize() {
      const backendUrl = import.meta.env.VITE_BACKEND_URL
      try {
        dispatch(signInStart())
        const res = await fetch(`${backendUrl}/me`, { credentials: "include" })
        if (res.ok && isMounted) {
          const user = await res.json()
          dispatch(
            signInSuccess({ email: user.email, name: user.name, picture: user.picture, role: user.role })
          )
          dispatch(
            setImpersonation({
              impersonating: Boolean(user.impersonating),
              realUserEmail: user.real_user_email ?? null,
              realUserRole: user.real_user_role ?? null,
            }),
          )
          navigate("/dashboard", { replace: true })
          return
        }
        if (isMounted) {
          dispatch(signInFailure("No session"))
          navigate("/", { replace: true })
        }
      } catch (e) {
        if (isMounted) {
          dispatch(signInFailure("Auth callback failed"))
          navigate("/", { replace: true })
        }
      }
    }
    finalize()
    return () => {
      isMounted = false
    }
  }, [dispatch, navigate])

  return (
    <div className="min-h-screen w-full flex items-center justify-center">
      <div className="text-center space-y-2">
        <p className="text-lg font-medium">
          {hasError ? "Sign-in failed" : "Signing you in"}
        </p>
        <p className="text-sm text-muted-foreground">
          {hasError ? errorMessage : "Completing authentication..."}
        </p>
      </div>
    </div>
  )
}

export default AuthCallback


