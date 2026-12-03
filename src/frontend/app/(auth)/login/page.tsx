import type { Metadata } from "next";
import Link from "next/link";
import LoginForm from "@/components/LoginForm";
import Logo from "@/components/Logo";
import { DEMO_HINTS } from "@/lib/auth";

export const metadata: Metadata = {
  title: "Đăng nhập",
  description: "Đăng nhập vào hệ thống huấn luyện DealMind.",
  robots: { index: false, follow: false },
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; expired?: string }>;
}) {
  const { next, expired } = await searchParams;

  return (
    <main className="flex min-h-dvh w-full flex-col items-center justify-center bg-canvas px-4 py-8 font-sans text-ink">
      <header className="mb-6 text-center">
        <Link
          href="/"
          className="mb-4 inline-flex items-center justify-center gap-2.5 no-underline"
        >
          <Logo className="h-8 w-auto" priority />
        </Link>
        <h1 className="text-[23px] font-bold text-ink">
          Đăng nhập vào DealMind
        </h1>
      </header>

      <section className="w-full max-w-[388px] rounded-2xl border border-line bg-paper p-6 shadow-sm sm:p-7">
        {expired && (
          <p
            role="status"
            className="mb-5 rounded-lg border border-line bg-mist px-3.5 py-2.5 text-[14px] leading-[1.5] text-ink2"
          >
            Phiên đăng nhập không còn hiệu lực — tài khoản vừa được đổi
            quyền, đặt lại mật khẩu hoặc bị khoá. Đăng nhập lại để tiếp tục.
          </p>
        )}

        <LoginForm hints={process.env.NODE_ENV === "production" ? [] : DEMO_HINTS} next={next} />
      </section>

      <p className="mt-5 text-[14px] text-muted">
        Liên hệ quản trị công ty để được cấp tài khoản.
      </p>
    </main>
  );
}
