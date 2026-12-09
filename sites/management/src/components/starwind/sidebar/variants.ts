/*
 * Copied from @starwind-ui/core 2.0.1 (MIT) and adapted: the panel switches
 * to its overlay below lg instead of md, it sits under the full-width top bar
 * of the site, and only the parts the site uses are kept.
 */
import { tv } from "../utils/tv";

export const sidebar = tv({
	base: "starwind-sidebar group peer text-sidebar-foreground hidden lg:block",
});

export const sidebarGap = tv({
	base: [
		"relative w-(--sidebar-width) bg-transparent transition-[width] duration-200 ease-linear",
		"group-data-[collapsible=offcanvas]:w-0",
		"group-data-[side=right]:rotate-180",
	],
	variants: {
		variant: {
			sidebar: "group-data-[collapsible=icon]:w-(--sidebar-width-icon)",
			floating:
				"group-data-[collapsible=icon]:w-[calc(var(--sidebar-width-icon)+1rem)]",
			inset:
				"group-data-[collapsible=icon]:w-[calc(var(--sidebar-width-icon)+1rem)]",
		},
	},
	defaultVariants: {
		variant: "sidebar",
	},
});

export const sidebarContainer = tv({
	base: [
		"fixed top-(--top-bar-height) bottom-0 z-10 hidden w-(--sidebar-width) transition-[left,right,width] duration-200 ease-linear lg:flex",
	],
	variants: {
		side: {
			left: "left-0 group-data-[collapsible=offcanvas]:left-[calc(var(--sidebar-width)*-1)]",
			right:
				"right-0 group-data-[collapsible=offcanvas]:right-[calc(var(--sidebar-width)*-1)]",
		},
		variant: {
			sidebar: [
				"group-data-[collapsible=icon]:w-(--sidebar-width-icon)",
				"group-data-[side=left]:border-r group-data-[side=right]:border-l",
			],
			floating:
				"p-2 group-data-[collapsible=icon]:w-[calc(var(--sidebar-width-icon)+1rem+2px)]",
			inset:
				"p-2 group-data-[collapsible=icon]:w-[calc(var(--sidebar-width-icon)+1rem+2px)]",
		},
	},
	defaultVariants: {
		side: "left",
		variant: "sidebar",
	},
});

export const sidebarInner = tv({
	base: "bg-sidebar flex h-full w-full flex-col",
	variants: {
		variant: {
			sidebar: "",
			floating: "border-sidebar-border rounded-lg border shadow-sm",
			inset: "border-sidebar-border rounded-lg border shadow-sm",
		},
	},
	defaultVariants: {
		variant: "sidebar",
	},
});

export const sidebarMobileContent = tv({
	base: "bg-sidebar text-sidebar-foreground w-(--sidebar-width) p-0 [&>button]:hidden",
});

export const sidebarContent = tv({
	base: [
		"flex min-h-0 flex-1 flex-col gap-2 overflow-auto",
		"group-data-[collapsible=icon]:overflow-hidden",
	],
});

export const sidebarGroup = tv({
	base: "relative flex w-full min-w-0 flex-col p-2",
});

export const sidebarGroupContent = tv({
	base: "w-full text-sm",
});

export const sidebarGroupLabel = tv({
	base: [
		"text-sidebar-foreground/70 ring-sidebar-outline",
		"flex h-10 shrink-0 items-center rounded-md px-2 text-sm font-medium",
		"outline-hidden transition-[margin,opacity] duration-200 ease-linear",
		"focus-visible:ring-2",
		"[&>svg]:size-4.5 [&>svg]:shrink-0",
		"group-data-[collapsible=icon]:-mt-10 group-data-[collapsible=icon]:opacity-0",
	],
});

export const sidebarHeader = tv({
	base: "flex flex-col gap-2 p-2",
});

export const sidebarInset = tv({
	base: [
		"bg-background relative flex w-full min-w-0 flex-1 flex-col",
		"lg:peer-data-[variant=inset]:m-2 lg:peer-data-[variant=inset]:ml-0",
		"lg:peer-data-[variant=inset]:rounded-xl lg:peer-data-[variant=inset]:shadow-sm",
		"lg:peer-data-[variant=inset]:peer-data-[state=collapsed]:ml-2",
	],
});

export const sidebarMenu = tv({
	base: "flex w-full min-w-0 flex-col gap-1",
});

export const sidebarMenuButton = tv({
	base: [
		"peer/menu-button flex w-full items-center gap-3 overflow-hidden rounded-md p-2.5 text-left",
		"ring-sidebar-outline outline-hidden transition-[width,height,padding]",
		"hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
		"focus-visible:ring-2",
		"active:bg-sidebar-accent active:text-sidebar-accent-foreground",
		"disabled:pointer-events-none disabled:opacity-50",
		"aria-disabled:pointer-events-none aria-disabled:opacity-50",
		"data-[active=true]:font-medium",
		"data-[state=open]:hover:bg-sidebar-accent data-[state=open]:hover:text-sidebar-accent-foreground",
		"group-data-[collapsible=icon]:size-10! group-data-[collapsible=icon]:p-2.5!",
		"[&>span:last-child]:truncate [&>svg]:size-4.5 [&>svg]:shrink-0",
	],
	variants: {
		variant: {
			default: "hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
			outline: [
				"bg-background shadow-sidebar-border shadow-xs",
				"hover:bg-sidebar-accent hover:text-sidebar-accent-foreground hover:shadow-sidebar-accent",
			],
		},
		size: {
			default: "h-10 text-base",
			sm: "h-8 text-sm",
			lg: "h-14 text-lg group-data-[collapsible=icon]:p-0!",
		},
	},
	defaultVariants: {
		variant: "default",
		size: "default",
	},
});

export const sidebarMenuItem = tv({
	base: "group/menu-item relative",
});

export const sidebarProvider = tv({
	base: [
		"starwind-sidebar-provider",
		"group/sidebar-wrapper flex min-h-svh w-full",
		"has-data-[variant=inset]:bg-sidebar",
	],
});

export const sidebarTrigger = tv({
	base: "starwind-sidebar-trigger",
});
