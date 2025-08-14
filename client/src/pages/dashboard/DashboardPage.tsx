import { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

export default function DashboardPage() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL
  const [projectsCount, setProjectsCount] = useState<number | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let isMounted = true
    async function load() {
      setLoading(true)
      try {
        const res = await fetch(`${backendUrl}/projects/count`, {
          credentials: "include",
        })
        if (!res.ok) throw new Error("Failed to load")
        const json: { count?: number } = await res.json()
        if (isMounted) setProjectsCount(typeof json.count === "number" ? json.count : 0)
      } catch {
        if (isMounted) setProjectsCount(0)
      } finally {
        if (isMounted) setLoading(false)
      }
    }
    load()
    return () => {
      isMounted = false
    }
  }, [backendUrl])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <p className="text-slate-600 mt-2">Welcome back.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Active Projects</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-4xl font-bold tracking-tight">
              {loading || projectsCount === null ? "—" : projectsCount}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}