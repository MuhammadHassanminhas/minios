"use client";

import dynamic from "next/dynamic";
import { ShellSkeleton } from "@/components/shell/skeleton";

const Shell = dynamic(() => import("@/components/shell/shell"), { ssr: false, loading: ShellSkeleton });

export default function Page() {
  return <Shell />;
}
