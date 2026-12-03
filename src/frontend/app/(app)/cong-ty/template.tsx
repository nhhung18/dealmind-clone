export default function CompanyTemplate({ children }: { children: React.ReactNode }) {
  return (
    <div className="company-page">
      <a href="#company-content" className="company-skip-link">Đến nội dung chính</a>
      <div id="company-content" tabIndex={-1}>{children}</div>
    </div>
  );
}
