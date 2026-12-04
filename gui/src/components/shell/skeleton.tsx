import { Skeleton } from "@/components/ui/skeleton";

export function ShellSkeleton() {
  return (
    <div className="flex h-svh">
      <div className="shell-skeleton-side hidden w-52 shrink-0 border-r bg-sidebar md:block" />
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="h-12 shrink-0 border-b" />
        <div className="flex-1 space-y-3 p-4 md:p-6">
          <Skeleton className="h-8 w-56" />
          <Skeleton className="h-64 w-full" />
        </div>
        <div className="h-8 shrink-0 border-t bg-sidebar" />
      </div>
    </div>
  );
}
