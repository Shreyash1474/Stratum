const nextConfig = {
  devIndicators: false,
  async rewrites() {
    return [{source: "/api/v1/:path*", destination: `${process.env.API_INTERNAL_URL || "http://backend:8000"}/api/v1/:path*`}];
  }
};
export default nextConfig;
