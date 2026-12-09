import { tv } from "../utils/tv";

export const breadcrumbItem = tv({ base: "inline-flex items-center gap-1.5" });

export const breadcrumbLink = tv({
	base: "hover:text-foreground transition-colors",
});

export const breadcrumbList = tv({
	base: "text-muted-foreground flex flex-wrap items-center gap-1.5 wrap-break-word md:gap-2",
});

export const breadcrumbPage = tv({ base: "text-foreground font-normal" });

export const breadcrumbSeparator = tv({ base: "[&>svg]:size-4" });
