import { useEffect, useMemo, useState } from "react"
import { flexRender, getCoreRowModel, getSortedRowModel, useReactTable } from "@tanstack/react-table"
import type { ColumnDef, SortingState } from "@tanstack/react-table"
import { Button } from "@/components/ui/button"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Input } from "@/components/ui/input"
import { ArrowUpDown, ChevronDown } from "lucide-react"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"

type ProjectRow = {
  project_name?: string
  client?: string
  project_lead?: string
  working_team?: string
  project_lead_emails?: string[]
  working_team_emails?: string[]
  created_time?: string
  last_edited_time?: string
  url?: string
}

type ProjectsResponse = {
  items: ProjectRow[]
  total: number
  page: number
  page_size: number
  pages: number
}

export default function AdminProjectsPage() {
  const backendUrl = import.meta.env.VITE_BACKEND_URL
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [data, setData] = useState<ProjectRow[]>([])
  const [total, setTotal] = useState(0)
  const [pages, setPages] = useState(1)
  const [loading, setLoading] = useState(false)
  const [sorting, setSorting] = useState<SortingState>([])
  const [query, setQuery] = useState("")
  const [debouncedQuery, setDebouncedQuery] = useState("")

  async function load() {
    setLoading(true)
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      })
      if (debouncedQuery) params.set("q", debouncedQuery)
      const res = await fetch(`${backendUrl}/admin/projects?${params.toString()}`, {
        credentials: "include",
        headers: {
          // Let the browser cache and use conditional requests via ETag
          'Cache-Control': 'max-age=60',
        },
      })
      if (res.status === 304) {
        // Not modified – keep current data
        setLoading(false)
        return
      }
      const json: ProjectsResponse = await res.json()
      setData(json.items || [])
      setTotal(json.total || 0)
      setPages(json.pages || 1)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let isCancelled = false
    ;(async () => {
      await load()
      if (isCancelled) return
    })()
    return () => {
      isCancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, debouncedQuery])

  // Debounce query changes
  useEffect(() => {
    const handle = setTimeout(() => setDebouncedQuery(query.trim()), 300)
    return () => clearTimeout(handle)
  }, [query])

  const columns = useMemo<ColumnDef<ProjectRow>[]>(
    () => [
      {
        accessorKey: "project_name",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Project Name
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const value = row.original.project_name
          return <span className="font-medium">{value || "-"}</span>
        },
      },
      {
        accessorKey: "client",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Client
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const value = row.original.client
          return <span>{value || "-"}</span>
        },
      },
      {
        accessorKey: "project_lead",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Project Lead
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => (
          <div className="flex flex-col gap-1">
            <span>{row.original.project_lead || "-"}</span>
            {row.original.project_lead_emails?.length ? (
              <span className="text-xs text-muted-foreground">{row.original.project_lead_emails.join(", ")}</span>
            ) : null}
          </div>
        ),
      },
      {
        accessorKey: "working_team",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Working Team
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => (
          <div className="max-w-[56rem] whitespace-normal break-words">
            <div>{row.original.working_team || "-"}</div>
            {row.original.working_team_emails?.length ? (
              <div className="text-xs text-muted-foreground">{row.original.working_team_emails.join(", ")}</div>
            ) : null}
          </div>
        ),
      },
      {
        accessorKey: "created_time",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Created
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const value = row.original.created_time
          if (!value) return <span className="text-muted-foreground">-</span>
          const d = new Date(value)
          return <span>{Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString()}</span>
        },
      },
      {
        accessorKey: "last_edited_time",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            Last Edited
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const value = row.original.last_edited_time
          if (!value) return <span className="text-muted-foreground">-</span>
          const d = new Date(value)
          return <span>{Number.isNaN(d.getTime()) ? String(value) : d.toLocaleString()}</span>
        },
      },
      {
        accessorKey: "url",
        header: ({ column }) => (
          <Button
            variant="ghost"
            size="sm"
            className="gap-1"
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
          >
            URL
            <ArrowUpDown className="ml-1 h-3.5 w-3.5" />
          </Button>
        ),
        cell: ({ row }) => {
          const href = row.original.url
          if (!href) return <span className="text-muted-foreground">-</span>
          return (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="text-blue-600 hover:underline break-all"
            >
              {href}
            </a>
          )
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
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="text-xl font-semibold">Projects</div>
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <Input
            placeholder="Search by URL, ID or Project Name..."
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setPage(1)
            }}
            className="h-8 w-full sm:w-72"
          />
          <span className="text-sm text-muted-foreground">Total: {total}</span>
        </div>
      </div>

      <div className="rounded-md border">
        <div className="w-full overflow-x-auto">
          <Table className="min-w-[720px]">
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
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 w-full sm:w-auto">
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
        <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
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



