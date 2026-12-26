import { NextResponse } from "next/server";
import { homeLayout } from "@/lib/layouts";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function GET() {
  const layout = await homeLayout();
  return NextResponse.json(layout);
}
