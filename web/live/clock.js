// Một đồng hồ chung cho mọi mốc thời gian gửi lên server (epoch ms, đơn điệu tăng).
export const now = () => performance.timeOrigin + performance.now();
