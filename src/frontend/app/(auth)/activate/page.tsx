import ActivationForm from "@/components/ActivationForm";

export const metadata = { title: "Kích hoạt tài khoản", robots: { index: false, follow: false }, referrer: "no-referrer" as const };

export default async function Page({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const { token } = await searchParams;
  return <main className="grid min-h-dvh place-items-center bg-mist p-5"><section className="card w-full max-w-md p-6"><h1 className="mb-4 text-xl font-bold">Đặt mật khẩu tài khoản</h1><ActivationForm token={token ?? ""} /></section></main>;
}
