import { createSlice } from "@reduxjs/toolkit"
import type { PayloadAction } from "@reduxjs/toolkit"

export type AuthUser = {
  email: string
  name?: string
  picture?: string
  role?: "user" | "admin"
}

export type AuthState = {
  isAuthenticated: boolean
  user: AuthUser | null
  impersonating: boolean
  realUserEmail?: string | null
  realUserRole?: "user" | "admin" | null
  status: "idle" | "loading" | "succeeded" | "failed"
  error?: string | null
}

const initialState: AuthState = {
  isAuthenticated: false,
  user: null,
  impersonating: false,
  realUserEmail: null,
  realUserRole: null,
  status: "idle",
  error: null,
}

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    signInStart(state) {
      state.status = "loading"
      state.error = null
    },
    signInSuccess(state, action: PayloadAction<AuthUser>) {
      state.status = "succeeded"
      state.isAuthenticated = true
      state.user = action.payload
      state.impersonating = false
      state.realUserEmail = null
      state.realUserRole = null
    },
    signInFailure(state, action: PayloadAction<string>) {
      state.status = "failed"
      state.error = action.payload
      state.isAuthenticated = false
      state.user = null
    },
    signOut(state) {
      state.isAuthenticated = false
      state.user = null
      state.impersonating = false
      state.realUserEmail = null
      state.realUserRole = null
      state.status = "idle"
      state.error = null
    },
    setImpersonation(state, action: PayloadAction<{ impersonating: boolean; realUserEmail?: string | null; realUserRole?: "user" | "admin" | null }>) {
      state.impersonating = action.payload.impersonating
      state.realUserEmail = action.payload.realUserEmail ?? null
      state.realUserRole = action.payload.realUserRole ?? null
    },
  },
})

export const { signInStart, signInSuccess, signInFailure, signOut, setImpersonation } = authSlice.actions

export default authSlice.reducer


