# Spec S0 — Design system SaasAble cho DealMind

**Ngày**: 2026-10-15
**Nhánh**: `refactor/redesignUI`
**Phạm vi**: Sub-project S0 (nền tảng) trong lộ trình 8 phase S0–S7
**Trạng thái**: chờ người dùng soát

---

## 1. Mục tiêu & bối cảnh

Đưa toàn bộ UI DealMind về phong cách SaasAble, định vị sản phẩm bán cho **khách hàng doanh nghiệp** (institutional, đáng tin, không "startup SaaS phổ thông").

S0 chỉ dựng **nền**: hệ token, type scale, container, bộ primitive. S0 **không** sửa bố cục của bất kỳ page nào — đó là việc của S1–S7.

**Tiêu chí thành công của S0**:
1. `npm run typecheck -- --incremental false` và `npm run build` đều pass.
2. 19 test `.mjs` trong `src/frontend/tests/` vẫn pass.
3. 6 màn chốt đổi màu/bán kính/font sang tông SaasAble **mà không sửa file component nào** (trừ 4 primitive mới và 2 file code chết bị xóa).
4. Không thêm dependency runtime nào (chỉ thêm 1 font Google qua `next/font`).

### Nguồn tham chiếu

`saasable-ui/uikit/tailwind` — bản HTML tĩnh + Tailwind v4, khớp stack DealMind (Next 15 + Tailwind v4).

Hai bản còn lại **không dùng**: `uikit/react` và `admin/nextjs` đều là MUI 7 + Next 16, muốn dùng phải thêm `@mui/material` + `@emotion`, trái CLAUDE.md §3 ("không thêm dependency mới nếu code hiện có đã giải quyết được").

**Hạn chế đã xác minh**: trong `uikit/tailwind`, chỉ **21/105 partial là code thật**; 84 cái còn lại là stub quảng cáo bản Pro (`partials/pro-page/pro-page.html`). Bộ thật: `navbar-10`, `hero-17`, `small-hero-3`, `feature-18/20/21`, `benefit-5`, `clientele-1`, `integration-2`, `testimonial-10`, `pricing-9`, `faq-6`, `cta-4/5`, `contact-us-4`, `footer-7`, `other-1/2`, `error404-1`, `error500-1`. Vừa đủ một landing page. **Không có source Tailwind nào cho dashboard** → khu `(app)` chỉ kế thừa ngôn ngữ thị giác, không copy được code.

---

## 2. Facts đã đo trên codebase (không phải ước lượng)

| Chỉ số | Giá trị | Ý nghĩa |
|---|---|---|
| Lượt dùng token semantic (`bg-paper`, `text-ink`, `border-line`…) | **2.508** | Đổi token = đổi toàn bộ bề mặt |
| Lượt dùng màu Tailwind thô (`bg-slate-700`…) | **7** | Gần như không có chỗ thoát token |
| Mã hex cứng trong component | **0** | Luật design-token đã được tuân thủ |
| Lượt `rounded-*` | **475** (`lg` 161, `xl` 108, `full` 92, `2xl` 76, `md` 18) | Gần như toàn bộ theo thang Tailwind → override được ở `@theme` |
| `.wrap` hiện tại | `max-width: 1600px` | SaasAble dùng 1128px |
| `--spacing` | Mặc định Tailwind v4 = 4px | Đã khớp SaasAble, **không cần đổi** |
| File dùng `dark:` | **0** | Dự án light-only |

### Bề mặt UI

| Cụm | File | Dòng |
|---|---|---|
| Marketing components (`components/*.tsx`) | 24 | 2.124 |
| App shared (`components/app/*.tsx` + `components/ui/`) | 28 | 3.215 |
| Trainee (`CallRoom` 1.663, `PracticeRoom` 836) | 20 | 4.034 |
| Lead | 11 | 2.063 |
| Admin/Platform (`PlatformViews` 1.809) | 23 | 7.835 |
| Pages `app/(app)` — wiring mỏng, ~52 dòng/page | 49 | 2.549 |

**Kết luận**: UI khu app nằm trong `components/`, không nằm trong page. "Sửa toàn bộ" = 6 cụm component, không phải 49 page rời.

### Font — đã xác minh bằng Google Fonts CSS API

| Font | Subset khả dụng | Kết luận |
|---|---|---|
| Archivo | latin, latin-ext, **vietnamese** | ✅ dùng cho h1–h4 + button |
| Figtree | latin, latin-ext — **KHÔNG có vietnamese** | ❌ loại: `ắ ộ ễ ơ ư` sẽ fallback → chữ nhảy font |
| Be Vietnam Pro | latin, latin-ext, vietnamese | ✅ giữ, thay chỗ Figtree cho body |

---

## 3. Approach đã chọn

**A — Token swap + tầng primitive mới.**

Viết lại tầng token trong `src/frontend/app/globals.css` → 2.508 call site tự đổi theo, **không sửa một dòng component nào**. Sau đó thêm một bộ primitive React mang hình khối SaasAble để S1–S7 refactor dần sang dùng.

### Approach đã loại

- **B — Port nguyên tầng CSS SaasAble** (copy 2.009 dòng `partial/*.css`, dùng `.btn.btn-primary`, `.h1`, `.common-section`): dựng hệ style thứ hai song song với `--dm-*` + utility Tailwind đang có → hai nguồn sự thật, chắc chắn xung đột. Trái CLAUDE.md §3 "tối giản hóa".
- **C — Viết lại từng component 1:1 từ partial SaasAble**: fidelity cao cho marketing nhưng không scale cho 14k dòng khu app (SaasAble không có source Tailwind cho dashboard). **Giữ lại làm kỹ thuật thực thi riêng cho S1/S2**, không làm backbone.

---

## 4. Thiết kế chi tiết

### 4.1 Token màu — giữ TÊN, đổi GIÁ TRỊ

Nguyên tắc: **giữ nguyên tên token** nên 2.508 call site không cần sửa.

| Token | Hiện tại | Mới | Nguồn SaasAble |
|---|---|---|---|
| `--dm-paper` | `#ffffff` | `#ffffff` | `--theme-bg-paper` |
| `--dm-canvas` | `#f8fafc` | `#F9F9FC` | `neutral-50` |
| `--dm-mist` | `#f1f5f9` | `#F1F4F9` | `neutral-100` |
| `--dm-mist2` | `#e2e8f0` | `#EBEEF3` | `neutral-200` |
| `--dm-line` | `#e2e8f0` | `#E6E8EE` | `neutral-300` |
| `--dm-line-soft` | `#f8fafc` | `#F9F9FC` | `neutral-50` |
| `--dm-ink` | `#0f172a` | `#1A1C1E` | `--theme-text-primary` |
| `--dm-ink2` | `#334155` | `#42474E` | `--theme-text-secondary` |
| `--dm-muted` | `#64748b` | `#72787E` | `neutral-700` |
| `--dm-brand-dark` | `#1e293b` | `#003E5F` | `primary-600` |
| `--dm-brand-dark-hover` | `#0f172a` | `#001927` | `primary-700` |
| `--dm-teal` / `--dm-blue` | `#2563eb` | **`#006397`** | `primary-500` |
| `--dm-teal-hi` / `--dm-blue-hi` | `#1d4ed8` | `#004b73` | `primary-800` (hover của `btn-primary`) |
| `--dm-teal-soft` / `--dm-blue-soft` | `#eff6ff` | `#ebf5ff` | `primary-50` |
| `--dm-teal-edge` / `--dm-blue-edge` | `#bfdbfe` | `#92CCFF` | `primary-200` |
| `--dm-accent` **(mới)** | — | `#0098E9` | `primary-300` — link, icon |
| `--dm-slate` | `#475569` | `#4F6070` | `secondary-500` |
| `--dm-slate-soft` | `#f1f5f9` | `#F1F4F9` | `neutral-100` |
| `--dm-slate-edge` | `#cbd5e1` | `#B7C8DB` | `secondary-200` |
| `--dm-slab` | `#0f172a` | `#0B1D2B` | `secondary-900` |
| `--dm-slab2` | `#1e293b` | `#38444F` | `secondary-800` |
| `--dm-slab-muted` | `#94a3b8` | `#B0BCC7` | `secondary-50` |
| `--dm-slab-line` | `#334155` | `#38444F` | `secondary-800` |
| `--dm-slab-blue` | `#60a5fa` | `#0098E9` | `primary-300` |

**Carve-out — giữ nguyên hoàn toàn**: `--dm-flag` / `-soft` / `-edge`, `--dm-ok`, `--dm-warn`, `--dm-gold`, `--dm-neutral*`.

Lý do: đây là token **semantic mang ý nghĩa nghiệp vụ**, không phải màu trang trí. CLAUDE.md quy định "Đỏ chỉ dùng cho cảnh báo sai thông tin (F-08)". Đổi chúng theo brand sẽ làm mất nghĩa.

`--dm-accent` là token mới → phải map thêm vào khối `@theme inline` thành `--color-accent`.

### 4.2 Bán kính — override `@theme`, 0 lần sửa component

| Utility | Tailwind v4 default | Mới |
|---|---|---|
| `rounded-sm` | 4px | 6px |
| `rounded-md` | 6px | 10px |
| `rounded-lg` (161 lượt) | 8px | 14px |
| `rounded-xl` (108 lượt) | 12px | 20px |
| `rounded-2xl` (76 lượt) | 16px | 28px |
| `rounded-3xl` | 24px | 40px |

**Rủi ro đã biết**: `rounded-lg` phủ cả phần tử nhỏ (badge, input); nâng 8→14px có thể trông "phồng". Giảm thiểu: áp mức vừa phải như trên (không nâng tay tối đa ngay), kiểm thị giác 6 màn chốt, rồi tinh chỉnh nếu cần. Nếu sau khi kiểm vẫn phồng, hạ `rounded-lg` xuống 12px và ghi lại quyết định.

### 4.3 Typography

**Cặp font**: Archivo (h1–h4 + button) + Be Vietnam Pro (h5/h6, body, caption).

Khai báo qua `next/font/google` trong `app/layout.tsx`, thêm biến `--font-archivo`; map trong `@theme inline`:
- `--font-display` → Archivo
- `--font-body` → Be Vietnam Pro (giữ như hiện tại)
- `--font-mono` → giữ Geist Mono

**Type scale** (nguồn: `saasable-ui/uikit/tailwind/src/assets/scss/themes/tailwind.css`):

| Cấp | Desktop | ≤992px | ≤640px | Weight | Letter-spacing |
|---|---|---|---|---|---|
| h1 | 57px / 1.123 | 45px / 1.156 | 32px / 1.222 | 400 | -0.25px |
| h2 | 45px / 1.156 | 36px / 1.222 | 24px / 1.333 | 400 | 0 |
| h3 | 28px / 1.286 | 24px / 1.333 | 20px / 1.4 | 400 | 0 |
| h4 | 24px / 1.333 | 20px / 1.4 | 16px / 1.5 | 400 | 0 |
| h5 | 22px / 1.273 | 16px / 1.5 | — | 500 | 0 |
| h6 | 22px / 1.364 | 16px / 1.5 | — | 400 | 0 |
| body1 | 16px / 1.5 | 14px / 1.429 | — | 400 | 0.5px |
| body2 | 14px / 1.429 | 12px / 1.5 | — | 400 | 0.25px |
| caption2 | 14px / 1.429 | — | — | 500 | 0.1px |

Thực thi: **~45 dòng** class `.h1`–`.h6`, `.body1`, `.body2`, `.caption2` trong `globals.css`.

**Ngoại lệ có chủ ý**: token Tailwind không biểu đạt được type scale responsive theo cấp heading, nên phải dùng class. 45 dòng — không phải port 2.009 dòng như Approach B. Đây là giới hạn rõ ràng và không mở rộng thêm.

**Delta so với hiện tại**: dự án đang dùng tracking rất chặt (`-0.035em`, `-0.015em`). SaasAble để ~0 → nhẹ và "editorial" hơn, phù hợp tông institutional.

### 4.4 Container — tách 2 mức

| Lớp | Hiện tại | Mới |
|---|---|---|
| `.wrap` (marketing, auth) | 1600px | **1128px**, lên **1266px** ở ≥1536px |
| `.wrap-app` **(mới)** (khu app) | — | **1440px** |

**Lý do tách** (quyết định có chủ ý, không phải bỏ sót): bóp khu app về 1128px sẽ làm vỡ các bảng dữ liệu rộng — `PlatformViews.tsx` (1.809 dòng), `CompaniesView.tsx`, `UsersView.tsx`. Dashboard cần không gian ngang; marketing cần sự tập trung. Padding ngang giữ 20px như hiện tại (SaasAble dùng 16–24px).

S0 chỉ **định nghĩa** `.wrap-app`; việc đổi `PageShell` sang dùng nó thuộc S4.

### 4.5 Bộ primitive mới

Đặt trong `src/frontend/components/ui/`:

| File | Nội dung | Nguồn SaasAble |
|---|---|---|
| `button.tsx` | `Button` — pill `rounded-[100px]`; variant `primary` / `outline` / `light` / `link`; size `sm` / `md` / `lg`; hỗ trợ `asChild`-style render qua prop `as` để dùng với `next/link` | `partial/buttons.css` |
| `card.tsx` | `Card` — bán kính lớn, border `--dm-line`, shadow nhẹ | `feature-20`, `benefit-5` |
| `section.tsx` | `Section` — nhịp dọc `common-section` | `partial/general.css` |
| `field.tsx` | `Field` — input/label/helper/error | `partial/forms.css` |

**Không tạo trùng**: `kit.tsx` đã có `Badge`, `Dot`, `Avatar`, `Toolbar`, `TableWrap`, `Th`, `Td`, `EmptyState`, `SettingRow`, `Meter`; `ui.tsx` đã có `StatTile`, `Panel`, `AxisBar`, `Row`. Pill badge kiểu SaasAble sẽ **mở rộng `Badge` trong `kit.tsx`** bằng một variant mới, không viết component mới.

### 4.6 Xóa code chết

| File | Căn cứ |
|---|---|
| `components/CTAGlass.tsx` | `grep -rln "CTAGlass"` chỉ trả về chính nó — không page nào import |
| `components/ui/apple-tahoe-liquid-glass-button.tsx` | chỉ được `CTAGlass.tsx` dùng → orphan theo |

Ngoài việc là code chết, glassmorphism còn xung đột với ngôn ngữ phẳng của SaasAble.

`backdrop-blur` còn ở 8 file (1 lượt mỗi file, phần lớn là sticky nav) — **để nguyên trong S0**, xử lý theo từng cụm ở S1/S4.

---

## 5. File bị ảnh hưởng

| File | Hành động |
|---|---|
| `src/frontend/app/globals.css` | Sửa: giá trị token, `@theme` radius, `@theme inline` thêm `--color-accent`, `.wrap`, thêm `.wrap-app`, thêm ~45 dòng class typography |
| `src/frontend/app/layout.tsx` | Sửa: thêm `Archivo` qua `next/font/google` |
| `src/frontend/app/company-console.css` | Kiểm & sửa nếu có override token xung đột (hiện có `--dm-brand-dark: var(--dm-teal-hi)`) |
| `src/frontend/components/ui/button.tsx` | Tạo mới |
| `src/frontend/components/ui/card.tsx` | Tạo mới |
| `src/frontend/components/ui/section.tsx` | Tạo mới |
| `src/frontend/components/ui/field.tsx` | Tạo mới |
| `src/frontend/components/app/kit.tsx` | Sửa: thêm variant pill cho `Badge` |
| `src/frontend/components/CTAGlass.tsx` | Xóa |
| `src/frontend/components/ui/apple-tahoe-liquid-glass-button.tsx` | Xóa |
| `docs/STATUS.md` | Cập nhật (bắt buộc theo CLAUDE.md §1) |

**Không sửa**: 2.508 call site token, 49 page, 6 cụm component. Đó là điểm tiết kiệm token chính của approach này.

---

## 6. Chiến lược kiểm thử

**Cổng tự động** (chạy theo thứ tự):
1. `cd src/frontend && npm run typecheck -- --incremental false`
2. `npm run build`
3. 19 test `.mjs` trong `src/frontend/tests/`

**Lưu ý đã xác minh**: 19 test đó dùng `node:test` và **reimplement logic thuần inline**, không import component nào → không bị ảnh hưởng bởi restyle. Vẫn chạy để chắc.

**Kiểm thị giác** (qua skill `run`) trên 6 màn chốt:
1. `/` — trang chủ marketing
2. `/login` — auth
3. `/trainee` — dashboard trainee
4. `/trainee/phong-luyen` — phòng luyện (UI dày đặc nhất)
5. `/lead/du-an` — danh sách dự án
6. `/admin` — platform console (bảng rộng nhất — xác nhận `.wrap-app` không làm vỡ bảng)

**Quyết định có chủ ý: không viết unit test cho S0.** Viết test cho một thay đổi giá trị token không mua được bảo đảm nào (test sẽ chỉ assert lại chính hằng số vừa viết), trong khi tốn token. Bảo đảm thật đến từ typecheck + build + kiểm thị giác. TDD sẽ áp dụng ở các phase có logic (S2 có page mới, S4–S7 có refactor component).

---

## 7. Lộ trình các phase sau (ngoài phạm vi S0)

| # | Sub-project | Nội dung | Phụ thuộc |
|---|---|---|---|
| **S0** | **Design system** | Spec này | — |
| S1 | Marketing | 24 component + 5 page hiện có, map sang 21 partial SaasAble thật | S0 |
| S2 | Enterprise pages mới | Bảng giá (`pricing-9` + `faq-6`), Bảo mật/tuân thủ, logo KH (`clientele-1`), case study (`testimonial-10`), tích hợp (`integration-2`); cập nhật `lib/nav.ts` | S0, S1 |
| S3 | Auth | `LoginForm`, `ActivationForm`, `trainee-preview` | S0 |
| S4 | App shell + kit | `AppNav`, `PageShell`, `kit.tsx`, `ui.tsx`, `components/ui/*` → 41 page app thừa hưởng | S0 |
| S5 | Trainee cluster | 4.034 dòng | S4 |
| S6 | Lead cluster | 2.063 dòng | S4 |
| S7 | Admin/Platform cluster | 7.835 dòng | S4 |

Mỗi phase đi một vòng spec → plan → implement riêng, làm xong mới sang phase sau.

**Ghi nhận cho S2**: nội dung marketing mới (giá, logo khách hàng, case study) sẽ dựng **đầy đủ khung** nhưng phần lớn nội dung là placeholder **đánh dấu rõ** chờ người dùng cung cấp dữ liệu thật. Bịa số liệu giá hay tên khách hàng vi phạm nguyên tắc trung thực dữ liệu của dự án.

---

## 8. Giả định & điểm chưa chắc

1. **Giả định**: override `--radius-*` trong `@theme` của Tailwind v4 áp dụng được cho các utility `rounded-sm/md/lg/xl/2xl/3xl`. Việc đầu tiên khi implement là xác minh bằng một build thật trước khi sửa tiếp.
2. **Giả định**: `app/company-console.css` không override token nào theo cách phá vỡ bảng màu mới. Phải đọc hết file khi implement (hiện chỉ biết nó có `--dm-brand-dark: var(--dm-teal-hi)`).
3. **Chưa chắc**: mức bán kính ở §4.2 có thể cần tinh chỉnh sau khi kiểm thị giác. Đây là lần hiệu chỉnh đã dự kiến, không phải lỗi.
4. **Ngoài phạm vi**: dark mode. Token được khai báo theo cấu trúc sẵn sàng cho dark (`:root` + `@theme inline`) để bổ sung sau mà không phải viết lại, nhưng S0 không làm dark mode.
5. **Bối cảnh git**: `origin/dev` đang có 11 commit chưa có ở `refactor/redesignUI` (ghi âm MP3, tài liệu hỗ trợ khi luyện, emotional detector — có sửa `ProjectDocuments`). Không chặn S0 nhưng sẽ cần hòa khi merge.
