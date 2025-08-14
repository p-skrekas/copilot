import {
  Sidebar,
  SidebarContent,
  SidebarHeader,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarGroupContent,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
  SidebarFooter,
} from "@/components/ui/sidebar"
import { Home, Settings, ChevronUp, Users, Folder } from "lucide-react"
import { Link } from "react-router"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { LogOut } from "lucide-react"
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar"
import { useAppDispatch, useAppSelector } from "@/store/hooks"
import { signOut } from "@/store/authSlice"

const baseMenuItems = [
  { title: "Home", url: "/dashboard", icon: Home },
  { title: "Settings", url: "/dashboard/settings", icon: Settings },
]

export function AppSidebar() {
  const email = useAppSelector((s) => s.auth.user?.email) || "Account"
  const name = useAppSelector((s) => s.auth.user?.name) || ""
  const picture = useAppSelector((s) => s.auth.user?.picture) || ""
  const initials = ((name || email).trim()[0] || "U").toUpperCase()
  const role = useAppSelector((s) => s.auth.user?.role)
  const dispatch = useAppDispatch()
  const backendUrl = import.meta.env.VITE_BACKEND_URL

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" className="gap-3">
              <div className="grid size-8 place-items-center rounded-lg bg-gradient-to-br from-rose-500 to-fuchsia-600 text-white font-semibold">
                RC
              </div>
              <div className="grid flex-1 text-left leading-tight">
                <span className="text-sm font-semibold">Reborrn</span>
                <span className="text-xs text-muted-foreground">Co-Pilot</span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <ScrollArea className="h-[calc(100svh-10rem)] pr-2">
          {/* Platform Group */}
          <SidebarGroup>
            <SidebarGroupLabel>Platform</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {baseMenuItems.map((item) => (
                  <SidebarMenuItem key={item.title}>
                    <SidebarMenuButton asChild size="sm" className="[&>svg]:size-3">
                      <Link to={item.url}>
                        <item.icon />
                        <span>{item.title}</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>

          {/* Admin Group */}
          {role === 'admin' && (
            <SidebarGroup>
              <SidebarGroupLabel>Admin</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  <SidebarMenuItem>
                    <SidebarMenuButton asChild size="sm" className="[&>svg]:size-3">
                      <Link to="/dashboard/admin/projects">
                        <Folder />
                        <span>Projects</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton asChild size="sm" className="[&>svg]:size-3">
                      <Link to="/dashboard/admin/users">
                        <Users />
                        <span>Users</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton asChild size="sm" className="[&>svg]:size-3">
                      <Link to="/dashboard/admin/settings">
                        <Settings />
                        <span>Settings</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          )}
        </ScrollArea>
      </SidebarContent>
      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <SidebarMenuButton className="gap-3">
                  <Avatar className="size-6">
                    <AvatarImage src={picture} alt={name || email} />
                    <AvatarFallback>{initials}</AvatarFallback>
                  </Avatar>
                  <div className="grid flex-1 text-left leading-tight">
                    <span className="text-[0.7rem] truncate">{name || email}</span>
                    <span className="text-[0.65rem] text-muted-foreground truncate">{email}</span>
                  </div>
                  <ChevronUp className="ml-auto size-4" />
                </SidebarMenuButton>
              </DropdownMenuTrigger>
              <DropdownMenuContent
                side="top"
                className="w-[--radix-popper-anchor-width]"
                align="start"
              >
                <DropdownMenuItem
                  className="flex flex-row items-center gap-2 text-red-500 hover:text-red-500"
                  onClick={() => {
                    dispatch(signOut())
                    window.location.href = `${backendUrl}/logout`
                  }}
                >
                  <LogOut className="size-3 text-red-500"/>
                  <span className="text-red-500 text-[0.75rem]">Sign out</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}


