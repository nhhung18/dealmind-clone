# Admin UI SaasAble Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nâng cấp khu vực app (admin/lead/trainee) của DealMind theo phong cách SaasAble admin template — thêm SearchBar (Ctrl+K), nâng cấp Notification bell animation, cải thiện sidebar collapse/expand animation, breadcrumbs trên header, profile dropdown, hamburger button responsive.

**Architecture:** DealMind dùng Next.js App Router + Tailwind CSS (không MUI). Template SaasAble dùng MUI nhưng ta chỉ tham khảo UX pattern rồi implement bằng Tailwind + CSS variables hiện có. Bố cục chính: Sidebar cố định bên trái + Top bar fixed phía trên + Main content. Tất cả màu dùng design tokens trong `globals.css`.

**Tech Stack:** Next.js 15, React 19, Tailwind CSS 4, Lucide icons, CSS variables (design tokens)

**Spec:** SaasAble admin/nextjs template tại `saasable-ui/admin/nextjs/src/layouts/AdminLayout/`

## Global Constraints

- Không thêm dependency mới (không MUI, không tabler-icons) — dùng Lucide icons và Tailwind đã có
- Tất cả màu phải dùng CSS variables / design tokens trong `globals.css` — không hard-code
- Không thay đổi logic backend, auth flow, hoặc data fetching
- Giữ nguyên cấu trúc routing Next.js App Router hiện tại
- Mobile-first responsive — sidebar drawer trên mobile, sidebar cố định trên desktop (lg+)
- Animation dùng CSS transitions/keyframes, không thêm thư viện animation

## Review Focus

1. **Keyboard trap khi SearchBar mở**: Ctrl+K mở popover, Escape phải đóng — nếu không thì người dùng bị kẹt focus
2. **Sidebar collapse state mất khi navigate**: localStorage persist collapsed state phải survive across page navigations — đã có `COLLAPSE_KEY` logic
3. **Z-index conflict giữa sidebar overlay và notification popover**: Notification popover (z-50) có thể bị sidebar overlay (z-50) che — cần kiểm tra layering
4. **Breadcrumb sai khi vào trang không có trong APP_NAV**: Các trang con (ví dụ `/trainee/lich-su/abc`) phải fallback hiển thị đúng group > parent
5. **SearchBar popover bị crop ở mobile**: Popover cần max-width an toàn và vị trí responsive

---

### Task 1: Nâng cấp AppTopBar — Breadcrumbs + SearchBar + Notification Animation

**Files:**
- Modify: `src/frontend/components/app/AppTopBar.tsx` (toàn bộ, ~70 lines)
- Create: `src/frontend/components/app/SearchBar.tsx`
- Modify: `src/frontend/app/globals.css` (thêm keyframes notification bell swing)
- Modify: `src/frontend/components/app/NotificationBell.tsx:10` (thêm animation class cho bell icon)

**Interfaces:**
- Consumes: `APP_NAV`, `isActive` từ `@/lib/app-nav`; `PageNotifications` từ `./NotificationBell`; `Role` type
- Produces: `<AppTopBar>` component với layout: `[Hamburger (lg:hidden)] [Breadcrumbs] [flex-spacer] [SearchBar] [NotificationBell] [Avatar]`; `<SearchBar>` component standalone

**Mẫu tham khảo từ template:**
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Header/HeaderContent/index.jsx` — layout: breadcrumbs trái, search+notification+profile phải
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Header/HeaderContent/SearchBar.jsx` — Ctrl+K shortcut, popper search results
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Header/HeaderContent/Notification.jsx` — bell swing animation keyframes

---

- [ ] **Step 1: Thêm notification bell swing keyframes vào globals.css**

Thêm vào `globals.css`:
```css
@keyframes dm-bell-swing {
  20% { transform: rotate(15deg); }
  40% { transform: rotate(-10deg) scale(1.05); }
  60% { transform: rotate(5deg) scale(1.1); }
  80% { transform: rotate(-5deg) scale(1.05); }
  100% { transform: rotate(0deg) scale(1); }
}
```
Và class `.bell-swing svg { animation: dm-bell-swing 1s ease infinite; }`

- [ ] **Step 2: Tạo SearchBar component**

Tạo `src/frontend/components/app/SearchBar.tsx`:

```typescript
export default function SearchBar(): JSX.Element
```

Chức năng:
- Input text với icon Search bên trái, badge "⌘K" bên phải
- `useEffect` lắng nghe `Ctrl+K` / `⌘+K` global → focus input
- `Escape` → blur và đóng popover
- Khi có text, hiển thị popover bên dưới (dùng absolute positioning) với placeholder content "Tìm kiếm chức năng..." 
- Responsive: trên mobile (< sm) chỉ hiện icon button, click mở input full-width
- Styling dùng design tokens: `bg-mist border-line text-ink placeholder:text-muted`
- Min-width: `170px` mobile, `240px` desktop (tham khảo template)

- [ ] **Step 3: Nâng cấp AppTopBar layout theo template HeaderContent**

Sửa `AppTopBar.tsx` theo layout mới:
```
[Breadcrumbs (ẩn trên mobile)]  ←— flex-1 —→  [SearchBar] [NotificationBell] [Avatar]
```

Props giữ nguyên: `{ role: Role; name: string }`.

Breadcrumbs: hiển thị `activeGroup / activeLabel` (logic hiện tại đã có, giữ nguyên).

Avatar: thêm profile dropdown giống template Profile.jsx — click avatar hiện popover với tên, role, nút "Bảo mật" và "Đăng xuất".

- [ ] **Step 4: Thêm swing animation cho NotificationBell khi có unread**

Trong `NotificationBell.tsx`, thêm class `bell-swing` vào button wrapper khi `unread > 0`:
```tsx
className={`${button}${unread > 0 ? " bell-swing" : ""}`}
```

- [ ] **Step 5: Kiểm tra visual**

Chạy `cd src/frontend && npm run typecheck -- --incremental false` — Expected: PASS, không lỗi type.

Mở browser kiểm tra:
- Top bar hiện breadcrumbs bên trái, search + notification + avatar bên phải
- Ctrl+K focus vào search input
- Bell icon swing khi có notification unread
- Avatar click hiện dropdown

---

### Task 2: Nâng cấp Sidebar — Collapse/Expand Animation mượt

**Files:**
- Modify: `src/frontend/components/app/AppNav.tsx` (sidebar body + collapse animation)
- Modify: `src/frontend/app/globals.css` (thêm sidebar transition utilities nếu cần)

**Interfaces:**
- Consumes: `APP_NAV`, `isActive`, `navItems` từ `@/lib/app-nav`; `ROLE_META`, `Role` từ `@/lib/roles`
- Produces: `<AppNav>` component với smooth width transition, collapse button trong drawer header (giống template DrawerHeader), tooltip hiện label khi collapsed

**Mẫu tham khảo từ template:**
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Drawer/DrawerHeader/index.jsx` — collapse toggle button nằm cạnh logo
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Drawer/MiniDrawerStyled.js` — transition width animation (sharp easing, 225ms enter / 195ms leave)
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Drawer/DrawerContent/ResponsiveDrawer/NavItem.jsx` — nav item active state

---

- [ ] **Step 1: Cải thiện collapse/expand transition**

Hiện tại sidebar dùng `transition-[width] duration-300`. Nâng cấp:
- Collapsed width: `w-[68px]` (thay vì `w-16` = 64px) — khớp với template `MINI_DRAWER_WIDTH = 76` nhưng điều chỉnh cho Tailwind spacing
- Thêm `overflow-hidden` khi collapsed để text không tràn
- Nav items khi collapsed: chỉ hiện icon, ẩn text bằng `opacity-0 w-0 overflow-hidden` có transition
- Transition easing: `ease-[cubic-bezier(0.4,0,0.6,1)]` cho natural feel

- [ ] **Step 2: Nâng cấp DrawerHeader — collapse button giống template**

Trong phần header sidebar (Brand + collapse button), sửa collapse button:
- Khi expanded: icon `ChevronLeft` (collapse sidebar) — giống template `IconLayoutSidebarLeftCollapse`
- Khi collapsed: icon `ChevronRight` (expand sidebar) — giống template `IconLayoutSidebarRightCollapse`  
- Button style: `rounded-lg border border-line hover:border-blue/30` (đã có, giữ nguyên)

- [ ] **Step 3: Cải thiện nav item transition khi collapse**

Khi sidebar collapsed:
- Text label fade out smoothly: `transition-[opacity,width] duration-200`
- Icon vẫn centered trong nav item
- Tooltip flyout khi hover (đã có, kiểm tra vẫn hoạt động)
- Group title ẩn mượt

- [ ] **Step 4: Nâng cấp mobile drawer animation**

Ngăn kéo mobile hiện tại dùng `fixed inset-0` không có animation. Thêm:
- Overlay: fade in `animate-[dm-fade-in_200ms_ease-out]`
- Drawer panel: slide in từ trái `animate-[dm-slide-in-left_250ms_ease-out]`
- Thêm keyframes vào globals.css:
```css
@keyframes dm-slide-in-left {
  from { transform: translateX(-100%); }
  to { transform: translateX(0); }
}
```

- [ ] **Step 5: Kiểm tra visual**

Chạy `cd src/frontend && npm run typecheck -- --incremental false` — Expected: PASS.

Kiểm tra browser:
- Click collapse button: sidebar thu nhỏ mượt còn icon, text fade out
- Click expand: sidebar mở rộng mượt, text fade in
- Hover nav item khi collapsed: tooltip hiện tên + mô tả
- Mobile: hamburger mở drawer slide từ trái, overlay fade in
- State collapse persist qua page navigation (localStorage)

---

### Task 3: Profile Dropdown trên AppTopBar

**Files:**
- Create: `src/frontend/components/app/ProfileDropdown.tsx`
- Modify: `src/frontend/components/app/AppTopBar.tsx` (thay avatar tĩnh bằng ProfileDropdown)
- Modify: `src/frontend/app/(app)/layout.tsx` (pass thêm `email` prop cho AppTopBar)

**Interfaces:**
- Consumes: `role: Role`, `name: string`, `email: string` từ AppTopBar props; `logout` action từ `@/app/actions/auth`; `ROLE_META` từ `@/lib/roles`
- Produces: `<ProfileDropdown>` — avatar button, click hiện popover với: avatar + name + role badge, link "Bảo mật", nút "Đăng xuất"

**Mẫu tham khảo từ template:**
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Header/HeaderContent/Profile.jsx` — profile popover layout, avatar centered, logout button

---

- [ ] **Step 1: Tạo ProfileDropdown component**

Tạo `src/frontend/components/app/ProfileDropdown.tsx`:

```typescript
type Props = { name: string; email: string; role: Role };
export default function ProfileDropdown({ name, email, role }: Props): JSX.Element
```

Chức năng:
- Trigger: avatar circle (initials) — click toggle popover
- Popover content (absolute positioned, bottom-end):
  - Avatar lớn hơn (48×48) + name + email + role badge
  - Divider
  - Link "Bảo mật" → `${ROLE_META[role].home}/bao-mat` với icon Key
  - Nút "Đăng xuất" — `<form action={logout}>` (giống sidebar hiện tại)
- ClickAwayListener: click outside đóng popover
- Animation: `animate-[dm-fade-in-up_160ms_ease-out]` (đã có keyframe)

- [ ] **Step 2: Truyền email vào AppTopBar**

Trong `layout.tsx`, sửa `<AppTopBar>` thêm prop `email={session.email}`.
Trong `AppTopBar.tsx`, cập nhật Props type thêm `email: string`, pass xuống `<ProfileDropdown>`.

- [ ] **Step 3: Kiểm tra visual**

Chạy typecheck — Expected: PASS.

Kiểm tra browser:
- Click avatar trên top bar: popover hiện với name, email, role badge
- Click "Bảo mật": navigate đúng trang
- Click "Đăng xuất": logout flow hoạt động
- Click outside popover: đóng
- Trên mobile: avatar vẫn hoạt động (top bar mobile chỉ có hamburger + brand + avatar)

---

### Task 4: Hamburger Button responsive trên TopBar

**Files:**
- Modify: `src/frontend/components/app/AppTopBar.tsx` (thêm hamburger button trigger)
- Modify: `src/frontend/components/app/AppNav.tsx` (expose open/close state via callback hoặc context)

**Interfaces:**
- Consumes: `onMenuOpen?: () => void` callback từ layout
- Produces: Hamburger button hiển thị trên mobile (lg:hidden), click mở sidebar drawer

**Mẫu tham khảo từ template:**
- `saasable-ui/admin/nextjs/src/layouts/AdminLayout/Header/index.jsx:34-46` — hamburger IconMenu2 trên mobile, collapse toggle trên desktop

---

- [ ] **Step 1: Tạo shared sidebar open state**

Hiện tại `AppNav` quản lý `open` state nội bộ. Để TopBar có thể trigger open drawer, cần expose:

Option A (đơn giản nhất): Tạo `SidebarContext` nhỏ trong `AppNav.tsx`:
```typescript
const SidebarContext = createContext<{ openDrawer: () => void }>({ openDrawer: () => {} });
export const useSidebar = () => useContext(SidebarContext);
```

Wrap `AppNav` + children trong provider ở layout.

Option B: Dùng CSS-only approach — hamburger button trên mobile top bar đã có trong `AppNav.tsx` (dòng 238-264). Chỉ cần di chuyển nó vào `AppTopBar` và dùng DOM event dispatch.

**Chọn Option A** — clean, React-native, không DOM hacks.

- [ ] **Step 2: Implement SidebarContext**

Trong `AppNav.tsx`:
- Export `SidebarProvider` wrapping children với `openDrawer` callback
- `AppTopBar` gọi `useSidebar().openDrawer()` khi click hamburger

Trong `layout.tsx`:
- Bọc cả `<AppNav>` và main content trong `<SidebarProvider>`

- [ ] **Step 3: Thêm hamburger button vào AppTopBar**

Trong `AppTopBar.tsx`, thêm hamburger button đầu tiên (trước breadcrumbs):
```tsx
<button onClick={openDrawer} className="lg:hidden grid h-8 w-8 ...">
  <Menu className="h-4 w-4" />
</button>
```

Xóa thanh mobile header cũ trong `AppNav.tsx` (dòng 237-264) vì đã chuyển vào TopBar.

- [ ] **Step 4: Cập nhật AppTopBar hiện trên cả mobile lẫn desktop**

Hiện tại `AppTopBar` có `hidden lg:flex` — sửa thành `flex` để hiện trên mọi breakpoint.

Trên mobile layout: `[Hamburger] [Brand] [flex-spacer] [NotificationBell] [Avatar]`
Trên desktop layout: `[Breadcrumbs] [flex-spacer] [SearchBar] [NotificationBell] [Avatar]`

Dùng responsive classes `hidden lg:block` / `lg:hidden` để ẩn/hiện phần tử theo breakpoint.

- [ ] **Step 5: Kiểm tra visual**

Chạy typecheck — Expected: PASS.

Kiểm tra browser:
- Mobile: TopBar hiện hamburger + brand + notification + avatar. Click hamburger mở drawer.
- Desktop: TopBar hiện breadcrumbs + search + notification + avatar. Không có hamburger.
- Sidebar cột cố định trên desktop vẫn hoạt động bình thường.

---

### Task 5: Cập nhật STATUS.md và clean up

**Files:**
- Modify: `docs/STATUS.md`

**Interfaces:**
- Consumes: kết quả của Task 1-4
- Produces: STATUS.md cập nhật

---

- [ ] **Step 1: Cập nhật STATUS.md**

Thêm dòng vào **Thay đổi gần đây**:
```
- 2026-10-15: Redesign admin UI theo SaasAble template — SearchBar (Ctrl+K), bell swing animation, sidebar collapse animation mượt, profile dropdown, hamburger responsive, breadcrumbs trên header. Typecheck pass.
```

Cập nhật mục tính năng phù hợp nếu có thay đổi trạng thái.

- [ ] **Step 2: Kiểm tra toàn bộ**

Chạy:
```bash
cd src/frontend && npm run typecheck -- --incremental false
npm run build
```
Expected: cả hai PASS.
