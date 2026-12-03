import { PageNotifications } from "./NotificationBell";

/** Skeleton loading state dùng chung cho mọi trang app. */
export default function PageSkeleton() {
  return (
    <>
      <header className="page-header px-5 py-6 sm:px-8">
        <div className="mx-auto w-full max-w-[1600px]">
          <div className="mb-2 flex items-center justify-between gap-4">
            <div className="h-7 w-56 max-w-full animate-pulse rounded-md bg-line" />
            <PageNotifications />
          </div>
          <div className="h-4 w-96 max-w-full animate-pulse rounded-md bg-line" />
        </div>
      </header>
      <div className="mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-8">
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-24 animate-pulse rounded-xl bg-line" />
          ))}
        </div>
        <div className="h-64 animate-pulse rounded-xl bg-line" />
      </div>
    </>
  );
}
