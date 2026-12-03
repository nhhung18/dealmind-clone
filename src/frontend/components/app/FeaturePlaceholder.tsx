import Link from "next/link";
import Icon from "./Icon";
import PageShell from "./PageShell";
import { APP_NAV, type NavItem } from "@/lib/app-nav";
import { ROLE_META, type Role } from "@/lib/roles";

/**
 * Màn hình tạm cho các chức năng chưa dựng. Không bịa dữ liệu — nêu rõ
 * trạng thái và dẫn tiếp sang những mục cùng nhóm.
 */
export default function FeaturePlaceholder({
  role,
  item,
}: {
  role: Role;
  item: NavItem;
}) {
  const group = APP_NAV[role].find((g) => g.items.some((i) => i.href === item.href));
  const siblings = group?.items.filter((i) => i.href !== item.href) ?? [];

  return (
    <PageShell title={item.label} desc={item.desc}>
      <div className="flex flex-col items-start gap-5 rounded-xl border border-dashed border-line bg-mist px-6 py-10 sm:items-center sm:text-center">
        <span
          aria-hidden="true"
          className="grid h-12 w-12 place-items-center rounded-xl border border-line bg-paper text-blue"
        >
          <Icon name={item.icon} className="h-5 w-5" />
        </span>

        <div className="max-w-[52ch]">
          <h2 className="mb-2 font-display text-[20px] font-bold">Màn hình đang dựng</h2>
          <p className="text-[14px] leading-[1.6] text-ink2">
            Chức năng này đã có chỗ trong hệ thống và nằm đúng nhóm{" "}
            <b className="font-semibold text-ink">{group?.title.toLowerCase()}</b> của
            vai trò {ROLE_META[role].label.toLowerCase()}. Phần giao diện và dữ liệu sẽ
            được bổ sung ở bước tiếp theo.
          </p>
        </div>

        {siblings.length > 0 && (
          <div className="w-full border-t border-line pt-5">
            <h3 className="mb-3 font-mono text-[14px] font-medium tracking-[0.12em] uppercase text-muted">
              Cùng nhóm {group?.title.toLowerCase()}
            </h3>
            <ul className="flex list-none flex-wrap gap-2 sm:justify-center">
              {siblings.map((s) => (
                <li key={s.href}>
                  <Link
                    href={s.href}
                    className="inline-flex items-center gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                  >
                    <Icon name={s.icon} className="h-3.5 w-3.5 text-muted" />
                    {s.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </PageShell>
  );
}
