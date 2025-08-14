import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

type AdminSettings = {
  notion_poll_interval_seconds?: number
}

export default function AdminSettingsPage() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL
  const [settings, setSettings] = useState<AdminSettings>({})
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      setLoading(true)
      try {
        const res = await fetch(`${backendUrl}/admin/settings`, { credentials: "include" })
        if (!res.ok) return
        const json = await res.json()
        if (!cancelled) setSettings(json || {})
      } finally {
        if (!cancelled) setLoading(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [backendUrl])

  async function save() {
    setSaving(true)
    try {
      const res = await fetch(`${backendUrl}/admin/settings`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(settings),
      })
      if (!res.ok) return
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="p-6 space-y-4">
      <div className="text-xl font-semibold">Admin Settings</div>

      <Tabs defaultValue="notion">
        <TabsList>
          <TabsTrigger value="notion">Notion</TabsTrigger>
        </TabsList>
        <TabsContent value="notion">
          <div className="space-y-3">
            <div className="text-sm text-muted-foreground">
              Configure Notion-related settings. Polling interval controls how often we fetch updates.
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-md items-center">
              <label htmlFor="pollInterval" className="text-sm">Polling interval (seconds)</label>
              <Input
                id="pollInterval"
                type="number"
                min={60}
                step={60}
                value={settings.notion_poll_interval_seconds ?? ""}
                placeholder="e.g. 3600"
                onChange={(e) => {
                  const v = parseInt(e.target.value, 10)
                  setSettings((s) => ({ ...s, notion_poll_interval_seconds: Number.isFinite(v) ? v : undefined }))
                }}
                disabled={loading}
              />
            </div>

            <div className="pt-2">
              <Button size="sm" onClick={save} disabled={saving || loading}>Save</Button>
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}


