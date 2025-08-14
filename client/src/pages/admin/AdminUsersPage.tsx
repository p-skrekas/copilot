import { useEffect, useMemo, useState } from "react"
import { flexRender, getCoreRowModel, getSortedRowModel, useReactTable } from "@tanstack/react-table"
import type { ColumnDef, SortingState } from "@tanstack/react-table"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { ArrowUpDown, ChevronDown } from "lucide-react"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useAppDispatch } from "@/store/hooks"
import { setImpersonation, signInSuccess } from "@/store/authSlice"

type UserRow = {
  email: string
  name?: string
  picture?: string
  role?: "user" | "admin"
  updated_at?: string
}

type UsersResponse = {
  items: UserRow[]
  total: number
  page: number
  page_size: number
  pages: number
}

export default function AdminUsersPage() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL
  const dispatch = useAppDispatch()
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [data, setData] = useState<UserRow[]>([])
  const [total, setTotal] = useState(0)
  const [pages, setPages] = useState(1)
  const [loading, setLoading] = useState(false)
  const [updatingEmail, setUpdatingEmail] = useState<string | null>(null)
  const [sorting, setSorting] = useState<SortingState>([])
  const [query, setQuery] = useState("")
  const [debouncedQuery, setDebouncedQuery] = useState("")

  // Debounce query changes
  useEffect(() => {
    const handle = setTimeout(() => setDebouncedQuery(query.trim()), 300)
    return () => clearTimeout(handle)
  }, [query])

  async function load() {
    setLoading(true)
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      })
      if (debouncedQuery) params.set("q", debouncedQuery)
      const res = await fetch(`${backendUrl}/admin/users?${params.toString()}`, {
        credentials: "include",
      })
      const json: UsersResponse = await res.json()
      setData(json.items || [])
      setTotal(json.total || 0)
      setPages(json.pages || 1)
    } finally {
      setLoading(false)
    }
  }

  async function updateUserRole(email: string, role: "user" | "admin") {
    setUpdatingEmail(email)
    try {
      const res = await fetch(`${backendUrl}/admin/users/${encodeURIComponent(email)}/role`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ role }),
      })
      if (!res.ok) {
        return
      }
      const out = (await res.json()) as { email: string; role: "user" | "admin" }
      setData((prev) =>
        prev.map((u) => (u.email === out.email ? { ...u, role: out.role } : u))
      )
    } finally {
      setUpdatingEmail(null)
    }
  }

  async function startImpersonation(email: string) {
    try {
      const res = await fetch(`${backendUrl}/admin/impersonate/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ email }),
      })
      if (!res.ok) return
      const meRes = await fetch(`${backendUrl}/me`, { credentials: "include" })
      if (!meRes.ok) return
      const me = await meRes.json()
      dispatch(
        signInSuccess({
          email: me.email,
          name: me.name,
          picture: me.picture,
          role: me.role,
        }),
      )
      dispatch(
        setImpersonation({
          impersonating: Boolean(me.impersonating),
          realUserEmail: me.real_user_email ?? null,
          realUserRole: me.real_user_role ?? null,
        }),
      )
    } finally {
      // no-op
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, debouncedQuery])

  const columns = useMemo<ColumnDef<UserRow>[]>(
    () => [
      {
        accessorKey: "email",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Email
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => (
          <div className="flex items-center gap-2">
            <span className="font-medium">{row.original.email}</span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => startImpersonation(row.original.email)}
            >
              Impersonate
            </Button>
          </div>
        ),
      },
      {
        accessorKey: "name",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Name
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
      },
      {
        accessorKey: "role",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Role
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const current = (row.original.role || "user") as "user" | "admin"
          const isBusy = updatingEmail === row.original.email
          return (
            <DropdownMenu>
              <DropdownMenuTrigger asChild disabled={isBusy}>
                <Button variant="ghost" size="sm" className="gap-2">
                  <span className={current === "admin" ? "text-emerald-600" : "text-slate-600"}>
                    {current}
                  </span>
                  <ChevronDown className="h-4 w-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="start">
                {(["user", "admin"] as const).map((opt) => (
                  <DropdownMenuItem
                    key={opt}
                    onClick={() => updateUserRole(row.original.email, opt)}
                  >
                    {opt}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          )
        },
      },
      {
        accessorKey: "updated_at",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Updated
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const value = row.original.updated_at
          if (!value) return <span className="text-muted-foreground">-</span>
          const d = new Date(value)
          if (Number.isNaN(d.getTime())) {
            return <span>{String(value)}</span>
          }
          return <span>{d.toLocaleString()}</span>
        },
      },
    ],
    []
  )

  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    state: { sorting },
    onSortingChange: setSorting,
  })

  return (
    <div className="p-6">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="text-xl font-semibold">Users</div>
        <div className="flex items-center gap-3">
          <Input
            placeholder="Search by email or name..."
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setPage(1)
            }}
            className="h-8 w-64"
          />
          <span className="text-sm text-muted-foreground">Total: {total}</span>
        </div>
      </div>

      <div className="rounded-md border">
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((headerGroup) => (
              <TableRow key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <TableHead key={header.id}>
                    {header.isPlaceholder
                      ? null
                      : flexRender(header.column.columnDef.header, header.getContext())}
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={columns.length}>Loading...</TableCell>
              </TableRow>
            ) : table.getRowModel().rows?.length ? (
              table.getRowModel().rows.map((row) => (
                <TableRow key={row.id}>
                  {row.getVisibleCells().map((cell) => (
                    <TableCell key={cell.id}>
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            ) : (
              <TableRow>
                <TableCell colSpan={columns.length} className="h-24 text-center">
                  No results.
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </div>

      <div className="mt-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1}>
            Previous
          </Button>
          <Button variant="outline" size="sm" onClick={() => setPage((p) => Math.min(pages, p + 1))} disabled={page >= pages}>
            Next
          </Button>
          <span className="text-sm text-muted-foreground">
            Page {page} of {pages}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm">Rows per page</span>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm" className="gap-2">
                {pageSize}
                <ChevronDown className="h-4 w-4" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {[10, 20, 30, 50, 100].map((opt) => (
                <DropdownMenuItem
                  key={opt}
                  onClick={() => {
                    setPageSize(opt)
                    setPage(1)
                  }}
                >
                  {opt}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </div>
  )
}


