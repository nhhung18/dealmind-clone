import { NextResponse } from "next/server";

export function GET(request: Request) {
  const url = new URL(request.url);
  const destination = new URL("/cong-ty/goi-dich-vu", url.origin);
  destination.searchParams.set("checkout", url.searchParams.get("checkout") === "cancel" ? "cancel" : "success");
  return NextResponse.redirect(destination);
}
