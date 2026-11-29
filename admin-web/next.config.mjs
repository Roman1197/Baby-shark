/** @type {import('next').NextConfig} */
// standalone: the Docker image carries only the files the server needs (small image, fast start).
const nextConfig = { reactStrictMode: true, output: "standalone" };
export default nextConfig;
