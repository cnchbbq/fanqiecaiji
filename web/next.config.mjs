/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // @node-rs/jieba 是原生 napi 模块，交给 Node 运行时直接 require，不要被打包
  serverExternalPackages: ["@node-rs/jieba"],
};
export default nextConfig;
