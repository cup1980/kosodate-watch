/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export", // 完全な静的サイトとして出力（Vercel・Xserverどちらにも置ける）
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
