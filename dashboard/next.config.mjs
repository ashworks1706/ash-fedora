/** Static export: `npm run build` writes out/, served by `tailscale serve`.
 *  trailingSlash: each page is a folder with index.html (out/laptop/index.html for /laptop/). */
const nextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
};
export default nextConfig;
